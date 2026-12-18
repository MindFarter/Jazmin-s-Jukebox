# Hardware guide — Jazmin's JukeBox (v0.0.2)

> **Status:** v0.0.2 moves the project from the 2" SPI screen to the Osoyoo 3.5" HDMI screen. It was built from the manufacturer's specification page and checked in the off-Pi simulator (`sim/`), **not yet on real hardware**. Items marked ⚠ below are things to confirm when you build it.

## Parts list

| Part | Notes |
|---|---|
| Raspberry Pi Zero 2 W | the computer |
| IQaudio DigiAMP+ (TAS5756M) | amplifier / DAC, powers the Pi through the GPIO header |
| [Osoyoo 3.5" HDMI capacitive touch screen V3.0](https://osoyoo.com/2024/11/25/osoyoo-3-5-inch-hdmi-capacitive-touch-screen-v3-0/) | 480 × 320, micro-HDMI video in, USB Type-C for touch **and** power |
| PA-1650-02 power supply, 65 W, 19 V 3.42 A | one supply for the whole jukebox (see "Power") |
| Mini-HDMI (Pi Zero) → micro-HDMI (screen) cable | the Pi Zero 2 W has a *mini* HDMI port, the screen has a *micro* one |
| Micro-USB OTG adapter + USB-A → USB-C cable | Pi Zero data port → screen's Type-C port (touch + 5 V) |
| 2 × 15 W 4 Ω speakers | |
| MicroSD card, 16 GB+ | OS **and** the music library |
| Pi Zero → HAT adapter / header extender | the DigiAMP+ is a full-size HAT |

## The system

```
                  Wi-Fi ───────┐
    Phone (Iris UI, Samba)     ▼
                         Pi Zero 2 W ──── microSD (OS + music)
                    ┌─────────────────┐
                    │ mini-HDMI       ├──► micro-HDMI ┐
                    │ micro-USB (data)├──► USB-C ─────┤  Osoyoo 3.5" screen
                    │                 │               │  480x320, touch + 5 V
                    │ GPIO header     │               ┘
                    └────────┬────────┘
                             │  I2S + I2C + 5 V to the Pi
                       IQaudio DigiAMP+ ◄──── 19 V 3.42 A (PA-1650-02)
                             │
                     ┌───────┴───────┐
                  Speaker L       Speaker R
                  (15 W 4 Ω)      (15 W 4 Ω)
```

## Screen wiring (no soldering, no GPIO)

| Cable | From | To | Carries |
|---|---|---|---|
| Mini-HDMI → micro-HDMI | Pi Zero 2 W "HDMI" | screen "HDMI" (micro) | picture |
| Micro-USB OTG adapter + USB-A → USB-C | Pi Zero 2 W **"USB"** port (the inner one, *not* "PWR IN") | screen Type-C | touch **and** the screen's 5 V |

The screen draws about 5 V × 0.2–0.23 A at full brightness (manufacturer figures), so the Pi's USB port can power it. Don't connect anything to the Pi's "PWR IN" micro-USB port: the DigiAMP+ powers the Pi.

The screen has a brightness button (10 % steps) and a power switch on its edge. It is 5-point capacitive touch; the JukeBox uses single-finger tap, hold and swipe.

Mechanical: 93.44 × 60.00 × 7.00 mm, display area 73.44 × 48.96 mm, M2.5 mounting threads (the page gives no hole drawing; measure yours before cutting a case).

### Screen resolution

The screen's native resolution is **480 × 320**. The UI is drawn at 480 × 320 and written straight into the Linux framebuffer. It reads the framebuffer's real size and scales each frame if that is different, so another mode still shows a (slightly stretched) picture instead of a blank screen.

Check what the Pi picked:

```bash
cat /sys/class/graphics/fb0/virtual_size   # expect 480,320
```

If you see something else (the manufacturer's page says to pick the resolution by hand in the desktop *Screen Configuration* tool, which Raspberry Pi OS Lite doesn't have), you can ask the kernel for the native mode by adding this to the single line in `/boot/firmware/cmdline.txt` and rebooting (⚠ untested):

```
video=HDMI-A-1:480x320@60
```

### Touch

The touch panel appears as a normal USB input device. Check it:

```bash
ls /dev/input/by-id/
sudo apt install evtest && sudo evtest      # touch the screen: ABS_X / ABS_Y lines scroll by
```

The JukeBox finds it automatically. If a tap lands in the wrong place (mirrored or swapped), edit `/etc/jukebox/jukebox.json` → `"touch"`: set `flip_x`, `flip_y` or `swap_xy` to `true`, then `sudo systemctl restart jazmin-jukebox`. With several input devices, set `"device": "/dev/input/eventN"` or `"name_hint": "<part of the device name>"`.

## Power: one 19 V supply for everything

```
 PA-1650-02 (19 V 3.42 A) ──► DigiAMP+ DC input ──► amp ──► speakers
                                       └─► 5 V via GPIO header ──► Pi Zero 2 W ──► USB ──► screen
```

- The DigiAMP+ accepts **12–24 V DC**, so 19 V is inside its range, and 65 W is far more than this build needs. The DigiAMP+ powers the Pi; the Pi powers the screen. Never connect a second supply to the Pi's own power input.
- ⚠ **Check the plug.** The PA-1650-02 has a fixed barrel plug and the DigiAMP+ has its own DC input. Confirm they are the same size and **centre-positive** before connecting (measure the plug, or check the supply's label). Use a matching adapter if not. Wrong polarity can destroy the board.
- ⚠ **19 V is louder than 12 V.** On the same speakers, 19 V lets the DigiAMP+ deliver considerably more than 15 W per channel into 4 Ω. Your speakers are rated 15 W: keep the volume modest, avoid sustained loud bass, and consider capping the maximum volume. The JukeBox does not enforce a volume cap.
- The UI's `OK` / `LOW` indicator shows the Pi's undervoltage flag. The Pi's 5 V rail now also feeds the screen, so if `LOW` ever appears, check the DigiAMP+ supply and cables first.
- Audio output is configured by `install.sh` via `dtoverlay=iqaudio-dacplus,auto_mute_amp` (the amp mutes itself when nothing plays). To keep it always on, change it to `unmute_amp` in `/boot/firmware/config.txt`.
- Speakers connect to the DigiAMP+ screw terminals — **observe polarity** (+/−) on both channels.

## Pi Zero 2 W + DigiAMP+ physical note

The DigiAMP+ is a full-size HAT. On a Zero 2 W you need a GPIO adapter cable/header expander to connect it. The screen uses no GPIO pins, so the DigiAMP+ now owns the whole header (v0.0.1's display wiring table is gone).

## Music storage

v0.0.1 kept music on the 2" screen's own SD slot. The Osoyoo HDMI screen has no SD slot, and the Pi Zero 2 W's only data USB port is used by the touch cable, so v0.0.2 keeps music on the **Pi's own microSD card** in `/var/lib/mopidy/music`. Fill it from any phone or PC through the `jukebox-music` Samba share (`\\jazmin.local\jukebox-music`), then run `sudo jukebox-scan`. To also use a USB stick, put a powered USB hub on the Pi's data port, plug both the touch cable and the stick into it, and add the stick to `media_dirs` in `/etc/mopidy/mopidy.conf`.

## First-boot checklist

1. The 19 V supply is on; the Pi's LED lights up and the screen shows boot text, then the JukeBox splash.
2. `cat /sys/class/graphics/fb0/virtual_size` prints `480,320`.
3. `ssh pi@jazmin.local` works and Iris loads on your phone.
4. Tapping the screen works (`sudo evtest` shows touch events).
5. Play a preset; music comes out of both speakers.

If the screen stays dark but everything else works: re-seat the HDMI cable, check `journalctl -u jazmin-jukebox -f` for a framebuffer error, and make sure the screen's power switch is on.
