# AJAZZ AK820 Pro USB protocol

Recovered by reverse engineering the vendor's Windows configurator (`DeviceDriver.exe` v1.0.0.5).
The keyboard exposes four HID interfaces. Two of them are used here:

- **interface 3**, usage page `0xff13`: 64-byte feature reports (no report ID) carry commands
- **interface 2**, usage page `0xff68`: 4096-byte output reports carry screen data

Every command is a session: `04 18` (begin) … `04 02` (end), and lighting commands also send `04 F0`.
A header packet `04 <op>` holds the number of data packets that follow in byte 8 (bytes 8–9 for the screen).
Data blocks end with `AA 55`. The vendor app waits 35 ms between packets and reads a feature report back
after each header (`04 18` answers `04 18 00 01`).

| Op | Function | Data |
|---|---|---|
| `13` | lighting effect | 1 packet: `[0]` mode, `[1..3]` R G B, `[8]` rainbow, `[9]` brightness 0-5, `[10]` speed 0-5, `[11]` direction, `[14..15]` `AA 55` |
| `13` + `23` | per-key colors | mode `0x80` with `[9]` brightness, then 9 packets: 144 × (index, R, G, B), last two bytes `AA 55` |
| `72` | screen | `[2]` slot (1), `[8..9]` number of 4 KiB chunks; payload = 256-byte header (frame count, then one delay per frame in 2 ms units, padded with `FF`) + frames as 128×128 little-endian RGB565, padded with `FF` to 4 KiB |
| `20` | live per-key colors (music mode) | no `04 18`/`04 F0`, not saved: header byte 8 = 8, then 512 bytes of consecutive (index, R, G, B) entries, then `04 02`. Vendor waits 5 ms around headers and 2 ms between data packets. When frames stop, the keyboard returns to its saved effect by itself |
| `28` | clock | `[1]` 1, `[2]` `5A`, `[3..8]` year−2000, month, day, hour, minute, second, `[10]` weekday (Sunday = 0), `[62..63]` `AA 55` |

Mode numbers and per-key indices come from the vendor's default effect table and `rgb-keyboard.xml`;
both are in [`ak820.py`](../ak820.py).

## 2.4 GHz dongle

The receiver is `0c45:fdfd`. It has no feature reports: commands are 32-byte output reports (no report ID) on
**interface 3**, usage page `0xff60`, and there is no begin/end session.

`[0]` op, `[1]` data length, `[2]` chunk number, `[3..30]` up to 28 data bytes, `[31]` sum of bytes 0-30 modulo 256

The keyboard answers in about 15 ms with a report that repeats bytes 0 and 2. No answer means it is asleep, off or
not in 2.4G mode. Every open handle receives every reply.

| Op | Function | Data |
|---|---|---|
| `02` | info | none. Reply: `[7..8]` vendor ID, `[9..10]` product ID, `[11..12]` firmware version, little-endian |
| `05` | lighting effect | the first 16 bytes of the cable's packet (they already end in `AA 55`) |
| `0C` | clock | the first 14 bytes of the cable's packet, then `AA 55` |
| `20` | status | `[1]` = 1, no data. Reply `[3]` is meant to be the battery level, but it was always `FF` on the keyboard tested |

Checked on an AK820 Pro with firmware 1.14 and dongle version 1.38. The frame format comes from
[ak820-mac](https://github.com/gha-projects/ak820-mac/blob/main/docs/receptor-24g.md) and
[ak820ctl](https://github.com/DarkTiengo/ak820ctl), which also describe key remapping and macros through the dongle.

## Web-driver firmware

Some AK820 Pro keyboards have the same USB IDs (`0c45:800a`, `0c45:8009`) but another firmware (seen on 1.07 and 1.16),
made for AJAZZ's web driver. It has no `0xff13`, so tell the two apart by the interfaces, never by the ID:

- usage page `0xff68`: commands (on the firmware above this page carries the screen data)
- usage page `0xff67`: screen data, 4104-byte output reports

Both use output reports without a report ID. A command is one or more packets of the interface's report size:

`[0]` `AA`, `[1]` op, `[2]` data length in this packet, `[3..4]` offset of this packet's data, `[6]` 1 on the last packet,
`[8..]` data. The answer is `55`, op, ..., with its data at `[8]`.

| Op | Function | Data |
|---|---|---|
| `10` | info | send 48 zero bytes' worth of packets. Reply: `[4..5]` vendor ID, `[6..7]` product ID, `[8..9]` firmware, `[22..23]` most frames the screen holds |
| `23` | lighting effect | the first 16 bytes of the feature-report packet above, with `[4]` = `FF` |
| `24` | per-key colors, kept by the keyboard | first `23` with mode `0x80`, then 512 bytes: 128 slots of key number, r, g, b, with the key numbers of `32` |
| `32` | one real-time frame of key colors (music) | 4 bytes per key: key number, r, g, b. Keys count from 0 in rows of 16: with the light index of the other firmware, `(i - 1) / 18 * 16 + (i - 1) % 18`; `97` and `98` are the extra ISO keys. The web driver's Spanish and US layouts have End at `107`, but a Spanish keyboard with firmware 1.16 reports that one as always dark and lights `104`. The web driver sends it for its music mode; the keyboard answers each packet with its data |
| `34` | clock | `5A 01 5A`, year-2000, month, day, hour, minute, second, weekday (Sunday = 0), padded to 24 bytes |
| `50` | screen, on `0xff67` | `AA 50`, packet number, packet count (2 bytes each), `50 06`, then the data. Same header and frames as above, but `00` in place of the last frame's delay. Each packet is answered `55 41` |

`10`, `23`, `32`, `34` and `50` were tested on firmware 1.16; `24` is not tested here yet. `32` comes from the web driver's
own code, the rest from [ak820pro-modder](https://github.com/wsclx/ak820pro-modder) (firmware 1.07) and
[ak820-screen](https://github.com/fromagge/ak820-screen) (firmware 1.16).
