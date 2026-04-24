# fibocom-lte-linux

Linux daemon + GTK tray applet for the **Fibocom L850-GL** (Intel **XMM7360**) modem found in many ThinkPad X1 Carbon and similar laptops. Tested on Linux Mint 22 / Ubuntu 24.04 with kernel 6.14.

ModemManager does **not** support this modem on Linux because the L850-GL speaks a proprietary RPC protocol instead of MBIM. This project is a self-contained replacement.

## What it gives you

- A systemd service that brings the modem online at boot (FCC unlock → APN attach → IP/DNS → data channel wired to `wwan0`).
- A `lte` CLI: `lte on | off | suspend | resume | status | restart | logs`.
- A GTK system-tray applet showing connection status, IP, latency-based quality, and a connect/disconnect toggle.
- Passwordless sudo for the LTE commands (scoped via `/etc/sudoers.d/lte-nopasswd`).

## Requirements

- Fibocom L850-GL modem (PCI ID `8086:7360`).
- The **xmm7360-pci** kernel module (the mainline `iosm` driver loads but cannot route data on this chipset — it has no MBIM session). Install it from <https://github.com/xmm7360/xmm7360-pci> via DKMS, then run `swap-driver.sh` once to blacklist `iosm` and load `xmm7360`.
- Python 3 stdlib only for the daemon. Applet needs `python3-gi` + `gir1.2-appindicator3-0.1`.
- A SIM with **PIN disabled** (use a phone first).

## Install

```bash
sudo ./swap-driver.sh           # one-time: blacklist iosm, load xmm7360
./install.sh                    # daemon + CLI + applet + systemd unit
sudo nano /etc/systemd/system/xmm7360.service   # set --apn YOUR_APN
sudo systemctl daemon-reload && sudo systemctl restart xmm7360
```

## Usage

```bash
lte status        # connection state, IP, DNS
lte off / lte on  # full disconnect / reconnect
lte suspend       # instant airplane-mode toggle (keeps daemon)
lte resume
lte logs          # tail journalctl
```

The applet auto-starts on login and shows status in the system tray.

## How the data channel works

After network attach, three RPC calls wire the PS bearer to the PCIe IPS channel:

1. `UtaMsCallPsConnectReq` — establishes the bearer; response carries the bearer handle.
2. `UtaRPCPsConnectToDatachannelReq` (path `/sioscc/PCIE/IOSM/IPS/0`) — returns the data-channel handle.
3. `UtaRPCPSConnectSetupReq` — wires bearer ↔ channel using both handles.

These calls return `0xffffffff` under the mainline `iosm` driver because iosm pre-claims the IPS channel. They succeed under `xmm7360-pci`.

## Credits

- RPC protocol reverse-engineering and reference implementation: <https://github.com/xmm7360/xmm7360-pci>.
- FCC unlock key (`3d f8 c7 19`) is public, derived in xmm7360-pci.

## License

GPLv2 — inherited from the upstream xmm7360-pci RPC code that the daemon is derived from.
