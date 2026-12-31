# 💧 Water Pet — Desktop Shimeji Water Reminder

A tiny Windows system-tray utility. At a configurable interval, an animated
character walks across the bottom of your screen with a "Drink water!"
speech bubble, makes a soft water-drop sound, and disappears. Click the
character to dismiss it early — it bursts into a little water splash.

Built with PyQt6. Near-zero CPU and ~40 MB RAM while idle.

## Features

- 🚶 Transparent, frameless, always-on-top walking pet — never steals focus,
  never interrupts typing
- 🖥️ Walks across **all monitors**, stepping to each screen's own taskbar edge
  (stacked/overlapping layouts handled; taskbar height queried live from Windows)
- 🔔 **Wall-clock scheduling** — a reminder due during sleep fires within
  ~10 s of waking instead of drifting
- 🔊 Generated sound effects: a soft "bloop" on appear, a splash on dismiss
- 💦 One-shot water-splash animation where you click the pet
- ⏯️ Tray menu: last/next reminder times, Remind Now, Pause/Resume,
  Start with Windows, Restart (reload config), Exit
- 🔒 Single-instance guard with crash-safe stale-lock recovery (a second
  launch tells you it's already running instead of exiting silently)
- 👋 First-run welcome: a setup dialog (interval, your own GIF, autostart),
  a tray balloon showing where the icon lives, and a hello walk
- ⚙️ `config.json` for all settings (auto-created on first run); pause state
  and the running countdown survive restarts and reboots
- 🛠️ `water_pet_ctl.py` controller: `status | start | stop | enable | disable`

## Install & run

Requires Windows 10/11 and Python 3.10+.

```bash
py -m pip install PyQt6
py water_pet.pyw
```

Or double-click `water_pet.pyw` — `.pyw` runs without a console window.
A blue water-drop icon appears in the system tray (the icon is drawn in
code; no image files are required to run).

## First run & where things live (portable app)

Water Pet is **portable — there is no installation**. The script or exe runs
from whatever folder it sits in, and that folder is its home:

- `config.json` is created **next to the script/exe** on first run.
- The exe briefly unpacks itself to a temp folder while running (which is
  why the very first double-click can take ~5–15 s to show anything);
  Windows cleans that up automatically.
- To "uninstall", exit the app and delete its folder. If you enabled
  Start with Windows, toggle it off first (tray menu), or run
  `py water_pet_ctl.py disable`.

On the **first run** a small welcome dialog lets you pick the reminder
interval, your own character GIF, and whether to start with Windows. Then a
tray balloon points you at the icon and the pet walks across once as a hello.

**Finding the tray icon:** Windows hides new tray icons under the **^**
(hidden icons) arrow at the right end of the taskbar. To keep Water Pet
always visible, drag the droplet from the overflow flyout onto the taskbar
(or Settings → Personalization → Taskbar → Other system tray icons).

## Tray menu (right-click the blue drop)

| Item | Action |
|---|---|
| Last / Next times | Info line, refreshed when the menu opens |
| 💧 Remind Now | Spawns the pet immediately |
| ⏸️ Pause / ▶️ Resume | Stops/starts reminders |
| 🔇 Mute sounds | Toggles all sounds, instantly; persisted across restarts |
| 🚀 Start with Windows | Toggle autostart at login (per-user registry, no admin) |
| 🔄 Restart (reload config) | Relaunches so CONFIG edits take effect |
| ❌ Exit App | Quits cleanly |

## How it works

One Python process runs a Qt event loop and sleeps between reminders:

- **Scheduling** — the next reminder is stored as a wall-clock timestamp and
  a light heartbeat (every ≤10 s) checks whether it has passed. Sleep or
  Modern Standby cannot postpone a reminder by the nap length: an overdue
  one fires within one heartbeat of waking.
- **The pet** — each reminder creates a short-lived frameless window
  (`FramelessWindowHint | WindowStaysOnTopHint | Tool |
  WindowDoesNotAcceptFocus`, translucent background, shown without
  activation). A 50 FPS timer moves it sideways; every tick re-picks the
  monitor under the pet's center and stands it on that monitor's bottom
  work-area edge, so it steps up/down between screens of different heights.
  The work area is queried live from Win32 at every spawn, because Qt's
  cached value can go stale in a long-running process after sleep/dock
  cycles. Off-screen (or on click) the window stops its timers and
  `deleteLater()`s itself — nothing survives between reminders.
- **Shared state** — three small pieces connect everything:
  a **lock file** (single instance + PID beacon, stale-safe after crashes),
  a **status JSON** (last/next reminder, mirrored on every state change,
  read by the controller), and a **registry Run key** (autostart, written
  identically by the tray toggle and the controller).
- **Restart** — the tray's Restart item launches a new process that waits up
  to 15 s for the old one's lock, giving a gapless handover that reloads
  CONFIG.
- **The controller** — `water_pet_ctl.py` is stateless and Qt-free: it reads
  the lock/status files, verifies the PID actually belongs to this app
  before trusting or terminating it, and edits the registry directly.

## Customize

On first run the app creates **`config.json`** next to the script (or exe)
with all defaults. Edit that file, then tray → Restart (reload config).
Unknown keys are ignored; a broken file falls back to defaults. The
defaults themselves live in `DEFAULT_CONFIG` inside `water_pet.pyw`.

| Key | Default | Meaning |
|---|---|---|
| `INTERVAL_MINUTES` | `15` | Minutes between reminders. The countdown restarts after each pet despawns |
| `GIF_PATH` | `luffy_walker.gif` | Walking character (transparent animated GIF). Relative paths resolve **next to the script/exe first**, then inside the exe's bundled assets — so dropping a GIF beside the downloaded exe just works. Missing → falls back to the bundled `pirate_walker.gif`; `""` → frosted-glass text badge |
| `SCALE` | `0.6` | Multiplier on the GIF's native size |
| `SPEED_PX_PER_SEC` | `120` | Walking speed |
| `DIRECTION` | `right` | `right` = left→right, `left` = right→left. Match the side your GIF faces |
| `ALL_SCREENS` | `True` | Walk the full span of every monitor, or primary only |
| `MESSAGE` | `💧 Drink water!` | Speech-bubble text above the pet; `""` hides the bubble |
| `VOLUME` | `60` | Sound volume, 0–100. 0 mutes |
| `MUTED` | `false` | Mute all sounds. Also a tray-menu toggle |
| `SPAWN_SOUND` | `sounds/drop.wav` | WAV played when the pet appears; `""` disables |
| `CLICK_SOUND` | `sounds/splash.wav` | WAV played on click-dismiss; `""` disables |
| `SPLASH_GIF` | `splash.gif` | One-shot splash animation at the click spot; `""` disables |

### Use your own character

Point `GIF_PATH` at any **transparent animated GIF** — an anime character,
your team mascot, a pixel cat. Checklist:

1. The GIF background must be transparent (the window shows every opaque pixel).
2. Set `DIRECTION` to the side the character faces; if your GIF faces the
   wrong way, mirror it first (Pillow: `ImageOps.mirror` per frame).
3. Tune `SCALE` until it looks right on your resolution.

GIFs of copyrighted characters are **not** included in this repo — bring
your own for personal use only, and don't commit them.

### Restyle the bundled assets

All bundled art and audio is generated by code (Pillow + stdlib), so it is
copyright-clean and fully restylable:

| Generator | Output | Knobs at the top of the file |
|---|---|---|
| `generate_pet_gif.py` | `pirate_walker.gif` | palette colors, frame count, canvas size, bob/swing amplitudes, outline width |
| `generate_splash_gif.py` | `splash.gif` | droplet count/size/speed, ripple radius, gravity, frame count, duration |
| `generate_sounds.py` | `sounds/*.wav` | master volume `VOL`, durations, chirp frequency range, decay rates |

```bash
py -m pip install Pillow
py generate_pet_gif.py
py generate_splash_gif.py
py generate_sounds.py
```

Rerun a generator, then tray → Restart. For loudness, just set `VOLUME`
in config.json — no regeneration needed.

## Controller script (service-style management)

```bash
py water_pet_ctl.py status    # running? autostart? last/next reminder
py water_pet_ctl.py start
py water_pet_ctl.py stop
py water_pet_ctl.py enable    # autostart at login + start now
py water_pet_ctl.py disable   # remove autostart + stop
```

Run with no arguments for an interactive menu. Safe by design: `stop`
refuses to kill a PID that isn't a Python/WaterPet process, even if the
lock file is stale.

## Build a standalone exe

```bash
py -m pip install pyinstaller
py -m PyInstaller --onefile --windowed --name WaterPet ^
  --add-data "pirate_walker.gif;." ^
  --add-data "splash.gif;." ^
  --add-data "sounds/drop.wav;sounds" ^
  --add-data "sounds/splash.wav;sounds" ^
  water_pet.pyw
```

`dist/WaterPet.exe` (~35 MB) runs on any Windows machine with no Python.
The tray autostart toggle registers the exe itself. **Note:** a distributed
exe bundles PyQt6, which is GPLv3 — see [NOTICE](NOTICE.md).

### Automated releases (CI)

Pushing a tag like `v1.2.0` triggers the
[release workflow](.github/workflows/release.yml): it builds
`WaterPet.exe` on a Windows runner and publishes a GitHub release with the
exe attached and `RELEASE_NOTES.md` as the description.

```bash
git tag v1.2.0
git push origin main --tags
```

## Troubleshooting

- **No tray icon** — check the taskbar overflow arrow; Windows hides new
  tray icons by default.
- **Second launch** — shows an "already running" message and exits; only one
  instance ever runs. Use the tray or `water_pet_ctl.py status`.
- **Pet missed while away** — a pet that spawns while the screen is locked
  walks invisibly; reminders due during sleep fire right after wake.
- **After restart/reboot** — pause state and the running countdown are
  restored from the previous run. A reminder that came due while the app
  was off fires ~60 s after the next start (grace period, so login isn't
  greeted by an instant pet).
- **Stutter when crossing monitors with different DPI scaling** — Windows
  rescales the window at the boundary; set `ALL_SCREENS` to `False` if it
  bothers you.
- **It vanished from the tray** — if Windows ever kills the process (e.g.
  flagged unresponsive during a standby transition), just `start` again;
  the stale lock recovers automatically. Autostart covers reboots.

## Versioning

See [CHANGELOG.md](CHANGELOG.md) for history and
[RELEASE_NOTES.md](RELEASE_NOTES.md) for the current release.

## License & copyright

- Project code and all bundled generated assets: **MIT** — see [LICENSE](LICENSE).
- Dependency licensing (PyQt6/GPLv3) and third-party content policy:
  see [NOTICE](NOTICE.md).
