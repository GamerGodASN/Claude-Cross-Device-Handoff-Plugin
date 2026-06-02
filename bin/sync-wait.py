#!/usr/bin/env python3
"""Poll the local Syncthing daemon until a folder has settled.

Usage:
  sync-wait.py wait-peer  <folder-id> [timeout] [poll]
      Wait until EVERY other device sharing the folder has fully received it
      (i.e. has pulled the transcript you just wrote). Use before handing off.

  sync-wait.py wait-local <folder-id> [timeout] [poll]
      Wait until THIS device has fully received the folder (state idle, nothing
      pending). Use on the receiving machine before resuming.

Connection details and the API key are read from Syncthing's config.xml.
Exit codes: 0 = settled, 2 = timed out, 1 = error.
"""
import json
import os
import ssl
import sys
import time
import urllib.request

# Prefer defusedxml (hardened against XXE / billion-laughs). The file we parse is
# Syncthing's own config.xml, written by the local daemon and owned by the user, so
# it is trusted input; the fallback to stdlib is safe but defusedxml is used when present.
try:
    import defusedxml.ElementTree as ET
except ImportError:
    import xml.etree.ElementTree as ET


def find_config():
    for p in (
        os.path.expanduser("~/.local/state/syncthing/config.xml"),
        os.path.expanduser("~/.config/syncthing/config.xml"),
        os.path.expanduser("~/Library/Application Support/Syncthing/config.xml"),
    ):
        if os.path.isfile(p):
            return p
    sys.exit("error: could not locate Syncthing config.xml")


def connection():
    root = ET.parse(find_config()).getroot()
    gui = root.find("gui")
    if gui is None:
        sys.exit("error: no <gui> block in Syncthing config.xml")
    addr = (gui.findtext("address") or "127.0.0.1:8384").strip()
    tls = (gui.get("tls", "false").lower() == "true")
    api = (gui.findtext("apikey") or "").strip()
    if not api:
        sys.exit("error: no API key found in Syncthing config.xml")
    return ("https" if tls else "http") + "://" + addr, api


BASE, API = connection()

# Syncthing's REST/GUI endpoint is loopback-only (127.0.0.1) and presented with a
# self-signed certificate that rotates with the install. There is no meaningful MITM
# surface on loopback, and pinning the rotating self-signed cert adds fragility for no
# real gain, so certificate verification is disabled for this local-only client.
# If you expose the Syncthing GUI off-localhost, do NOT reuse this client as-is.
_CTX = ssl.create_default_context()
if BASE.startswith("https://127.0.0.1") or BASE.startswith("https://localhost"):
    _CTX.check_hostname = False
    _CTX.verify_mode = ssl.CERT_NONE


def get(path):
    req = urllib.request.Request(BASE + path, headers={"X-API-Key": API})
    with urllib.request.urlopen(req, timeout=15, context=_CTX) as resp:
        return json.load(resp)


def my_id():
    return get("/rest/system/status")["myID"]


def folder_devices(fid):
    folder = get("/rest/config/folders/" + fid)
    return [d["deviceID"] for d in folder.get("devices", [])]


def safe(fn, *args):
    try:
        return fn(*args)
    except Exception:
        return False


def peer_settled(fid, dev):
    c = get("/rest/db/completion?folder=%s&device=%s" % (fid, dev))
    return (c.get("needBytes", 0) == 0
            and c.get("needItems", 0) == 0
            and c.get("needDeletes", 0) == 0)


def local_settled(fid):
    s = get("/rest/db/status?folder=" + fid)
    return (s.get("state") == "idle"
            and s.get("needBytes", 0) == 0
            and s.get("needItems", 0) == 0)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    mode, fid = sys.argv[1], sys.argv[2]
    timeout = float(sys.argv[3]) if len(sys.argv) > 3 else 180.0
    poll = float(sys.argv[4]) if len(sys.argv) > 4 else 3.0

    try:
        devices = folder_devices(fid)
    except Exception as e:
        sys.exit("error: Syncthing folder '%s' not found (%s).\n"
                 "Create it first (see the plugin README)." % (fid, e))

    deadline = time.monotonic() + timeout

    if mode == "wait-peer":
        me = my_id()
        peers = [d for d in devices if d != me]
        if not peers:
            sys.exit("error: folder '%s' is not shared with another device yet." % fid)
        while True:
            pending = [d for d in peers if not safe(peer_settled, fid, d)]
            if not pending:
                print("ok: all peer devices are up to date")
                return 0
            if time.monotonic() > deadline:
                print("timeout: peer(s) not caught up: "
                      + ", ".join(d[:7] for d in pending), file=sys.stderr)
                return 2
            time.sleep(poll)

    elif mode == "wait-local":
        while True:
            if safe(local_settled, fid):
                print("ok: local copy is up to date")
                return 0
            if time.monotonic() > deadline:
                print("timeout: local folder is still syncing", file=sys.stderr)
                return 2
            time.sleep(poll)

    sys.exit("error: unknown mode '%s' (use wait-peer or wait-local)" % mode)


if __name__ == "__main__":
    sys.exit(main() or 0)
