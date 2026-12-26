#!/usr/bin/env bash
# Runs the API and the web app side by side. If either one stops, the container stops and the host restarts it.
set -e
trap 'kill $(jobs -p) 2>/dev/null' TERM INT
export JWT_SECRET="${JWT_SECRET:-$(python -c 'import secrets; print(secrets.token_hex(32))')}"
# Next.js is the only client of this port and passes on the visitor's address, which rate limits need.
uvicorn app.main:app --host 127.0.0.1 --port 8000 --proxy-headers &
# A small free server needs a while to start the API. Opening the site earlier would show pages without a working demo.
until (echo > /dev/tcp/127.0.0.1/8000) 2>/dev/null; do
  kill -0 $! 2>/dev/null || exit 1
  sleep 0.5
done
node /app/web/server.js &
wait -n
exit 1
