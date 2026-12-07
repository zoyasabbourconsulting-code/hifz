#!/usr/bin/env bash
# ماك / لينكس
cd "$(dirname "$0")"
python3 -m pip install -U --user yt-dlp >/dev/null 2>&1 || true
( sleep 1.5; (xdg-open http://127.0.0.1:8765 || open http://127.0.0.1:8765) >/dev/null 2>&1 ) &
python3 server.py "$@"
