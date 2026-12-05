#!/bin/zsh
set -e
cd "$(dirname "$0")"
if ! /sbin/ifconfig en0 | grep -q 'inet 192.168.31.121 '; then
    echo "Адрес Wi-Fi изменился. Закрепите 192.168.31.121 за Mac на роутере."
    exit 1
fi
if ! curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
    open -a Ollama || true
fi
.venv/bin/python ../desktop/FruitHackathon/prepare_weights.py
echo 'FoodPhoto Wi-Fi · 192.168.31.121:8788 · Ctrl+C для остановки'
exec .venv/bin/python -m uvicorn main:app --host 192.168.31.121 --port 8788 --ssl-keyfile .tls/mac.key --ssl-certfile .tls/server.pem --no-access-log --no-proxy-headers
