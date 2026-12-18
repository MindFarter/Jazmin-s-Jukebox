"""
USB capacitive touch driver for Jazmin's JukeBox (v0.0.2).

The Osoyoo 3.5" HDMI screen reports touch as a standard USB HID touchscreen
(Linux evdev), so no I2C wiring or vendor driver is needed. This module
finds the touchscreen, scales its raw coordinates to the UI's pixel grid
and turns the raw finger events into the UI's gestures:

    tap, double_tap, long_press, swipe_up/down/left/right
    (swipe_up = finger moved up the screen)
"""

import select
import threading
import time

try:
    import evdev
    from evdev import ecodes
except ImportError:  # allows simulation off-Pi
    evdev = None

SWIPE_PX = 50          # finger travel (UI pixels) that counts as a swipe
LONG_PRESS_S = 0.7
DOUBLE_TAP_S = 0.30


class TouchEvent:
    __slots__ = ("kind", "x", "y")

    def __init__(self, kind, x=None, y=None):
        self.kind = kind      # "tap", "double_tap", "swipe_*", "long_press"
        self.x = x
        self.y = y

    def __repr__(self):
        return f"<TouchEvent {self.kind} ({self.x},{self.y})>"


def find_touchscreen(name_hint=None):
    """Return the first evdev device that reports absolute X/Y plus a touch."""
    for path in evdev.list_devices():
        dev = evdev.InputDevice(path)
        caps = dev.capabilities().get(ecodes.EV_ABS, [])
        codes = {c[0] if isinstance(c, tuple) else c for c in caps}
        has_xy = {ecodes.ABS_X, ecodes.ABS_Y} <= codes or \
            {ecodes.ABS_MT_POSITION_X, ecodes.ABS_MT_POSITION_Y} <= codes
        if has_xy and (not name_hint or name_hint.lower() in dev.name.lower()):
            return dev
        dev.close()
    return None


class UsbTouch:
    """evdev touchscreen reader with a background thread."""

    def __init__(self, width=480, height=320, device=None, name_hint=None,
                 swap_xy=False, flip_x=False, flip_y=False):
        self.width, self.height = width, height
        self.swap_xy, self.flip_x, self.flip_y = swap_xy, flip_x, flip_y
        self._queue = []
        self._lock = threading.Lock()
        self._running = False
        self._thread = None
        self._last_touch_time = time.monotonic()
        self._dev = (evdev.InputDevice(device) if device
                     else find_touchscreen(name_hint))
        if self._dev is None:
            raise RuntimeError("no USB touchscreen found "
                               "(is the screen's Type-C touch cable plugged in?)")
        print(f"[jukebox] touchscreen: {self._dev.name} ({self._dev.path})")
        try:
            self._dev.grab()      # keep taps away from the Linux console
        except OSError:
            pass
        mt = ecodes.ABS_MT_POSITION_X in dict(
            self._dev.capabilities().get(ecodes.EV_ABS, []))
        self._ax = ecodes.ABS_MT_POSITION_X if mt else ecodes.ABS_X
        self._ay = ecodes.ABS_MT_POSITION_Y if mt else ecodes.ABS_Y
        self._info = {a: self._dev.absinfo(a) for a in (self._ax, self._ay)}
        self._raw = {self._ax: 0, self._ay: 0}
        self._touching = False
        self._down = False
        self._start = (0, 0)
        self._last = (0, 0)
        self._down_t = 0.0
        self._last_tap_t = 0.0

    # -- coordinates ---------------------------------------------------------
    def _to_screen(self):
        fx = [(self._raw[a] - self._info[a].min) /
              max(1, self._info[a].max - self._info[a].min)
              for a in (self._ax, self._ay)]
        if self.swap_xy:
            fx.reverse()
        if self.flip_x:
            fx[0] = 1 - fx[0]
        if self.flip_y:
            fx[1] = 1 - fx[1]
        return (int(fx[0] * (self.width - 1)), int(fx[1] * (self.height - 1)))

    # -- gestures ------------------------------------------------------------
    def _frame(self):
        """Called on every SYN_REPORT: one complete update of the finger."""
        now = time.monotonic()
        self._last_touch_time = now
        if self._touching:
            self._last = self._to_screen()
            if not self._down:
                self._down, self._start, self._down_t = True, self._last, now
        elif self._down:
            self._down = False
            self._finish(now)

    def _finish(self, now):
        sx, sy = self._start
        dx, dy = self._last[0] - sx, self._last[1] - sy
        if max(abs(dx), abs(dy)) >= SWIPE_PX:
            if abs(dx) > abs(dy):
                self._emit(TouchEvent("swipe_right" if dx > 0 else "swipe_left"))
            else:
                self._emit(TouchEvent("swipe_down" if dy > 0 else "swipe_up"))
        elif now - self._down_t > LONG_PRESS_S:
            self._emit(TouchEvent("long_press", sx, sy))
        elif now - self._last_tap_t < DOUBLE_TAP_S:
            self._emit(TouchEvent("double_tap", sx, sy))
            self._last_tap_t = 0.0
        else:
            self._emit(TouchEvent("tap", sx, sy))
            self._last_tap_t = now

    def _handle(self, ev):
        if ev.type == ecodes.EV_ABS and ev.code in self._raw:
            self._raw[ev.code] = ev.value
        elif ev.type == ecodes.EV_ABS and ev.code == ecodes.ABS_MT_TRACKING_ID:
            self._touching = ev.value != -1
        elif ev.type == ecodes.EV_KEY and ev.code == ecodes.BTN_TOUCH:
            self._touching = bool(ev.value)
        elif ev.type == ecodes.EV_SYN and ev.code == ecodes.SYN_REPORT:
            self._frame()

    def _emit(self, event):
        with self._lock:
            self._queue.append(event)
            del self._queue[:-32]     # keep the queue bounded

    # -- public API ----------------------------------------------------------
    def start(self):
        if self._thread is not None:
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self):
        while self._running:
            try:
                if select.select([self._dev.fd], [], [], 0.2)[0]:
                    for ev in self._dev.read():
                        self._handle(ev)
            except OSError:
                time.sleep(1.0)      # unplugged; keep the UI alive

    def stop(self):
        self._running = False
        self._thread = None

    def get_events(self):
        """Return and clear queued touch events."""
        with self._lock:
            events, self._queue = self._queue, []
        return events

    def seconds_since_touch(self):
        return time.monotonic() - self._last_touch_time
