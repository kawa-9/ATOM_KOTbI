# FoodPhoto / FruitCamera

Комплект проекта: Android-приложение, сервер для аккаунтов и истории распознаваний, помощник Qwen через Ollama, а также настольный FruitCamera для Windows.

## FruitHackathon для Windows

[![Скачать FruitHackathon.exe для Windows x64](desktop/FruitHackathon/assets/download-windows.svg)](https://github.com/kawa-9/ATOM_KOTbI/releases/download/fruit-hackathon-windows-v2/FruitHackathon.exe)

Версия для хакатона содержит автоматическое распознавание четырёх видов фруктов, SQLite-историю, экспорт CSV/JSON и питомцев.

- [Установка и карта проекта](desktop/FruitHackathon/README.md)
- [Соответствие условиям хакатона](desktop/FruitHackathon/docs/HACKATHON.md)
- [Метрики и результаты экспериментов](desktop/FruitHackathon/reports/HACKATHON_METRICS.md)
- [Снимок исходников и весов, ZIP](https://github.com/kawa-9/ATOM_KOTbI/archive/8893d4f8f733bc56fa7be855e309c69a889b1124.zip)

## Содержимое

- `android/FoodPhoto/` — исходный Android-проект на Kotlin и Jetpack Compose.
- [FoodPhoto 0.8](android/releases/FoodPhoto-0.8.apk) — APK с питомцами и распознаванием фруктов. [Архив сборок](android/releases/).
- `server/` — FastAPI, вход по логину и паролю, Qwen-чат и API распознавания овощей/фруктов.
- `desktop/FruitHackathon/models/` — веса модели распознавания FruitHackathon. `server/ca.pem` — сертификат, которому доверяет Android-клиент.
- `desktop/FruitCamera/` — исходники настольной камеры, подключение аккаунта и сценарии обучения/оценки моделей.

## Android

Откройте `android/FoodPhoto` в Android Studio. Используйте JDK 17 или 21, Android SDK 35 и Gradle 8.11.1. Собранный APK находится в `android/releases`.

В версии 0.8 сохранены дневник, профиль, помощник и питомцы. Кнопка «Определить продукт» отправляет фото на Mac по HTTPS и получает результат модели FruitHackathon. Детектор распознаёт яблоки, бананы, груши и апельсины. [Инструкция для Android](android/FoodPhoto/README.md).

## Сервер на Mac

1. Установите Python 3.12. Ollama нужна для текстового помощника.
2. В терминале из папки `server` создайте окружение: `python3 -m venv .venv`, затем `source .venv/bin/activate` и `pip install -r requirements.txt`.
3. Соберите веса для распознавания: `python ../desktop/FruitHackathon/prepare_weights.py`. Для помощника загрузите Qwen: `ollama pull qwen2.5:3b`.
4. Включите Ollama и запустите API: `uvicorn main:app --host 127.0.0.1 --port 8787`. Откройте `http://127.0.0.1:8787/docs`.

Для Wi-Fi сервер работает на `192.168.31.121:8788` с TLS. Android APK доверяет сертификату `server/ca.pem`, а адрес сервера и доверенный сертификат зашиты в `Wifi.kt`. Закрытые файлы TLS (`.key`) в репозиторий не добавлены. На этом Mac сохраните имеющиеся ключи в `server/.tls/` и запускайте `./WiFi.command`; если адрес или сертификат будут заменены, обновите `Wifi.kt` и пересоберите APK. Не отправляйте приватные ключи в GitHub.

Сервер создаёт локальную `accounts.sqlite3` при первом использовании. Пароли хранятся как PBKDF2-хеши. При распознавании Android отправляет фото на Mac только по запросу. Записи Android-дневника хранятся на телефоне. Модель Qwen скачивается Ollama отдельно; её веса в Git не включены.

## FruitCamera для Windows

Установите Python 3.12 x64. В PowerShell или CMD откройте `desktop/FruitCamera` и выполните `py -3.12 -m pip install -r requirements.txt`, затем `py -3.12 app.py`. Весовые файлы детектора расположены рядом с `app.py`. Обучающие и оценочные скрипты находятся в `training-source/`; для подготовки данных следуйте её README.

## Секреты и локальные данные

В Git намеренно не входят базы аккаунтов, пользовательские фото, токены, пароли и приватные TLS-ключи. Файл `server/ca.pem` содержит только открытый сертификат и нужен Android для проверки сервера.
