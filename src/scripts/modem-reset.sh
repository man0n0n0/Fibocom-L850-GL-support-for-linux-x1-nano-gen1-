#!/bin/bash

# Clean up interface regardless
ip link set wwan0 down 2>/dev/null || true
ip addr flush dev wwan0 2>/dev/null || true
ip route del default dev wwan0 2>/dev/null || true

# Only do the hardware reset (module reload) on abnormal exits.
# $SERVICE_RESULT is set by systemd: "success" = clean stop, anything else = crash/failure.
if [ "${SERVICE_RESULT}" = "success" ]; then
    echo "Clean stop — skipping hardware reset"
    exit 0
fi

echo "Abnormal exit (SERVICE_RESULT=${SERVICE_RESULT}) — performing hardware reset"

fuser -k /dev/wwan0xmmrpc0 2>/dev/null || true
sleep 1

modprobe -r iosm 2>/dev/null || true
sleep 3
modprobe iosm
sleep 10

echo "Modem hardware reset complete"
