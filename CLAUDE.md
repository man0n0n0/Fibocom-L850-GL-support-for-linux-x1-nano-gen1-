# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Linux LTE connectivity solution for the Fibocom L850-GL modem (Intel XMM7360 chipset) on ThinkPad X1 Carbon. The modem is incompatible with ModemManager, so this project implements the XMM7360 RPC protocol in a custom Python daemon with a GTK3 system tray applet and CLI control script.

Target OS: Linux Mint 22 / Ubuntu 24.04. Carrier: Orange France (APN: `orange`).

## No Build Step

Pure Python + Bash. No compilation. Installation copies files into place:

```bash
./install.sh        # Full installation (requires non-root user with sudo)
```

This installs the daemon to `/usr/local/bin/`, the applet to `~/.local/bin/`, the systemd service, and sudoers config, and masks ModemManager.

## Running and Controlling

```bash
# Service lifecycle
sudo systemctl start|stop|restart|status xmm7360
sudo journalctl -u xmm7360 -f

# CLI control (after installation)
lte on|off|suspend|resume|status|restart|logs

# Run daemon manually for debugging
sudo /usr/local/bin/xmm7360-daemon-full.py --apn orange --debug

# Run applet manually
~/.local/bin/lte-applet.py
```

## Architecture

The system has four layers:

1. **Daemon** (`src/daemon/xmm7360-daemon-full.py`) — the core. Two classes:
   - `RPC`: opens `/dev/xmm0/rpc` (or `/dev/wwan0xmmrpc0`), handles ASN.1 encoding/decoding and the XMM7360 RPC protocol (length-prefixed frames, transaction IDs, unsolicited messages).
   - `XMM7360Modem`: high-level modem controller. Runs the full initialization sequence, configures the APN, attaches to the network, retrieves IP/DNS from the modem, and sets up the `wwan0` interface via `ip`/`resolvectl`.
   - `Daemon`: systemd-compatible event loop, Unix socket server at `/run/xmm7360/control.sock` for soft connect/disconnect commands, auto-reconnect logic.

2. **Control script** (`src/scripts/lte`) — Bash CLI. Communicates with the daemon via the Unix socket for instant soft operations; falls back to `systemctl` for hard restarts.

3. **Applet** (`src/applet/lte-applet.py`) — GTK3/AppIndicator3 system tray. Polls state every 3s by reading `/run/xmm7360/state` and running 2-packet pings for quality metrics.

4. **Helper scripts** (`src/scripts/`):
   - `configure-wwan0-post.sh`: runs 60s after daemon start to apply interface config.
   - `modem-reset.sh`: runs on service stop; hardware-resets the modem (removes/reloads `iosm` kernel module) only on abnormal exit.

## Key Design Decisions

**Two-tier connectivity**: soft disconnect/resume (instant airplane-mode toggle via daemon socket, no modem reset) vs. full restart (hardware reset, takes 5+ minutes).

**State file**: daemon writes current status to `/run/xmm7360/state`; applet and `lte status` read it to avoid requiring sudo for polling.

**Conditional hardware reset**: `modem-reset.sh` checks `$SERVICE_RESULT`; only resets hardware on failure, not on clean shutdown.

**No external Python dependencies**: daemon uses stdlib only (struct, select, socket, hashlib, subprocess, etc.). Applet requires PyGObject + AppIndicator3 (system packages).

**ModemManager must be masked**: the iosm driver and ModemManager conflict; `install.sh` masks ModemManager explicitly.

## APN Configuration

The APN is hardcoded in the systemd unit:

```bash
sudo nano /etc/systemd/system/xmm7360.service
# Change: ExecStart=... --apn YOUR_APN
sudo systemctl daemon-reload && sudo systemctl restart xmm7360
```

## Runtime Files

| Path | Purpose |
|------|---------|
| `/run/xmm7360/state` | Current connection state (read by applet/lte) |
| `/run/xmm7360/control.sock` | Unix socket for soft connect/disconnect |
| `/etc/sudoers.d/lte-nopasswd` | Allows LTE commands without password |

## XMM7360 RPC Protocol Notes

Messages are 4-byte length-prefixed ASN.1 frames. Key RPC calls are identified by integer opcodes (e.g., `UtaMsNetAttachReq = 0x5C`, `UtaModeSetReq = 0x12F`). FCC unlock uses SHA256 challenge/response (opcodes 0x18E–0x192). When modifying RPC logic, use `--debug` to see raw frame bytes and opcode traces.
