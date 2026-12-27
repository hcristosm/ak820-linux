<div align="center">

<img src="ak820.png" width="96" alt="">

# ak820-linux

**RGB lighting, screen GIFs and music mode for the AJAZZ AK820 Pro keyboard, on Linux.**<br>
No Windows, no vendor software: one download that runs on most distros.

[![Latest release](https://img.shields.io/github/v/release/hcristosm/ak820-linux?label=release)](https://github.com/hcristosm/ak820-linux/releases/latest)
[![License: MIT](https://img.shields.io/github/license/hcristosm/ak820-linux)](LICENSE)

<img src="docs/screenshots/effects.png" height="320" alt="Effects page of the GUI">
<img src="docs/keyboard-screen.gif" height="320" alt="A GIF sent with ak820, playing on the keyboard's screen">

</div>

## Quick start

```sh
curl -LO https://github.com/hcristosm/ak820-linux/releases/latest/download/ak820-x86_64.AppImage
chmod +x ak820-x86_64.AppImage
./ak820-x86_64.AppImage
```

The AppImage includes Python and Qt. The first time, it asks for your password
once so your user can open the keyboard (it installs a udev rule). Connect the keyboard with the USB cable, or
through its [2.4 GHz dongle](#24-ghz-dongle) for effects and the clock. Bluetooth is not supported.

Runs on x86_64 distros with glibc 2.35 or newer: Ubuntu 22.04, Debian 12, Fedora 36, Linux Mint 21 and
anything newer. Want it in your app menu? [Gear Lever](https://flathub.org/apps/it.mijorus.gearlever) or
[AppImageLauncher](https://github.com/TheAssassin/AppImageLauncher) add it for you.

## Features

- **20 lighting effects** with color, rainbow, brightness, speed and direction
- **Per-key colors**: click keys to paint them
- **Screen**: preview and send images, GIFs and Telegram WebM stickers (up to 140 frames) to the 0.85" 128×128 display
- **Clock**: sync the screen clock to your PC
- **Music mode**: the keys react to whatever your PC is playing (level meter, center, spectrum or beat pulse)
- **Profiles** in the GUI, and a command line for scripts

| Per-key colors | Screen | Music |
|---|---|---|
| ![Per-key colors page](docs/screenshots/per-key.png) | ![Screen page](docs/screenshots/screen.png) | ![Music page](docs/screenshots/music.png) |

Settings are remembered between runs, in `~/.config/ak820/config.json`. In **Profile** (bottom of the
sidebar), type a name and Save; Load fills in the pages and applies the profile's lighting (the screen image is
remembered but not re-sent, since uploads are slow); Delete asks first.

### 2.4 GHz dongle

With the switch on 2.4G and the dongle plugged in, the same commands and the GUI work without the cable. The cable
is used when both are there.

| | USB cable | 2.4 GHz dongle |
|---|---|---|
| Lighting effects, clock, `ak820 info` | yes | yes |
| Per-key colors, screen images, music mode | yes | no |

Upgrading from 0.3.3 or older: run `ak820 setup` once more, so the udev rule also covers the dongle.

### Telegram video stickers and emoji

Install `ffmpeg` with the `libvpx-vp9` decoder on your system for WebM support, even if you use the AppImage.
Other image formats work without FFmpeg.

In **Screen**, choose the exported `.webm` file directly. Use **Crop to fill** or **Fit with borders** and
pick a **WebM background** for transparent areas. Check the animation, then click **Send to screen** to replace
the current picture. The preview and upload use the same first 140 frames. The original file stays unchanged.

## Tested on

| Distro | How | Version |
|---|---|---|
| Linux Mint 22.3 (Cinnamon) | AppImage and `install.sh` | 0.3.3 |
| Fedora 44 (KDE Plasma, Wayland) | AppImage and `install.sh` | 0.3.3 |
| Ubuntu 26.04 LTS (GNOME) | AppImage and `install.sh` | 0.3.3 |
| Ubuntu 26.10 | AppImage | 0.3.3 |
| Debian 13 (GNOME) | AppImage and `install.sh` | 0.3.3 |
| Linux Mint 27 (Cinnamon) | AppImage | 0.3.3 |
| Arch Linux | AppImage | 0.3.3 |
| CachyOS | AppImage | 0.3.3 |
| Nobara | AppImage | 0.3.3 |
| Fedora Silverblue 45 | AppImage | 0.3.3 |
| Red Hat Enterprise Linux 10 | AppImage | 0.3.3 |
| openSUSE Tumbleweed | AppImage | 0.3.3 |

Tried it on another distro? [Open an issue](https://github.com/hcristosm/ak820-linux/issues) and say whether it
worked, so this table can grow.

| Keyboard | USB ID | Status |
|---|---|---|
| AJAZZ AK820 Pro, wired USB | `0c45:8009` | effects, per-key colors, screen GIF and clock verified on the keyboard |
| AJAZZ AK820 Pro, 2.4 GHz dongle | `0c45:fdfd` | effects and clock accepted by the keyboard (firmware 1.14, dongle 1.38) |
| AJAZZ AK820 Pro, web-driver firmware | `0c45:800a`, `0c45:8009` | effects, clock, `info` and screen written from other projects' notes, **not tested on a keyboard yet** ([#1](https://github.com/hcristosm/ak820-linux/issues/1)); no per-key colors or music |

## Command line

The AppImage takes the same commands as `ak820` (`./ak820-x86_64.AppImage mode static -c 00ff88`).

```sh
ak820 mode static -c 00ff88 -b 5              # solid color, brightness 0-5
ak820 mode rolling -s 4 -d 1                  # no -c = rainbow; speed 0-5; direction 0/1
ak820 keys --all 101010 w=ff0000 a=ff0000 s=ff0000 d=ff0000
ak820 keys --list                             # key names
ak820 screen picture.gif                      # also png/jpg; --fit pad keeps the whole image
ak820 screen sticker.webm --fit pad           # Telegram VP9 video, black background
ak820 time                                    # sync the clock
ak820 music -g 1.5                            # react to the system audio until Ctrl-C; -g = sensitivity
ak820 music --style spectrum --colors rainbow # styles: meter center spectrum pulse
ak820 music --style pulse --colors ff0080-00ffff   # colors: classic, rainbow, or two colors
ak820 info                                    # cable or dongle, and the keyboard's firmware version
ak820 setup                                   # install the udev rule (only needed once)
ak820 --version
```

Effects: `off static singleon singleoff glittering falling colourful breath spectrum outward scrolling
rolling rotating explode launch ripples flowing pulsating tilt shuttle` (or their numbers 0-19).
Direction `0` = left→right / down, `1` = right→left / up. Rolling moves horizontally and scrolling vertically.

## Troubleshooting

- **`no permission to open /dev/hidraw…`**: run `ak820 setup` (`./ak820-x86_64.AppImage setup`), or accept
  the GUI's offer. Unplug and replug the keyboard if it still fails.
- **`AK820 not found`**: use the USB cable or the dongle (not Bluetooth) and check that `lsusb` lists `0c45:8009` or
  `0c45:800a` (cable), or `0c45:fdfd` (dongle).
- **`this AK820 firmware is not supported yet`**: your keyboard has interfaces this project doesn't know. Please open an
  issue with that whole line.
- **The picture is gone after unplugging** (web-driver firmware): other projects report that firmware 1.16 keeps
  uploads only until the cable is unplugged or the mode switch is moved. Send it again.
- **`the keyboard did not answer through the dongle`**: set the keyboard's switch to 2.4G and press a key to wake it.
- **The AppImage doesn't start and mentions FUSE**: install your distro's `fuse3` package, or run it with
  `--appimage-extract-and-run`.
- **Music mode stays dark**: it needs `parec` (package `pulseaudio-utils`; works with PipeWire too) and
  something playing.
- **From source, the GUI quits with `Could not load the Qt platform plugin "xcb"`**: install `libxcb-cursor0`
  (Debian/Ubuntu) or `xcb-util-cursor` (Fedora/Arch). The AppImage already has it.

## Install from source

For a native install with a menu entry, or to hack on the code. Needs Python 3 with PySide6 (Qt 6) and Pillow:

<details>
<summary>Dependencies per distro</summary>

```sh
sudo dnf install python3-pyside6 python3-pillow                 # Fedora
sudo apt install python3-pyside6.qtwidgets python3-pil          # Debian 13+ / Ubuntu 24.10+
sudo apt install python3-pip python3-pil libxcb-cursor0         # Ubuntu 24.04 / Linux Mint 22 (no PySide6 package),
pip install --user --break-system-packages PySide6              #   then PySide6 from pip
pip install --user PySide6 pillow                               # anything else
```

A PySide6 from pip (Qt 6.5+) needs `libxcb-cursor0` (Debian/Ubuntu) or `xcb-util-cursor` (Fedora/Arch) to open
its window on X11. Ubuntu 24.04 refuses `pip install` outside a virtualenv unless you pass
`--break-system-packages`; with `--user` it only writes to `~/.local`, not to the system's Python.

Music mode also needs `parec` (package `pulseaudio-utils`), and its spectrum style needs numpy (`python3-numpy`).

</details>

```sh
git clone https://github.com/hcristosm/ak820-linux
cd ak820-linux
./install.sh
```

`install.sh` copies the program to `~/.local/share/ak820`, adds `ak820` and `ak820-gui` to `~/.local/bin`,
creates an "AJAZZ AK820 Pro" entry in the app menu, and installs the udev rule (asks for your password once).
`./install.sh --uninstall` removes everything. You can also run `./ak820.py` or `./ak820_gui.py` straight from
the cloned folder.

Self-checks that need no keyboard: `ak820 selftest` (packet builders) and `ak820-gui selftest` (settings and
profiles survive a restart). Build the AppImage yourself with `./appimage/build.sh`. Prefer a lighter GUI without
Qt? The Tkinter version lives on the [`tk-gui`](https://github.com/hcristosm/ak820-linux/tree/tk-gui) branch.

## How it works

The USB protocol was recovered by reverse engineering the vendor's Windows configurator; it is written up in
[docs/PROTOCOL.md](docs/PROTOCOL.md). The dongle's protocol was documented first by
[ak820-mac](https://github.com/gha-projects/ak820-mac) and [ak820ctl](https://github.com/DarkTiengo/ak820ctl).
Not implemented: key remapping and macros.
Music styles are this project's own, not the vendor's.

## License

MIT. Unofficial project, not affiliated with or endorsed by AJAZZ.
