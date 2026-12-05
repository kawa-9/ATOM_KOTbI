#!/bin/zsh
set -e
cd "$(dirname "$0")"
export PATH="/usr/local/bin:/opt/homebrew/bin:/Applications/Ollama.app/Contents/Resources:$PATH"
if ! command -v ollama >/dev/null; then
    echo "Установите и запустите Ollama из https://ollama.com/download/mac"
    exit 1
fi
if ! ollama list >/dev/null 2>&1; then
    open -a Ollama
    for n in {1..30}; do
        if ollama list >/dev/null 2>&1; then break; fi
        sleep 1
    done
fi
if ! ollama show qwen2.5:3b >/dev/null 2>&1; then
    echo "Первая загрузка модели Qwen 2.5 3B"
    ollama pull qwen2.5:3b
fi
ADB="$HOME/Library/Android/sdk/platform-tools/adb"
"$ADB" reverse tcp:8787 tcp:8787 || { echo "Подключите один POCO с отладкой по USB. Закройте эмулятор."; exit 1; }
echo "Откройте Помощник на телефоне. Для остановки нажмите Ctrl+C."
exec .venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8787 --no-access-log
