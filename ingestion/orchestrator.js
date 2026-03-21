/**
 * Orchestrator — distributes ingestion work across 5 Playwright workers.
 *
 * Usage: node orchestrator.js
 *
 * Queries the DB to find which chambers still need ingestion,
 * distributes work across 5 workers, monitors progress.
 *
 * On crash: re-checks DB for progress and retries the same chamber
 * from where it left off, up to MAX_RETRIES times.
 */

const { Client } = require("pg");
const { spawn } = require("child_process");
const path = require("path");

const NUM_WORKERS = 5;
const PAGE_SIZE = 50;
const MAX_RETRIES = 5; // max retries per chamber before moving on

const DB_CONFIG = {
  host: "127.0.0.1",
  port: 5433,
  user: "legal_rag",
  password: "legal_rag",
  database: "legal_rag",
};

// All 24 chambers (12 Hukuk + 12 Ceza)
const ALL_CHAMBERS = [];
for (let i = 1; i <= 12; i++) ALL_CHAMBERS.push(`${i}. Hukuk Dairesi`);
for (let i = 1; i <= 12; i++) ALL_CHAMBERS.push(`${i}. Ceza Dairesi`);

function log(msg) {
  const ts = new Date().toISOString().slice(11, 23);
  console.log(`[ORCH][${ts}] ${msg}`);
}

async function getIngestedCounts(db) {
  const result = await db.query(
    `SELECT chamber, COUNT(*) as cnt FROM ruling_versions WHERE is_latest = TRUE GROUP BY chamber`
  );
  const counts = {};
  for (const row of result.rows) {
    counts[row.chamber] = parseInt(row.cnt, 10);
  }
  return counts;
}

async function getChamberCount(chamber) {
  const db = new Client(DB_CONFIG);
  await db.connect();
  const result = await db.query(
    `SELECT COUNT(*) as cnt FROM ruling_versions WHERE is_latest = TRUE AND chamber = $1`,
    [chamber]
  );
  await db.end();
  return parseInt(result.rows[0].cnt, 10);
}

function spawnWorker(workerId, chamber, startPage, endPage) {
  const workerScript = path.join(__dirname, "playwright_worker.js");
  const args = [workerScript, String(workerId), chamber, String(startPage), String(endPage)];

  log(`Spawning W${workerId}: chamber="${chamber}" pages=${startPage}-${endPage}`);

  const child = spawn("node", args, {
    stdio: ["ignore", "pipe", "pipe"],
    cwd: "/opt/legal-rag",
  });

  child.stdout.on("data", (data) => {
    process.stdout.write(data);
  });

  child.stderr.on("data", (data) => {
    process.stderr.write(`[W${workerId}:err] ${data}`);
  });

  return new Promise((resolve) => {
    child.on("exit", (code) => {
      log(`W${workerId} exited with code ${code}`);
      resolve(code);
    });
  });
}

async function runChamberWithRetry(workerId, chamber, initialStartPage) {
  let retries = 0;
  let lastCount = 0;

  while (retries < MAX_RETRIES) {
    // Re-check DB for current progress to resume from where we left off
    const currentCount = await getChamberCount(chamber);
    const startPage = Math.floor(currentCount / PAGE_SIZE) + 1;

    if (retries > 0) {
      const progress = currentCount - lastCount;
      if (progress === 0) {
        // No progress was made — likely a persistent issue
        log(`W${workerId}: no progress on "${chamber}" after retry ${retries}, giving up`);
        break;
      }
      log(`W${workerId}: retrying "${chamber}" (attempt ${retries + 1}/${MAX_RETRIES}), ` +
          `${currentCount} ingested (+${progress}), resuming at page ${startPage}`);
    }

    lastCount = currentCount;
    const exitCode = await spawnWorker(workerId, chamber, startPage, 999999);

    if (exitCode === 0) {
      log(`W${workerId}: chamber "${chamber}" completed successfully`);
      return;
    }

    retries++;
    // Brief cooldown before retry
    log(`W${workerId}: crashed on "${chamber}" (exit ${exitCode}), cooling down 10s before retry...`);
    await new Promise((r) => setTimeout(r, 10000));
  }

  log(`W${workerId}: giving up on "${chamber}" after ${retries} retries, moving to next`);
}

async function main() {
  log("Starting orchestrator");

  const db = new Client(DB_CONFIG);
  await db.connect();

  // Get current ingestion state
  const ingestedCounts = await getIngestedCounts(db);
  log("Current ingestion state:");
  for (const [chamber, count] of Object.entries(ingestedCounts).sort(
    (a, b) => b[1] - a[1]
  )) {
    log(`  ${chamber}: ${count} rulings`);
  }

  // Determine which chambers still need work
  const chamberQueue = [];
  for (const chamber of ALL_CHAMBERS) {
    const count = ingestedCounts[chamber] || 0;
    const startPage = Math.floor(count / PAGE_SIZE) + 1;
    chamberQueue.push({ chamber, ingested: count, startPage });
  }

  // Sort: chambers with least ingested first (prioritize new chambers)
  chamberQueue.sort((a, b) => a.ingested - b.ingested);

  log(`\nWork queue (${chamberQueue.length} chambers):`);
  for (const item of chamberQueue) {
    log(
      `  ${item.chamber}: ${item.ingested} ingested, starting at page ${item.startPage}`
    );
  }

  await db.end();

  // Distribute work across workers
  const assignments = Array.from({ length: NUM_WORKERS }, () => []);
  for (let i = 0; i < chamberQueue.length; i++) {
    assignments[i % NUM_WORKERS].push(chamberQueue[i]);
  }

  log("\nAssignments:");
  for (let w = 0; w < NUM_WORKERS; w++) {
    log(
      `  W${w}: ${assignments[w].map((a) => a.chamber).join(", ")}`
    );
  }

  // Run workers — each processes its chambers sequentially, with retry on crash
  // All 5 workers run in parallel
  const workerPromises = [];

  for (let w = 0; w < NUM_WORKERS; w++) {
    const workerAssignment = assignments[w];
    if (workerAssignment.length === 0) continue;

    const workerTask = (async () => {
      for (const item of workerAssignment) {
        await runChamberWithRetry(w, item.chamber, item.startPage);
      }
    })();

    workerPromises.push(workerTask);
  }

  await Promise.all(workerPromises);

  log("All workers finished");

  // Final stats
  const db2 = new Client(DB_CONFIG);
  await db2.connect();
  const finalCounts = await getIngestedCounts(db2);
  log("\nFinal ingestion state:");
  let totalFinal = 0;
  for (const [chamber, count] of Object.entries(finalCounts).sort(
    (a, b) => b[1] - a[1]
  )) {
    log(`  ${chamber}: ${count} rulings`);
    totalFinal += count;
  }
  log(`Total rulings: ${totalFinal}`);
  await db2.end();
}

main().catch((e) => {
  log(`FATAL: ${e.message}`);
  console.error(e);
  process.exit(1);
});
