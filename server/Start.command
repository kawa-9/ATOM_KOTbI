#!/bin/zsh
cd "$(dirname "$0")"
set -e
ADB="$HOME/Library/Android/sdk/platform-tools/adb"
if [[ -x "$ADB" ]]; then
    "$ADB" reverse tcp:8787 tcp:8787 || echo "Подключите одно устройство с отладкой по USB и повторите запуск."
fi
python3 -m uvicorn main:app --host 127.0.0.1 --port 8787 --no-access-log
