"""Plasă de siguranță: dacă botul se blochează sau consumă prea multă memorie, se oprește singur, iar workflow-ul îl repornește."""
import faulthandler
import os
import shutil
import threading
import time

_BEAT = {"t": time.time()}


def beat():
    _BEAT["t"] = time.time()


def stuck(limit_s, now=None):
    return (now or time.time()) - _BEAT["t"] > limit_s


def usage():
    """(memorie folosită MB, spațiu liber pe disc GB)."""
    try:
        with open("/proc/self/statm") as f:
            mb = int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") // 2**20
    except (OSError, ValueError, IndexError):
        mb = 0
    return mb, round(shutil.disk_usage(".").free / 2**30, 1)


def start(limit_s=40 * 60, max_mb=6000, every=30, kill=os._exit):
    beat()

    def watch():
        while True:
            time.sleep(every)
            mb = usage()[0]
            if stuck(limit_s) or mb > max_mb:
                print(f"Paznic: oprire (memorie {mb} MB, fără progres de {int(time.time() - _BEAT['t'])} s)", flush=True)
                faulthandler.dump_traceback()
                return kill(1)
    threading.Thread(target=watch, daemon=True).start()
