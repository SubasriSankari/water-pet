# Water Pet v1.2.0 — Release Notes

*2026-12-31*

Volume control and hands-free releases.

## What's new

- **Volume control** — new `VOLUME` setting in `config.json` (0–100,
  0 mutes). Loudness is now applied at playback through Qt's audio engine,
  so changing it is an edit-and-restart away; no more regenerating WAV
  files. Sounds are preloaded at startup, and a fixed-volume fallback
  keeps audio working even without Qt's audio module.
- **Automated releases** — pushing a `v*` tag now builds `WaterPet.exe` on
  a Windows CI runner and publishes a GitHub release with the exe attached
  automatically. Grab the exe from this release's assets below.
- **Mute toggle** — 🔇 in the tray menu silences both sounds instantly,
  without losing your volume setting, and persists across restarts.
- **Config migration** — upgrading adds any new settings to your existing
  `config.json` with their defaults, keeping your values untouched.

## Upgrading from v1.1.0

Replace `water_pet.pyw` (or download the attached exe). On next start your
`config.json` gains the `VOLUME` key automatically.

## Known limitations

- Windows only.
- A pet that spawns while the screen is locked walks invisibly.
- Reminders land within ~30 s of the exact interval.
- Brief stutter possible when crossing monitors with different DPI scaling.

## Licensing in brief

Code and bundled assets are MIT. PyQt6 is GPLv3: distributing a built exe
must satisfy GPLv3's source-availability terms — this public repo does.
Details in NOTICE.md.
