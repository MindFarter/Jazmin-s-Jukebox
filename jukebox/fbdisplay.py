"""
HDMI framebuffer display driver for Jazmin's JukeBox (v0.0.2).

Draws straight into the Linux framebuffer (/dev/fb0), so the UI owns the
whole screen with no X11/Wayland. It works with the Osoyoo 3.5" HDMI screen
(480x320) and, because it reads the real framebuffer size, with any other
HDMI panel: if the framebuffer is not the size the UI was drawn at, each
frame is resized to fit.

Only needs Pillow. Same API the UI always used: blit(), set_backlight(),
close().
"""

import mmap
import os


class FbDisplay:
    def __init__(self, device="/dev/fb0"):
        sysdir = "/sys/class/graphics/" + os.path.basename(device)
        with open(sysdir + "/virtual_size") as f:
            self.width, self.height = (int(v) for v in f.read().strip().split(","))
        with open(sysdir + "/bits_per_pixel") as f:
            self.bpp = int(f.read())
        with open(sysdir + "/stride") as f:
            self.stride = int(f.read())
        if self.bpp not in (16, 32):
            raise RuntimeError(f"unsupported framebuffer depth: {self.bpp} bpp")
        self._fd = os.open(device, os.O_RDWR)
        self._map = mmap.mmap(self._fd, self.stride * self.height)
        self._on = True

    def _pack(self, image):
        if self.bpp == 32:
            return image.tobytes("raw", "BGRX")
        # RGB565, little-endian (what the Pi's fbdev uses)
        r, g, b = image.split()
        rb, gb, bb = r.tobytes(), g.tobytes(), b.tobytes()
        out = bytearray(len(rb) * 2)
        for i, (r8, g8, b8) in enumerate(zip(rb, gb, bb)):
            v = ((r8 >> 3) << 11) | ((g8 >> 2) << 5) | (b8 >> 3)
            out[2 * i], out[2 * i + 1] = v & 0xFF, v >> 8
        return bytes(out)

    def blit(self, image):
        if not self._on:
            return
        image = image.convert("RGB")
        if image.size != (self.width, self.height):
            image = image.resize((self.width, self.height))
        data = self._pack(image)
        row = self.width * self.bpp // 8
        if self.stride == row:
            self._map[:len(data)] = data
        else:  # padded rows
            for y in range(self.height):
                self._map[y * self.stride:y * self.stride + row] = data[y * row:(y + 1) * row]

    def set_backlight(self, on):
        """HDMI has no backlight pin: 'off' blanks the picture (black)."""
        self._on = True
        if not on:
            self._map[:] = bytes(len(self._map))
        self._on = bool(on)

    def close(self):
        self.set_backlight(False)
        self._map.close()
        os.close(self._fd)
