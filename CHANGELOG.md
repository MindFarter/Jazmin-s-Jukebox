# Changelog

All notable changes to Jazmin's JukeBox. Versions follow [Semantic Versioning](https://semver.org/) (0.x = still being built).

## [0.0.2] — 2026-12-18

Moves the JukeBox to a bigger screen and a single power supply.

> **Not yet tested on real hardware.** This release was written from the Osoyoo specification page and checked in the off-Pi simulator (`sim/`). See [docs/HARDWARE.md](docs/HARDWARE.md) for the items to confirm (marked ⚠).

### Changed
- **Screen:** Pi Hut 2" SPI display (240×320, ST7789T3 + CST816D) → **Osoyoo 3.5" HDMI capacitive touch screen V3.0 (480×320)**.
- **UI redesigned for 480×320** (2.25× the pixels): larger fonts, bigger buttons and touch targets (round buttons 58 px, 52 px station rows), 136 px album art (was 92), 28-bar equaliser, bigger splash artwork, rescaled popups. Layout constants moved into one block in `jukebox/jukebox.py`.
- **Power:** one **PA-1650-02 65 W 19 V 3.42 A** supply now feeds everything: it powers the DigiAMP+ (12–24 V input), which powers the Pi Zero 2 W, which powers the screen over USB.
- **Settings list:** swiping up now scrolls to later stations (natural direction).
- Splash gradient is computed once instead of on every frame.
- Installer: no longer enables SPI/I2C or installs `spidev`, `RPi.GPIO`, `smbus2` or the device-tree compiler; adds `python3-evdev`, puts the service user in the `video` and `input` groups, and stops the text console from drawing over the UI (`consoleblank=0 vt.global_cursor_default=0`).
- Config (`radio/jukebox.json`): `display` is now just `{"device": "/dev/fb0"}`; `touch` gains `device` and `name_hint`; `music_dir` is `/var/lib/mopidy/music`. **Existing installs keep their old `/etc/jukebox/jukebox.json`; copy the new one over it** (the installer never overwrites your edits).

### Added
- `jukebox/fbdisplay.py` — HDMI framebuffer driver (auto-detects the framebuffer size and scales if it differs from 480×320).
- `jukebox/touch.py` — USB touchscreen driver (evdev): finds the panel, scales coordinates, and creates tap / double-tap / long-press / swipe gestures in software.
- Version number (`__version__` in `jukebox/jukebox.py`, printed at start-up), this changelog, and a full project floorplan in the README plus an interactive one at `docs/floorplan.html`.
- Hardware guide rewritten: new parts list, cabling (mini-HDMI→micro-HDMI, micro-USB OTG→USB-C), power chain, and a warning that 19 V lets the amp exceed the speakers' 15 W rating.

### Removed
- SPI display driver (`jukebox/display.py`) and I2C touch driver.
- The screen-SD-card music slot (`overlays/jazmin-sd.dts`, `/mnt/screen-sd`): the new screen has no SD slot. Music now lives on the Pi's own SD card and is uploaded through the Samba share.
- Display wiring table and GPIO pin settings (the screen no longer uses GPIO).
- Software backlight dimming over GPIO: "dim" now blanks the picture (HDMI has no backlight pin).

### Known limits
- Only one USB data port on the Pi Zero 2 W, and the touch cable uses it (a powered hub is needed for a USB music stick).
- The UI does not enforce a volume cap.

## [0.0.1] — initial release

- 2" SPI touchscreen jukebox UI (320×240), Mopidy + Iris, Samba music share, DigiAMP+ audio, music on the screen's SD slot, MIT licence.
