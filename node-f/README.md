# Node F — Dashboard Display (`chuwi` — Chuwi MiniBook)

- **Hardware:** Celeron J4125 (4C/4T), 12 GB RAM, Intel UHD Graphics, SSD 75 GB
- **OS:** Linux (Fedora Workstation) / Windows 11
- **Tailscale Hostname:** `chuwi` (live IP `100.109.244.60`)
- **Role:** Read-only operations display and quick-launch portal for WAQF Nodes A–E (`SS.001`–`SS.010`). **Do not run Docker AI workloads on this node.**

## Contents
- `dashboard/index.html` — Lightweight zero-dependency operations portal with configurable MagicDNS hosts, quick-launch links, 10 LSP BWI scheme cards, and optional embedded Grafana kiosk view.
- `dashboard/launch-kiosk.sh` — Kiosk launcher supporting Chromium or Firefox (`--grafana` for direct Grafana kiosk, `--dry-run` to preview).

## Setup (Fedora / Ubuntu)

1. **Ensure Tailscale is active and MagicDNS resolves `gmktec` and `macbook-pro`:**
   ```bash
   sudo tailscale up
   tailscale ping gmktec
   ```
2. **Test the operations portal:**
   ```bash
   ./node-f/dashboard/launch-kiosk.sh
   # Or open Grafana directly in kiosk mode:
   ./node-f/dashboard/launch-kiosk.sh --grafana
   ```
3. **Optional Desktop Autostart (`~/.config/autostart/waqf-dashboard.desktop`):**
   ```ini
   [Desktop Entry]
   Type=Application
   Name=WAQF Dashboard Kiosk
   Exec=/opt/waqf/node-f/dashboard/launch-kiosk.sh
   X-GNOME-Autostart-enabled=true
   ```

## Windows 11 Setup
1. Install Tailscale for Windows and join the tailnet.
2. Open `node-f\dashboard\index.html` directly in Microsoft Edge or Chrome (append `?nodeA=gmktec&nodeE=macbook-pro` if needed), or press `F11` on `http://gmktec:3000/d/waqf-cluster-overview?kiosk`.

## Remote Display / VNC Access
For remote troubleshooting from another Tailscale node, enable GNOME Remote Desktop (RDP/VNC) or WayVNC bound only to the Tailscale interface (`chuwi`).
