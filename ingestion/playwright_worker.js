/**
 * Playwright Worker — ingests legal rulings from bedesten.adalet.gov.tr
 *
 * Usage: node playwright_worker.js <worker_id> <chamber> <start_page> <end_page>
 *   worker_id: 0-4 (maps to SOCKS proxy on port 1081+id)
 *   chamber: e.g. "3. Hukuk Dairesi"
 *   start_page: first page number to ingest
 *   end_page: last page number to ingest
 *
 * Routes traffic through SOCKS5 proxy bound to a WireGuard tunnel namespace.
 *
 * Session model: The F5 BIG-IP cookie (TS01798eb8) has a budget of ~15-17
 * requests before it stops working. We proactively refresh every 14 API calls.
 */

const { chromium } = require("playwright");
const { Client } = require("pg");
const crypto = require("crypto");

const WORKER_ID = parseInt(process.argv[2], 10);
const CHAMBER = process.argv[3];
const START_PAGE = parseInt(process.argv[4], 10) || 1;
const END_PAGE = parseInt(process.argv[5], 10) || 999999;
const PAGE_SIZE = 50;
const SESSION_BUDGET = 14; // refresh session every N API calls (real limit ~15-17, keep 1-3 margin)
const PAGE_RECYCLE_INTERVAL = 50; // recycle browser page every N search pages to prevent memory leaks
const THROTTLE_MIN_MS = 0; // min delay between API calls to avoid bursts
const THROTTLE_MAX_MS = 0; // max delay between API calls

const PROXY_HOST = `10.200.${WORKER_ID}.2`;
const PROXY_PORT = 1081 + WORKER_ID;
const PROXY_URL = `socks5://${PROXY_HOST}:${PROXY_PORT}`;

const DB_CONFIG = {
  host: "127.0.0.1",
  port: 5433,
  user: "legal_rag",
  password: "legal_rag",
  database: "legal_rag",
};

let requestCount = 0;
let consecutive429s = 0;

function log(msg, data) {
  const ts = new Date().toISOString().slice(11, 23);
  const prefix = `[W${WORKER_ID}][${ts}]`;
  if (data) console.log(`${prefix} ${msg}`, JSON.stringify(data));
  else console.log(`${prefix} ${msg}`);
}

function randomDelay(min, max) {
  return min + Math.random() * (max - min);
}

function normalizeWhitespace(s) {
  return s.trim().replace(/\s+/g, " ");
}
function normalizeText(s) {
  return normalizeWhitespace(s).toLowerCase();
}
function normalizeEkNumber(s) {
  return normalizeWhitespace(s)
    .replace(/ \/ /g, "/")
    .replace(/\/ /g, "/")
    .replace(/ \//g, "/")
    .toLowerCase();
}

function buildDecisionId(chamber, esasNo, kararNo, decisionDate) {
  return `${normalizeText(chamber)}|${normalizeEkNumber(esasNo)}|${normalizeEkNumber(kararNo)}|${decisionDate}`;
}

function buildCanonicalKey(court, chamber, esasNo, kararNo, decisionDate) {
  return `${normalizeText(court)}|${normalizeText(chamber)}|${normalizeEkNumber(esasNo)}|${normalizeEkNumber(kararNo)}|${decisionDate}`;
}

function parseDate(raw) {
  const d = new Date(raw);
  return d.toISOString().slice(0, 10);
}

function sha256hex(content) {
  return crypto.createHash("sha256").update(content, "utf8").digest("hex");
}

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

async function throttle() {
  // Small random delay between requests to prevent burst patterns
  // Stagger by worker ID so workers don't synchronize
  const base = randomDelay(THROTTLE_MIN_MS, THROTTLE_MAX_MS);
  const stagger = WORKER_ID * 50; // 0-200ms offset per worker
  await sleep(base + stagger);
}

async function refreshSession(page) {
  for (let attempt = 0; attempt < 5; attempt++) {
    try {
      // First load mevzuat to get F5 session cookie
      await page.goto("https://mevzuat.adalet.gov.tr/", {
        waitUntil: "networkidle",
        timeout: 45000,
      });
      await sleep(300);
      // Then navigate to bedesten so fetch() calls are same-origin
      await page.goto("https://bedesten.adalet.gov.tr/emsal-karar/", {
        waitUntil: "load",
        timeout: 30000,
      });
      requestCount = 0;
      // Post-refresh cooldown — stagger by worker to desynchronize
      await sleep(500);
      return;
    } catch (e) {
      log(`Session refresh attempt ${attempt + 1} failed: ${e.message.slice(0, 80)}`);
      if (attempt >= 4) throw e;
      await sleep(3000 * Math.pow(2, attempt));
    }
  }
}

async function recyclePage(context, oldPage) {
  try {
    await oldPage.close();
  } catch (_) {}
  const newPage = await context.newPage();
  await refreshSession(newPage);
  log("Page recycled (memory cleanup)");
  return newPage;
}

async function apiCall(page, endpoint, body) {
  const result = await page.evaluate(
    async ({ endpoint, body }) => {
      try {
        // Use relative URL if we're on bedesten, absolute otherwise
        const base = window.location.origin.includes("bedesten")
          ? "/emsal-karar/"
          : "https://bedesten.adalet.gov.tr/emsal-karar/";
        const r = await fetch(base + endpoint, {
          method: "POST",
          headers: {
            "Content-Type": "application/json; charset=utf-8",
            AdaletApplicationName: "UyapMevzuat",
          },
          body: JSON.stringify(body),
          credentials: "include",
        });
        const text = await r.text();
        return { status: r.status, body: text, ok: true };
      } catch (e) {
        return { status: 0, body: "", ok: false, error: e.message };
      }
    },
    { endpoint, body }
  );

  requestCount++;

  if (!result.ok) {
    throw new Error(`FETCH_FAILED: ${result.error}`);
  }
  if (result.status === 429) {
    throw new Error("RATE_LIMITED");
  }

  // Successful request — reset 429 counter
  consecutive429s = 0;

  try {
    const parsed = JSON.parse(result.body);
    // Check API-level error
    if (parsed.metadata && parsed.metadata.FMTY === "ERROR") {
      throw new Error(`API_ERROR: ${parsed.metadata.FMC} - ${(parsed.metadata.FMTE || "").slice(0, 80)}`);
    }
    return parsed;
  } catch (e) {
    if (e.message.startsWith("API_ERROR")) throw e;
    throw new Error(`NON_JSON: status=${result.status} body=${result.body.slice(0, 100)}`);
  }
}

async function apiCallWithRetry(page, endpoint, body, maxRetries = 3) {
  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    // Proactive session refresh when budget is reached
    if (requestCount >= SESSION_BUDGET) {
      log(`Session budget reached (${requestCount} reqs), refreshing...`);
      await refreshSession(page);
    }

    // Throttle between requests
    

    try {
      return await apiCall(page, endpoint, body);
    } catch (e) {
      const msg = e.message;
      if (attempt === maxRetries) throw e;

      if (msg.startsWith("RATE_LIMITED")) {
        consecutive429s++;
        // Adaptive backoff: 5s base, doubles with consecutive 429s, cap at 30s
        const waitTime = Math.min(25000 * Math.pow(2, consecutive429s - 1), 30000);
        log(`Rate limited (${consecutive429s} consecutive), waiting ${waitTime / 1000}s...`);
        await sleep(waitTime);
        // If we keep getting 429s, force a session refresh (new cookie = new rate limit window)
        if (false && consecutive429s >= 2) {
          log("Multiple 429s, forcing session refresh...");
          await refreshSession(page);
        }
      } else if (msg.startsWith("FETCH_FAILED") || msg.startsWith("API_ERROR") || msg.startsWith("NON_JSON")) {
        log(`${msg.slice(0, 60)} (attempt ${attempt}), refreshing session...`);
        await refreshSession(page);
        await sleep(2000 * Math.pow(2, attempt));
      } else {
        await sleep(3000);
      }
    }
  }
}

async function searchDocuments(page, chamber, pageNumber, pageSize) {
  return await apiCallWithRetry(page, "searchDocuments", {
    data: {
      birimAdi: chamber,
      itemTypeList: ["YARGITAYKARARI"],
      kararTarihiStart: "2020-01-01T00:00:00",
      pageSize,
      pageNumber,
    },
    applicationName: "UyapMevzuat",
    paging: true,
  });
}

async function getDocumentContent(page, documentId) {
  return await apiCallWithRetry(page, "getDocumentContent", {
    data: { documentId },
    applicationName: "UyapMevzuat",
  });
}

async function ingestDocument(db, meta, content) {
  const court = "YARGITAY";
  const chamber = meta.birimAdi.trim();
  const esasNo = meta.esasNo.trim();
  const kararNo = meta.kararNo.trim();
  const decisionDate = parseDate(meta.kararTarihi);
  const documentId = meta.documentId.trim();
  const decisionId = buildDecisionId(chamber, esasNo, kararNo, decisionDate);
  const canonicalKey = buildCanonicalKey(court, chamber, esasNo, kararNo, decisionDate);
  const sourceLink = `https://mevzuat.adalet.gov.tr/ictihat/${documentId}`;
  const contentHash = sha256hex(content);

  const existing = await db.query(
    `SELECT id, content_hash, version_number FROM ruling_versions
     WHERE canonical_key = $1 AND is_latest = TRUE`,
    [canonicalKey]
  );

  if (existing.rows.length > 0) {
    if (existing.rows[0].content_hash === contentHash) {
      return "no_op";
    }
    const newVer = existing.rows[0].version_number + 1;
    await db.query(
      `UPDATE ruling_versions SET is_latest = FALSE WHERE canonical_key = $1`,
      [canonicalKey]
    );
    await db.query(
      `INSERT INTO ruling_versions (
        canonical_key, court, chamber, esas_no, karar_no,
        decision_date, decision_id, source_document_id, source_link,
        content_hash, version_number, is_latest, raw_content, normalized_content
      ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,TRUE,$12,$13)`,
      [canonicalKey, court, chamber, esasNo, kararNo, decisionDate, decisionId,
       documentId, sourceLink, contentHash, newVer, content, content]
    );
    return "versioned";
  }

  await db.query(
    `INSERT INTO rulings (court, chamber, decision_id, decision_date,
                          source_link, source_document_id, esas_no, karar_no)
     VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
     ON CONFLICT (decision_id) DO UPDATE SET
       court = EXCLUDED.court, chamber = EXCLUDED.chamber,
       decision_date = EXCLUDED.decision_date, source_link = EXCLUDED.source_link,
       source_document_id = EXCLUDED.source_document_id, esas_no = EXCLUDED.esas_no,
       karar_no = EXCLUDED.karar_no, updated_at = NOW()`,
    [court, chamber, decisionId, decisionDate, sourceLink, documentId, esasNo, kararNo]
  );

  await db.query(
    `INSERT INTO ruling_versions (
      canonical_key, court, chamber, esas_no, karar_no,
      decision_date, decision_id, source_document_id, source_link,
      content_hash, version_number, is_latest, raw_content, normalized_content
    ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,1,TRUE,$11,$12)`,
    [canonicalKey, court, chamber, esasNo, kararNo, decisionDate, decisionId,
     documentId, sourceLink, contentHash, content, content]
  );

  return "inserted";
}

async function main() {
  if (isNaN(WORKER_ID) || !CHAMBER) {
    console.error("Usage: node playwright_worker.js <worker_id> <chamber> [start_page] [end_page]");
    process.exit(1);
  }

  log(`Starting: chamber="${CHAMBER}" pages=${START_PAGE}-${END_PAGE} proxy=${PROXY_URL}`);

  // Stagger worker startup to avoid all workers hitting API simultaneously
  // no startup stagger

  const db = new Client(DB_CONFIG);
  await db.connect();
  log("DB connected");

  const browser = await chromium.launch({
    headless: true,
    proxy: { server: PROXY_URL },
    args: ["--no-sandbox", "--disable-setuid-sandbox"],
  });
  let context = await browser.newContext({ ignoreHTTPSErrors: true });
  let page = await context.newPage();

  log("Initializing session...");
  await refreshSession(page);
  const cookies = await context.cookies();
  log(`Session OK, cookies: ${cookies.map((c) => c.name).join(", ")}`);

  const stats = { inserted: 0, no_op: 0, versioned: 0, errors: 0, pages_done: 0, rate_limits: 0 };
  let pagesSinceRecycle = 0;

  for (let pageNum = START_PAGE; pageNum <= END_PAGE; pageNum++) {
    // Recycle page periodically to prevent Chrome memory leaks
    if (pagesSinceRecycle >= PAGE_RECYCLE_INTERVAL) {
      log(`Recycling page after ${pagesSinceRecycle} pages (memory cleanup)...`);
      try {
        await page.close();
      } catch (_) {}
      try {
        await context.close();
      } catch (_) {}
      context = await browser.newContext({ ignoreHTTPSErrors: true });
      page = await context.newPage();
      await refreshSession(page);
      pagesSinceRecycle = 0;
    }

    let searchResult;
    try {
      searchResult = await searchDocuments(page, CHAMBER, pageNum, PAGE_SIZE);
    } catch (e) {
      log(`Search failed on page ${pageNum}: ${e.message.slice(0, 100)}`);
      // Try once more after full reset
      await refreshSession(page);
      await sleep(3000);
      try {
        searchResult = await searchDocuments(page, CHAMBER, pageNum, PAGE_SIZE);
      } catch (e2) {
        log(`Search still failing, skipping page ${pageNum}`);
        continue;
      }
    }

    const entries = searchResult && searchResult.data && searchResult.data.emsalKararList;
    const total = (searchResult && searchResult.data && searchResult.data.total) || 0;

    if (!entries || entries.length === 0) {
      log(`Page ${pageNum}: empty (total=${total}), done with chamber`);
      break;
    }

    log(`Page ${pageNum}/${Math.ceil(total / PAGE_SIZE)}: ${entries.length} docs (total=${total})`);

    for (const entry of entries) {
      try {
        const docResult = await getDocumentContent(page, entry.documentId);
        const content = docResult && docResult.data && docResult.data.content;
        if (!content) {
          log(`Doc ${entry.documentId}: empty content`);
          stats.errors++;
          continue;
        }
        const action = await ingestDocument(db, entry, content);
        stats[action]++;
      } catch (e) {
        if (e.message.startsWith("RATE_LIMITED")) stats.rate_limits++;
        log(`Doc ${entry.documentId} error: ${e.message.slice(0, 80)}`);
        stats.errors++;
      }
    }

    stats.pages_done++;
    pagesSinceRecycle++;

    if (stats.pages_done % 5 === 0 || entries.length < PAGE_SIZE) {
      log(`Progress: ${JSON.stringify(stats)}`);
    }

    if (entries.length < PAGE_SIZE) {
      log("Last page (partial results)");
      break;
    }
  }

  log(`DONE: ${JSON.stringify(stats)}`);
  await browser.close();
  await db.end();
}

main().catch((e) => {
  log(`FATAL: ${e.message}`);
  console.error(e);
  process.exit(1);
});
