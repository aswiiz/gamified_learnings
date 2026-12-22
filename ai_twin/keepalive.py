import os
import threading
import time
import urllib.request

INTERVAL_SECONDS = 600  # ping every 10 minutes (Render sleeps after 15)


def _loop(url):
    time.sleep(60)  # let the server finish starting
    while True:
        try:
            urllib.request.urlopen(url, timeout=30).read(1)
        except Exception:
            pass  # ignore errors, try again next round
        time.sleep(INTERVAL_SECONDS)


def start():
    url = os.environ.get('RENDER_EXTERNAL_URL')
    if not url or os.environ.get('KEEP_ALIVE', '1') == '0':
        return
    threading.Thread(target=_loop, args=(url,), daemon=True).start()
