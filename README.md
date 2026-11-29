# shutter-media

AB Shutter3 Bluetooth remote → media controller (MPRIS over D-Bus).

- 1 click: play/pause · 2 clicks: next · 3 clicks: previous
- Grabs the remote's input nodes so its Volume-Up/Enter don't reach the desktop.
- Rescans every 2 s, so it picks the remote back up after it sleeps/reconnects.

Runs as a user service: `systemctl --user status shutter-media`,
logs: `journalctl --user -u shutter-media -f`.

Access: `70-ab-shutter.rules` (copied to /etc/udev/rules.d/) tags the remote's
event nodes `uaccess`. Tunables (CLICK_WINDOW, DEDUP) at the top of shutter-media.py.

## Install

```sh
git clone <this repo> ~/Apps/shutter-media && cd ~/Apps/shutter-media
python3 -m venv --system-site-packages .venv && .venv/bin/pip install evdev   # needs python3-dbus
pkexec cp 70-ab-shutter.rules /etc/udev/rules.d/ && pkexec udevadm trigger
cp shutter-media.service ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now shutter-media
```
