"""
water_pet_ctl.py — controller for the Water Pet reminder
=========================================================
Manage the water_pet background app without touching the script itself.

Usage:
    py water_pet_ctl.py              interactive menu
    py water_pet_ctl.py status       show running / autostart state
    py water_pet_ctl.py start        launch the app in the background
    py water_pet_ctl.py stop         stop the running app
    py water_pet_ctl.py enable       autostart at login  (+ starts it now)
    py water_pet_ctl.py disable      remove autostart    (+ stops it now)

No admin rights needed. Autostart uses the per-user registry Run key;
"running" state is read from the app's single-instance lock file.
"""

import ctypes
import json
import os
import subprocess
import sys
import tempfile
import winreg
from datetime import datetime

APP_DIR = os.path.dirname(os.path.abspath(__file__))
APP_SCRIPT = os.path.join(APP_DIR, "water_pet.pyw")
LOCK_FILE = os.path.join(tempfile.gettempdir(), "water_pet_reminder.lock")
STATUS_FILE = os.path.join(tempfile.gettempdir(), "water_pet_status.json")

STARTUP_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_VALUE_NAME = "WaterPetReminder"


# ── helpers ──────────────────────────────────────────────────────────
def pythonw() -> str:
    """Silent interpreter (no console window)."""
    cand = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return cand if os.path.exists(cand) else sys.executable


def running_pid() -> int | None:
    """PID of the running app, read from its lock file (format: pid\\napp\\nhost).
    Returns None if not running or the lock is stale."""
    try:
        with open(LOCK_FILE, encoding="utf-8") as f:
            pid = int(f.readline().strip())
    except (OSError, ValueError):
        return None
    # Is that PID alive, and does it belong to a Python interpreter?
    # (The lock file itself was written by our app with this PID, so a live
    #  python/pythonw process with the same PID is our app; anything else
    #  means the PID was reused after a crash -> treat as not running.)
    PROCESS_QUERY = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION
    h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY, False, pid)
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(4096)
        size = ctypes.c_ulong(len(buf))
        ok = ctypes.windll.kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        name = os.path.basename(buf.value).lower() if ok else ""
    finally:
        ctypes.windll.kernel32.CloseHandle(h)
    return pid if name in ("python.exe", "pythonw.exe", "waterpet.exe") else None


def autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY) as key:
            value, _ = winreg.QueryValueEx(key, STARTUP_VALUE_NAME)
            return APP_SCRIPT.lower() in value.lower()
    except OSError:
        return False


# ── commands ─────────────────────────────────────────────────────────
def _fmt_time(iso: str | None) -> str:
    if not iso:
        return "—"
    dt = datetime.fromisoformat(iso)
    day = "" if dt.date() == datetime.now().date() else dt.strftime("%d %b ")
    return day + dt.strftime("%H:%M")


def cmd_status():
    pid = running_pid()
    print(f"  App       : {'RUNNING (pid ' + str(pid) + ')' if pid else 'stopped'}")
    print(f"  Autostart : {'ENABLED (starts at login)' if autostart_enabled() else 'disabled'}")
    if pid:
        # Reminder times, published by the running app.
        try:
            with open(STATUS_FILE, encoding="utf-8") as f:
                st = json.load(f)
            print(f"  Last pet  : {_fmt_time(st.get('last_reminder'))}")
            if st.get("paused"):
                print("  Next pet  : paused")
            else:
                print(f"  Next pet  : {_fmt_time(st.get('next_reminder'))}")
        except (OSError, ValueError):
            pass


def cmd_start():
    if running_pid():
        print("Already running.")
        return
    subprocess.Popen(
        [pythonw(), APP_SCRIPT],
        cwd=APP_DIR,
        creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
        close_fds=True,
    )
    print("Started. Look for the blue drop in the system tray.")


def cmd_stop():
    pid = running_pid()
    if not pid:
        print("Not running.")
        return
    # Terminate via Win32 API directly (no child processes, no console).
    PROCESS_TERMINATE = 0x0001
    h = ctypes.windll.kernel32.OpenProcess(PROCESS_TERMINATE, False, pid)
    if not h:
        print(f"Could not open pid {pid} (already gone?).")
        return
    try:
        ok = ctypes.windll.kernel32.TerminateProcess(h, 0)
    finally:
        ctypes.windll.kernel32.CloseHandle(h)
    # The killed process can't clean its lock file; remove it so the next
    # start isn't delayed by stale-lock detection.
    try:
        os.remove(LOCK_FILE)
    except OSError:
        pass
    print(f"Stopped (pid {pid})." if ok else f"Failed to stop pid {pid}.")


def cmd_enable():
    cmd = f'"{pythonw()}" "{APP_SCRIPT}"'
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0,
                        winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, STARTUP_VALUE_NAME, 0, winreg.REG_SZ, cmd)
    print("Autostart ENABLED — the app will launch at every login.")
    cmd_start()


def cmd_disable():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0,
                        winreg.KEY_SET_VALUE) as key:
        try:
            winreg.DeleteValue(key, STARTUP_VALUE_NAME)
        except FileNotFoundError:
            pass
    print("Autostart DISABLED.")
    cmd_stop()


COMMANDS = {
    "status": cmd_status,
    "start": cmd_start,
    "stop": cmd_stop,
    "enable": cmd_enable,
    "disable": cmd_disable,
}


def interactive():
    print("💧 Water Pet controller")
    print("─" * 40)
    cmd_status()
    print("─" * 40)
    print("  1) start      2) stop")
    print("  3) enable autostart   4) disable autostart")
    print("  5) quit")
    choice = input("Choose: ").strip()
    action = {"1": cmd_start, "2": cmd_stop,
              "3": cmd_enable, "4": cmd_disable}.get(choice)
    if action:
        action()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        fn = COMMANDS.get(sys.argv[1].lower())
        if fn is None:
            print(__doc__)
            sys.exit(2)
        fn()
    else:
        interactive()
