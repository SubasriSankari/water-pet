# NOTICE — licensing and third-party content

## This project

Water Pet's source code and all assets committed to this repository
(`pirate_walker.gif`, `splash.gif`, `sounds/*.wav`) are original work,
generated entirely by the included scripts, and licensed under the MIT
License (see [LICENSE](LICENSE)).

## Dependencies

| Dependency | License | Notes |
|---|---|---|
| [PyQt6](https://pypi.org/project/PyQt6/) (Riverbank Computing) | **GPL v3** (or commercial) | Not bundled in this repo; installed by the user via pip |
| [Qt 6](https://www.qt.io/) | LGPL v3 / GPL | Pulled in by PyQt6 |
| [Pillow](https://pypi.org/project/pillow/) | MIT-CMU | Only needed to regenerate assets |
| [PyInstaller](https://pyinstaller.org/) | GPL v2 with bootloader exception | Only needed to build the exe; the exception means it does not impose GPL on your app |

### What PyQt6's GPL means for you

- **Running or modifying this source**: nothing special. You install PyQt6
  yourself; this repository contains only MIT-licensed code.
- **Distributing a built binary** (e.g. the PyInstaller `WaterPet.exe`):
  the binary embeds PyQt6, so the combined work must be distributed under
  GPLv3-compatible terms. MIT is GPL-compatible, and this public source
  repository satisfies the source-availability requirement — keep a link
  to it alongside any binary you share. If you need to ship a closed-source
  binary instead, Riverbank sells commercial PyQt licenses.

## Third-party characters

This repository deliberately ships **no third-party characters**. The
config supports pointing `GIF_PATH` at your own GIF — including fan art of
copyrighted characters (e.g. anime characters) — for **personal use on
your own machine**. Do not commit or redistribute such GIFs with this
project; they are not covered by this project's license.

"Shimeji" is used descriptively for the desktop-pet genre. This project is
not affiliated with any anime, manga, or software of that name.
