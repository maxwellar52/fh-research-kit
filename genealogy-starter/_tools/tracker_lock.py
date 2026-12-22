"""tracker_lock.py — make the scripts that change _AAResearch_Tracker.xlsx take turns.

Each of them (tracker.py, upload_status.py, replace_pid.py, organize_folders.py) reads the whole
tracker, changes it and saves it back. When two Claude sessions run at once, two of these can
overlap, and the second save would wipe out the first one's change. So each one holds this lock
from reading the tracker until it has saved it:

    from tracker_lock import tracker_lock
    with tracker_lock(tracker_path):
        wb = openpyxl.load_workbook(tracker_path)
        ...
        save_safely(wb, tracker_path)

The lock is a small hidden file, ".lock_<tracker file name>", beside the tracker. It is made in one
step that only one script can win (it works on the Mac, on Windows and on the USB drive). The others
wait, checking every quarter of a second, for up to 10 minutes. A lock left behind by a script that
crashed is cleared: at once when that script was on this computer and has stopped (Mac/Linux), or
once the lock is 10 minutes old. Reading the tracker without changing it needs no lock.
"""
import contextlib
import os
import random
import socket
import sys
import time
from pathlib import Path

WAIT = 600     # seconds to wait for another script before giving up
STALE = 600    # a lock older than this was left by a script that crashed


def lock_path(tracker):
    tracker = Path(tracker)
    return tracker.with_name(".lock_" + tracker.name)


def _left_behind(lock):
    """True if the lock was left by a script that is no longer running."""
    try:
        age = time.time() - lock.stat().st_mtime
        text = lock.read_text(encoding="utf-8", errors="replace").split()
    except OSError:
        return False                        # gone already, or being written: try again
    if age > STALE:
        return True
    if os.name == "posix" and len(text) >= 2 and text[0] == socket.gethostname() and age > 2:
        try:
            os.kill(int(text[1]), 0)        # signal 0 only checks that the process exists
        except ProcessLookupError:
            return True
        except (ValueError, PermissionError, OSError):
            pass
    return False


@contextlib.contextmanager
def tracker_lock(tracker, wait=WAIT):
    lock = lock_path(tracker)
    me = f"{socket.gethostname()} {os.getpid()} {time.time():.3f} {random.random():.6f}"
    start, told = time.time(), False
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except (FileExistsError, PermissionError):   # Windows says PermissionError while a lock is being removed
            if _left_behind(lock):
                with contextlib.suppress(OSError):
                    lock.unlink()
                continue
            if time.time() - start > wait:
                raise SystemExit(f"Stopped: another script has been changing the tracker for over "
                                 f"{wait // 60} minutes. If none is running, delete {lock} and try again.")
            if not told:
                print("Waiting for another script to finish saving the tracker…", file=sys.stderr)
                told = True
            time.sleep(0.2 + random.random() * 0.1)
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(me)
        break
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            if lock.read_text(encoding="utf-8") == me:   # never remove another script's lock
                lock.unlink()
