#!/usr/bin/env python3
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('AppIndicator3', '0.1')
from gi.repository import Gtk, AppIndicator3, GLib
import subprocess
import re


class LTEApplet:
    def __init__(self):
        self.indicator = AppIndicator3.Indicator.new(
            "lte-applet",
            "network-cellular-offline",
            AppIndicator3.IndicatorCategory.SYSTEM_SERVICES,
        )
        self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
        self._last_icon = None
        self._last_status = None
        self.indicator.set_menu(self.create_menu())

        GLib.timeout_add_seconds(3, self.update_status)
        self.update_status()

    def create_menu(self):
        menu = Gtk.Menu()

        self.status_item = Gtk.MenuItem(label="Checking...")
        self.status_item.set_sensitive(False)
        menu.append(self.status_item)

        self.ip_item = Gtk.MenuItem(label="IP: --.--.--.--")
        self.ip_item.set_sensitive(False)
        menu.append(self.ip_item)

        self.quality_item = Gtk.MenuItem(label="Quality: Unknown")
        self.quality_item.set_sensitive(False)
        menu.append(self.quality_item)

        menu.append(Gtk.SeparatorMenuItem())

        self.toggle_item = Gtk.MenuItem(label="Connect")
        self.toggle_item.connect("activate", self.toggle_connection)
        menu.append(self.toggle_item)

        logs_item = Gtk.MenuItem(label="Show Logs")
        logs_item.connect("activate", self.show_logs)
        menu.append(logs_item)

        menu.show_all()
        return menu

    def set_icon_and_label(self, icon_name):
        if self._last_icon != icon_name:
            self.indicator.set_icon_full("", "")
            GLib.idle_add(lambda: self.indicator.set_icon_full(icon_name, "LTE Status"))
        else:
            self.indicator.set_icon_full(icon_name, "LTE Status")
        self._last_icon = icon_name

    def update_status(self):
        try:
            result = subprocess.run(
                ['systemctl', 'is-active', 'xmm7360'],
                capture_output=True, text=True, timeout=2,
            )

            if result.stdout.strip() != 'active':
                self._apply_disconnected()
                return True

            ip_result = subprocess.run(
                ['ip', 'addr', 'show', 'wwan0'],
                capture_output=True, text=True, timeout=2,
            )
            ip_match = re.search(r'inet (\d+\.\d+\.\d+\.\d+)', ip_result.stdout)

            if not ip_match:
                self.status_item.set_label("Status: Connecting...")
                self.ip_item.set_label("IP: Waiting...")
                self.quality_item.set_label("Quality: Unknown")
                self.set_icon_and_label("network-cellular-acquiring")
                self.toggle_item.set_label("Disconnect")
                return True

            ip = ip_match.group(1)
            ping_result = subprocess.run(
                ['ping', '-I', 'wwan0', '-c', '2', '-W', '2', '8.8.8.8'],
                capture_output=True, text=True, timeout=5,
            )

            if ping_result.returncode == 0:
                latency_match = re.search(r'rtt min/avg/max/mdev = [\d.]+/([\d.]+)/', ping_result.stdout)
                latency = int(float(latency_match.group(1))) if latency_match else None
                loss_match = re.search(r'(\d+)% packet loss', ping_result.stdout)
                loss = int(loss_match.group(1)) if loss_match else 100

                if latency and latency < 50 and loss == 0:
                    quality, icon = "Excellent", "network-cellular-signal-excellent"
                elif latency and latency < 100 and loss < 10:
                    quality, icon = "Good", "network-cellular-signal-good"
                elif latency and latency < 150 and loss < 20:
                    quality, icon = "Fair", "network-cellular-signal-ok"
                elif latency and latency < 200 and loss < 30:
                    quality, icon = "Poor", "network-cellular-signal-weak"
                else:
                    quality, icon = "Very Poor", "network-cellular-signal-none"

                self._maybe_rebuild_menu("Connected")
                self.status_item.set_label("Status: Connected")
                self.ip_item.set_label(f"IP: {ip}")
                if latency:
                    self.quality_item.set_label(f"{quality} | {latency}ms | Loss: {loss}%")
                else:
                    self.quality_item.set_label(f"Quality: {quality}")
                self.set_icon_and_label(icon)
                self.toggle_item.set_label("Disconnect")
            else:
                self.status_item.set_label("Status: No Internet")
                self.ip_item.set_label(f"IP: {ip}")
                self.quality_item.set_label("Quality: No connectivity")
                self.set_icon_and_label("network-cellular-signal-none")
                self.toggle_item.set_label("Disconnect")

        except Exception as e:
            self.status_item.set_label("Status: Error")
            self.ip_item.set_label(f"Error: {str(e)[:30]}")
            self.quality_item.set_label("")
            self.set_icon_and_label("dialog-error")

        while Gtk.events_pending():
            Gtk.main_iteration()

        return True

    def _apply_disconnected(self):
        self._maybe_rebuild_menu("Disconnected")
        self.status_item.set_label("Status: Disconnected")
        self.ip_item.set_label("IP: --.--.--.--")
        self.quality_item.set_label("Quality: N/A")
        self.set_icon_and_label("network-cellular-offline")
        self.toggle_item.set_label("Connect")

    def _maybe_rebuild_menu(self, new_status):
        if self._last_status != new_status:
            self._last_status = new_status
            GLib.idle_add(lambda: (self.indicator.set_menu(self.create_menu()), False)[1])

    def toggle_connection(self, widget):
        try:
            result = subprocess.run(
                ['systemctl', 'is-active', 'xmm7360'],
                capture_output=True, text=True,
            )
            if result.stdout.strip() == 'active':
                subprocess.Popen(['sudo', '/usr/local/bin/lte', 'off'])
                self.show_notification("LTE", "Disconnecting...")
            else:
                self.show_notification("LTE", "Connecting... (takes 1-2 min)")
                subprocess.Popen(['sudo', '/usr/local/bin/lte', 'on'])
        except Exception as e:
            self.show_notification("LTE Error", str(e))

    def show_logs(self, widget):
        subprocess.Popen([
            'gnome-terminal', '--',
            'bash', '-c', 'sudo journalctl -u xmm7360 -f; exec bash',
        ])

    def show_notification(self, title, message):
        try:
            subprocess.run(['notify-send', title, message, '-i', 'network-cellular'])
        except Exception:
            pass


if __name__ == "__main__":
    applet = LTEApplet()
    Gtk.main()
