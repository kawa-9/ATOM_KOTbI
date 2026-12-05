# FoodPhoto / FruitCamera

Комплект проекта: Android-приложение, сервер для аккаунтов и истории распознаваний, помощник Qwen через Ollama, а также настольный FruitCamera для Windows.

## FruitHackathon для Windows

Версия для хакатона содержит автоматическое распознавание четырёх видов фруктов, SQLite-историю, экспорт CSV/JSON и питомцев.

- [Установка и карта проекта](desktop/FruitHackathon/README.md)
- [Соответствие условиям хакатона](desktop/FruitHackathon/docs/HACKATHON.md)
- [Метрики и результаты экспериментов](desktop/FruitHackathon/reports/HACKATHON_METRICS.md)
- [Слайды для защиты, HTML](desktop/FruitHackathon/docs/FruitHackathon-presentation.html)
- [Снимок исходников и весов, ZIP](https://github.com/kawa-9/ATOM_KOTbI/archive/8893d4f8f733bc56fa7be855e309c69a889b1124.zip)

## Содержимое

- `android/FoodPhoto/` — исходный Android-проект на Kotlin и Jetpack Compose.
- `android/releases/FoodPhoto-0.6.apk` — собранный APK для установки на Android.
- `server/` — FastAPI, вход по логину и паролю, Qwen-чат и API распознавания овощей/фруктов.
- `server/models/` — веса детектора; `server/ca.pem` — публичный сертификат центра, которому доверяет Android-клиент.
- `desktop/FruitCamera/` — исходники настольной камеры, подключение аккаунта и сценарии обучения/оценки моделей.

## Android

Откройте `android/FoodPhoto` в Android Studio. Используйте JDK 17 или 21, Android SDK 35 и Gradle 8.11.1. APK 0.6 уже собран; установочный файл находится в `android/releases`.

В текущем APK доступны дневник, локальные данные профиля, экран помощника и экран входа. Модель распознавания в Android-клиент ещё не подключена: интерфейс `FoodRecognizer` пока возвращает заглушку. Серверный API распознавания подготовлен отдельно и сохраняет подтверждённые результаты в историю аккаунта.

## Сервер на Mac

1. Установите Python 3 и Ollama.
2. В терминале из папки `server` создайте окружение: `python3 -m venv .venv`, затем `source .venv/bin/activate` и `pip install -r requirements.txt`.
3. Загрузите модель помощника: `ollama pull qwen2.5:3b`.
4. Включите Ollama и запустите API: `uvicorn main:app --host 127.0.0.1 --port 8787`. Откройте `http://127.0.0.1:8787/docs`.

Для Wi-Fi сервер работает на `192.168.31.121:8788` с TLS. Android APK доверяет сертификату `server/ca.pem`, а адрес сервера и доверенный сертификат зашиты в `Wifi.kt`. Закрытые файлы TLS (`.key`) в репозиторий не добавлены. На этом Mac сохраните имеющиеся ключи в `server/.tls/` и запускайте `./WiFi.command`; если адрес или сертификат будут заменены, обновите `Wifi.kt` и пересоберите APK. Не отправляйте приватные ключи в GitHub.

Сервер создаёт локальную `accounts.sqlite3` при первом использовании. Пароли хранятся как PBKDF2-хеши. Фотографии и история распознавания сохраняются на сервере после подтверждения пользователем. Модель Qwen скачивается Ollama отдельно; её веса в Git не включены.

## FruitCamera для Windows

Установите Python 3.12 x64. В PowerShell или CMD откройте `desktop/FruitCamera` и выполните `py -3.12 -m pip install -r requirements.txt`, затем `py -3.12 app.py`. Весовые файлы детектора расположены рядом с `app.py`. Обучающие и оценочные скрипты находятся в `training-source/`; для подготовки данных следуйте её README.

## Секреты и локальные данные

В Git намеренно не входят базы аккаунтов, пользовательские фото, токены, пароли и приватные TLS-ключи. Файл `server/ca.pem` содержит только открытый сертификат и нужен Android для проверки сервера.
