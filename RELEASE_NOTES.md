# Water Pet v1.3.1 — Release Notes

*2026-12-31*

A prettier first impression. Polish release on top of v1.3.0's first-run
experience, shaped by real first-user feedback.

## What's new

- **Redesigned welcome dialog** — the first-run setup is now a proper card
  layout: centered title, a **live animated preview of your character**
  (pick a GIF and watch it swap in instantly), settings in a clean white
  card on a water-blue background, and one large obvious start button.
- **Friendlier interval control** — big round **− / +** buttons stepping
  5 minutes (5–240) replace the tiny native spinbox arrows, which were
  hard to hit and rendered oddly on dark Windows themes.
- **A checkbox that looks like one** — "Start automatically with Windows"
  now shows a clear custom checkbox (blue fill, white checkmark) and is
  **on by default**.

## From v1.3.0 (if you're coming from v1.2.0 or earlier)

- First-run welcome dialog, tray balloon, and a hello walk — double-clicking
  the exe on a fresh machine visibly does something.
- A second launch shows an "already running" message instead of silence.
- Custom GIFs dropped next to the exe now actually load.

## It's a portable app

No installer. The exe runs from its folder, keeps `config.json` there, and
briefly unpacks to temp while running. To remove: exit, untick Start with
Windows, delete the folder.

## Upgrading

Replace `water_pet.pyw` or download the attached exe. An existing
`config.json` is kept and skips the welcome dialog (first runs only).

## Known limitations

- Windows only.
- A pet that spawns while the screen is locked walks invisibly.
- Reminders land within ~10 s of the exact interval.
- Brief stutter possible when crossing monitors with different DPI scaling.

## Licensing in brief

Code and bundled assets are MIT. PyQt6 is GPLv3: distributing a built exe
must satisfy GPLv3's source-availability terms — this public repo does.
Details in NOTICE.md.
