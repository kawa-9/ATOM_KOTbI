Распознавание фруктов для Windows x64

1. Распакуйте весь ZIP в одну папку.
2. Запустите start.cmd внутри папки FruitCamera.
3. Нажмите «Включить камеру». Для проверки фотографии используйте «Открыть фото» и выберите JPEG или PNG.

Приложение распознаёт яблоки, бананы, груши и апельсины. Модели и Python входят в архив. Кадры обрабатываются на ПК. Первая загрузка модели может занять несколько секунд.

Если Windows сообщает об отсутствующей DLL MSVCP140 или VCRUNTIME140, установите официальный Microsoft Visual C++ Redistributable x64 и снова запустите приложение.
https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist/

Исходный код приложения находится в папке FruitCamera, скрипты обучения и описание источников — в папке training-source. Лицензия Python находится в runtime/LICENSE.txt, уведомления библиотек — в runtime/Lib/site-packages в папках *.dist-info.
