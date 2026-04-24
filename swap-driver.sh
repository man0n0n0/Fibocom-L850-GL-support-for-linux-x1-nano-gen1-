#!/usr/bin/env bash
# Swap XMM7360 modem from mainline iosm driver to xmm7360-pci custom driver.
# Reversible: recreate /etc/modprobe.d/blacklist-xmm7360.conf with "blacklist xmm7360"
# and remove /etc/modprobe.d/blacklist-iosm.conf to roll back.

set -e

echo "=== Stopping xmm7360 service ==="
systemctl stop xmm7360 2>/dev/null || true

echo "=== Writing iosm blacklist ==="
cat > /etc/modprobe.d/blacklist-iosm.conf <<EOF
# Blacklist iosm — it claims XMM7360 but cannot route data (no MBIM on L850-GL)
blacklist iosm
EOF

echo "=== Removing xmm7360 blacklist ==="
rm -f /etc/modprobe.d/blacklist-xmm7360.conf

echo "=== Unloading iosm ==="
rmmod iosm 2>&1 || echo "(iosm unload: see above)"

echo "=== Loading xmm7360 ==="
modprobe xmm7360 && echo "xmm7360 loaded OK"

sleep 2

echo "=== /dev/xmm0/ ==="
ls -la /dev/xmm0/ 2>&1 || echo "(no /dev/xmm0)"

echo "=== /dev/wwan* ==="
ls -la /dev/wwan* 2>&1 || echo "(no /dev/wwan*)"

echo "=== Network interfaces ==="
ip -br link show

echo "=== PCI driver binding ==="
lspci -k -d 8086:7360

echo "=== dmesg tail ==="
dmesg | tail -40 | grep -iE "xmm|iosm|wwan" || dmesg | tail -20
