# Water Pet v1.3.0 — Release Notes

*2026-12-31*

A friendly first run.

## What's new

- **First-run welcome** — on a machine with no `config.json`, double-clicking
  the app now opens a small setup dialog: reminder interval, your own
  character GIF, and Start with Windows. Then a tray balloon shows you where
  the icon lives (Windows hides new tray icons under the **^** arrow), and
  the pet walks across once as a hello. No more "I double-clicked and
  nothing happened".
- **"Already running" alert** — a second launch now says so and points at
  the tray icon, instead of exiting silently.
- **Custom GIFs beside the exe now work** — dropping e.g. `my_pet.gif` next
  to `WaterPet.exe` and naming it in `config.json` previously did nothing:
  the exe only looked inside its own bundled assets. Fixed; the folder next
  to the script/exe is checked first.

## It's a portable app

There is no installer. The exe runs from whatever folder it sits in,
creates `config.json` there, and briefly unpacks itself to temp while
running (hence a few seconds of silence on the very first double-click —
the welcome dialog now fills that gap). To remove it: exit, untick Start
with Windows if you enabled it, delete the folder.

## Upgrading from v1.2.0

Replace `water_pet.pyw` or download the attached exe. Your existing
`config.json` is untouched (and skips the welcome dialog, which is for
first runs only).

## Known limitations

- Windows only.
- A pet that spawns while the screen is locked walks invisibly.
- Reminders land within ~10 s of the exact interval.
- Brief stutter possible when crossing monitors with different DPI scaling.

## Licensing in brief

Code and bundled assets are MIT. PyQt6 is GPLv3: distributing a built exe
must satisfy GPLv3's source-availability terms — this public repo does.
Details in NOTICE.md.
