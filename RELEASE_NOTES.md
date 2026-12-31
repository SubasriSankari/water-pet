# Water Pet v1.1.0 — Release Notes

*2026-12-31*

Quality-of-life release: configuration without code editing, and state
that survives restarts.

## What's new

- **`config.json`** — all settings (interval, character GIF, scale, speed,
  direction, monitors, bubble text, sounds, splash) now live in a JSON
  file created next to the script or exe on first run. Edit it, hit
  tray → Restart (reload config), done. Typos are ignored safely and a
  broken file falls back to defaults. Exe users can finally customize
  without rebuilding.
- **Persistent pause and countdown** — pausing survives a restart or
  reboot, the Pause/Resume menu label restores correctly, and the running
  countdown is remembered. A reminder that came due while the app was off
  fires about 60 seconds after the next start instead of being forgotten.

## Upgrading from v1.0.0

Replace `water_pet.pyw` (or rebuild the exe). On first run a `config.json`
appears next to it — move any customizations you had made in the old
`CONFIG` dict into that file. Everything else is unchanged.

## Known limitations

- Windows only.
- A pet that spawns while the screen is locked walks invisibly.
- Reminders land within ~30 s of the exact interval.
- Brief stutter possible when crossing monitors with different DPI scaling.

## Licensing in brief

Code and bundled assets are MIT. PyQt6 is GPLv3: distributing a built exe
must satisfy GPLv3's source-availability terms — this public repo does.
Details in NOTICE.md.
