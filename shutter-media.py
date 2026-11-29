#!/usr/bin/env python3
"""AB Shutter3 -> media controller.

1 click = play/pause, 2 clicks = next track, 3 clicks = previous track.
Grabs the shutter's input devices so its Volume-Up/Enter keys don't leak to
the desktop. Survives the remote sleeping/disconnecting: it just rescans.
"""
import asyncio
import sys
import time

import dbus
import evdev

NAME_PREFIX = "AB Shutter3"
CLICK_WINDOW = 0.45   # seconds to wait for another click
DEDUP = 0.08          # one press shows up on both event nodes; merge them

bus = dbus.SessionBus()
last_player = None


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def pick_player():
    """Prefer a playing player, then the last one we controlled, then paused, then any."""
    global last_player
    names = [n for n in bus.list_names() if str(n).startswith("org.mpris.MediaPlayer2.")]
    status = {}
    for n in names:
        try:
            obj = bus.get_object(n, "/org/mpris/MediaPlayer2")
            status[n] = str(obj.Get("org.mpris.MediaPlayer2.Player", "PlaybackStatus",
                                    dbus_interface="org.freedesktop.DBus.Properties"))
        except dbus.DBusException:
            pass
    for want in ("Playing",):
        for n, s in status.items():
            if s == want:
                last_player = n
                return n
    if last_player in status:
        return last_player
    for n, s in status.items():
        if s == "Paused":
            return n
    return next(iter(status), None)


def media(action):
    p = pick_player()
    if not p:
        log("no MPRIS player running; ignoring", action)
        return
    try:
        obj = bus.get_object(p, "/org/mpris/MediaPlayer2")
        getattr(dbus.Interface(obj, "org.mpris.MediaPlayer2.Player"), action)()
        log(action, "->", p.split(".", 3)[-1])
    except dbus.DBusException as e:
        log("dbus error:", e)


ACTIONS = {1: "PlayPause", 2: "Next", 3: "Previous"}


class Clicker:
    def __init__(self):
        self.count = 0
        self.last_press = 0.0
        self.timer = None

    def press(self):
        now = time.monotonic()
        if now - self.last_press < DEDUP:
            return
        self.last_press = now
        self.count += 1
        if self.timer:
            self.timer.cancel()
        self.timer = asyncio.get_running_loop().call_later(CLICK_WINDOW, self.fire)

    def fire(self):
        n, self.count, self.timer = self.count, 0, None
        media(ACTIONS.get(n, "Previous"))  # 4+ clicks: treat as "back"


async def read_device(dev, clicker):
    try:
        dev.grab()
    except OSError as e:
        log("could not grab", dev.path, e)
    log("listening on", dev.path, dev.name)
    try:
        async for ev in dev.async_read_loop():
            if ev.type == evdev.ecodes.EV_KEY and ev.value == 1:
                clicker.press()
    except OSError:
        log("lost", dev.path)
    finally:
        try:
            dev.close()
        except Exception:
            pass


async def main():
    clicker = Clicker()
    active = {}  # path -> task
    while True:
        for path in evdev.list_devices():
            if path in active and not active[path].done():
                continue
            try:
                dev = evdev.InputDevice(path)
            except OSError:
                continue
            if dev.name.startswith(NAME_PREFIX) and evdev.ecodes.EV_KEY in dev.capabilities():
                active[path] = asyncio.create_task(read_device(dev, clicker))
            else:
                dev.close()
        await asyncio.sleep(2)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
