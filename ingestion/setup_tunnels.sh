#!/bin/bash
# Setup script for WireGuard tunnels with network namespaces and SOCKS proxies.
# Run as root on the VPS.
#
# Creates 5 network namespaces (ns0-ns4), each with its own WireGuard interface
# routing through a different ProtonVPN endpoint, and a microsocks SOCKS5 proxy
# for each namespace accessible from the host.

set -euo pipefail

echo "=== Cleaning up existing setup ==="
pkill microsocks 2>/dev/null || true
for i in 0 1 2 3 4; do
  ip link del veth-h$i 2>/dev/null || true
  ip netns del ns$i 2>/dev/null || true
done
sleep 1

# WireGuard config arrays
PRIVKEYS=(
  "${WG_PRIVKEY_0:?Set WG_PRIVKEY_0}"
  "${WG_PRIVKEY_1:?Set WG_PRIVKEY_1}"
  "${WG_PRIVKEY_2:?Set WG_PRIVKEY_2}"
  "${WG_PRIVKEY_3:?Set WG_PRIVKEY_3}"
  "${WG_PRIVKEY_4:?Set WG_PRIVKEY_4}"
)
PUBKEYS=(
  "QtI8q0njcsux4dz6dflWE9t+0LIGACDrxUx3iGApY1k="
  "C+u+eQw5yWI2APCfVJwW6Ovj3g4IrTOfe+tMZnNz43s="
  "zJ9EtguoeooUHMQa9G4GSBjCV+x+mGsBTbqPHNrzrFo="
  "D6VgBbcmr53evqwGGsdZNDneeg4tlag/KQ3+glPJ9js="
  "ehajSjB9QTlhy30zbemS7ypGrQ+5Ej71jJ/+52JRkGI="
)
ENDPOINTS=(
  "130.195.216.66:51820"
  "217.138.216.162:51820"
  "91.132.139.2:51820"
  "79.135.105.4:51820"
  "91.90.123.50:51820"
)
LABELS=("TR#97" "DE#3" "AT#43" "AL#29" "BE#29")

for i in 0 1 2 3 4; do
  NS="ns$i"
  WG="wg$i"
  VETH_HOST="veth-h$i"
  VETH_NS="veth-n$i"
  HOST_IP="10.200.$i.1"
  NS_IP="10.200.$i.2"
  PORT=$((1081 + i))

  echo "=== Setting up $NS ($WG via ${LABELS[$i]}) ==="

  # Create namespace
  ip netns add $NS

  # Create WireGuard interface and move to namespace
  ip link add $WG type wireguard
  ip link set $WG netns $NS

  # Configure WireGuard inside namespace
  echo "${PRIVKEYS[$i]}" | ip netns exec $NS wg set $WG private-key /dev/stdin \
    peer "${PUBKEYS[$i]}" endpoint "${ENDPOINTS[$i]}" allowed-ips 0.0.0.0/0 persistent-keepalive 25

  ip netns exec $NS ip addr add 10.2.0.2/32 dev $WG
  ip netns exec $NS ip link set $WG up
  ip netns exec $NS ip link set lo up
  ip netns exec $NS ip route add default dev $WG

  # DNS inside namespace
  mkdir -p /etc/netns/$NS
  echo "nameserver 10.2.0.1" > /etc/netns/$NS/resolv.conf

  # Create veth pair for host<->namespace communication
  ip link add $VETH_HOST type veth peer name $VETH_NS
  ip link set $VETH_NS netns $NS
  ip addr add $HOST_IP/24 dev $VETH_HOST
  ip link set $VETH_HOST up
  ip netns exec $NS ip addr add $NS_IP/24 dev $VETH_NS
  ip netns exec $NS ip link set $VETH_NS up

  # Start SOCKS5 proxy inside namespace
  ip netns exec $NS microsocks -i $NS_IP -p $PORT &

  echo "  OK: $NS_IP:$PORT -> ${LABELS[$i]}"
done

sleep 2

echo ""
echo "=== Verifying tunnels ==="
for i in 0 1 2 3 4; do
  NS_IP="10.200.$i.2"
  PORT=$((1081 + i))
  IP=$(curl -s --max-time 10 --socks5-hostname $NS_IP:$PORT https://httpbin.org/ip 2>/dev/null | grep -oP '"origin": "\K[^"]+' || echo "FAILED")
  echo "  ns$i (${LABELS[$i]}): $IP via socks5://$NS_IP:$PORT"
done

echo ""
echo "=== Setup complete ==="
echo "Microsocks processes:"
ps aux | grep microsocks | grep -v grep | awk '{print "  " $0}'
