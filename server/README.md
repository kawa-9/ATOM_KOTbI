# FoodPhoto API

FastAPI обслуживает аккаунты, текстовый помощник Qwen и результаты распознавания.

## Запуск только на Mac

Из каталога `server` выполните:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python ../desktop/FruitHackathon/prepare_weights.py
```

Для Android запустите `./WiFi.command`. Для локальной проверки API запустите `python -m uvicorn main:app --host 127.0.0.1 --port 8787` и откройте `/docs`. Ollama и модель `qwen2.5:3b` нужны для текстового помощника.

Для доступа Android по Wi-Fi нужен порт 8788, адрес `192.168.31.121` и локальные TLS-ключи в `.tls/`. Они намеренно исключены из Git. Используйте `WiFi.command` после помещения приватных ключей на свой Mac. Публичный `ca.pem` Android-клиенту нужен для проверки сертификата. Серверный адрес и CA также должны совпадать с настройками в Android-приложении.

## Основные API

- `/auth/register`, `/auth/login` — регистрация/вход по логину и паролю.
- `/chat` — помощник с ограничением тематики, модель `qwen2.5:3b` должна быть доступна через Ollama.
- `/scans/preview` — временное распознавание фото, авторизация Bearer-токеном.
- `/scans/{id}/save` — сохранить подтверждённое распознавание в историю.
- `/scans` и `/scans/{id}/photo` — история и изображение пользователя.

Распознавание выполняет тот же адаптер `fruit-yolo-clip-v2`, что и настольное приложение. Он работает на CPU с порогом 0,25. Команда `prepare_weights.py` собирает веса из частей и проверяет SHA-256. В `/scans/preview` передайте тело JPEG или PNG до 12 МБ и 32 Мп и заголовок `Authorization: Bearer <токен>`.
