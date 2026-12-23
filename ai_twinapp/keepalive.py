"""Keep-alive background loop and health endpoint for Render free-tier hosting."""

import logging
import os
import threading
import urllib.error
import urllib.request
from django.http import JsonResponse

logger = logging.getLogger(__name__)

DEFAULT_INTERVAL_SECONDS = 600  # 10 minutes (Render sleeps after 15 minutes of inactivity)
MIN_INTERVAL_SECONDS = 30
REQUEST_TIMEOUT_SECONDS = 10

_start_lock = threading.Lock()
_stop_event = threading.Event()
_started = False


def health_check(request):
    """Lightweight endpoint used by Render health checks and the keep-alive loop."""
    return JsonResponse({"status": "ok"})


def is_keepalive_enabled():
    """Return True when the keep-alive loop should run in this process."""
    explicit = os.environ.get("KEEPALIVE_ENABLED", "").strip().lower()
    if explicit in {"1", "true", "yes", "on"}:
        return True
    if explicit in {"0", "false", "no", "off"}:
        return False
    return "RENDER" in os.environ


def get_keepalive_url():
    """Resolve the public URL to ping, or None if no target URL is configured."""
    explicit_url = os.environ.get("KEEPALIVE_URL", "").strip()
    if explicit_url:
        return explicit_url

    external_url = os.environ.get("RENDER_EXTERNAL_URL", "").strip()
    if external_url:
        return f"{external_url.rstrip('/')}/health/"

    hostname = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
    if hostname:
        return f"https://{hostname}/health/"

    return None


def get_keepalive_interval():
    """Return the ping interval in seconds, clamped to a safe minimum."""
    raw = os.environ.get("KEEPALIVE_INTERVAL_SECONDS", "").strip()
    if not raw:
        return DEFAULT_INTERVAL_SECONDS
    try:
        seconds = int(raw)
    except ValueError:
        logger.warning("Invalid KEEPALIVE_INTERVAL_SECONDS=%r; using %ss", raw, DEFAULT_INTERVAL_SECONDS)
        return DEFAULT_INTERVAL_SECONDS
    return max(MIN_INTERVAL_SECONDS, seconds)


def ping_once(url, timeout=REQUEST_TIMEOUT_SECONDS, opener=urllib.request.urlopen):
    """Send a single GET request to the keep-alive URL; return True on 2xx/3xx."""
    req = urllib.request.Request(
        url,
        method="GET",
        headers={"User-Agent": "ai-twin-keepalive/1.0"},
    )
    try:
        with opener(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            logger.debug("Keep-alive ping to %s returned %s", url, status)
            return 200 <= status < 400
    except (urllib.error.URLError, OSError, ValueError) as exc:
        logger.warning("Keep-alive ping to %s failed: %s", url, exc)
        return False


def keepalive_loop(url, interval, stop_event=None, ping_fn=ping_once):
    """Periodically ping the keep-alive URL until stop_event is set."""
    event = stop_event or _stop_event
    while not event.wait(interval):
        ping_fn(url)


def start_keepalive():
    """Start the daemon keep-alive thread once per process if enabled and configured."""
    global _started

    if not is_keepalive_enabled():
        return False

    url = get_keepalive_url()
    if not url:
        logger.info("Keep-alive enabled, but no KEEPALIVE_URL or RENDER_EXTERNAL_* is set.")
        return False

    interval = get_keepalive_interval()

    with _start_lock:
        if _started:
            return False
        _stop_event.clear()
        thread = threading.Thread(
            target=keepalive_loop,
            args=(url, interval, _stop_event),
            name="render-keepalive",
            daemon=True,
        )
        thread.start()
        _started = True
        logger.info("Started keep-alive loop for %s every %ss", url, interval)
        return True
