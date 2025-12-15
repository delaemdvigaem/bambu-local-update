# 🖨️ Bambu Lab Firmware Updater

Кросс-платформенная CLI-утилита для обновления прошивки 3D-принтеров Bambu Lab через MQTT.

**Работает на:** Windows, Linux, macOS (Intel и Apple Silicon)

## 📥 Скачивание

### Готовые файлы (для обычных пользователей)

Скачайте готовый файл для вашей системы из [Releases](../../releases):

| Система | Файл |
|---------|------|
| 🪟 Windows | `bambu-updater-windows-x64.exe` |
| 🐧 Linux | `bambu-updater-linux-x64` |
| 🍎 macOS (Intel) | `bambu-updater-macos-x64` |
| 🍎 macOS (M1/M2/M3) | `bambu-updater-macos-arm64` |

### Запуск

**Windows:**
```
bambu-updater-windows-x64.exe
```

**Linux/macOS:**
```bash
chmod +x bambu-updater-linux-x64
./bambu-updater-linux-x64
```

## 🚀 Возможности

- 🔍 **Автоматическое сканирование сети** — находит принтеры через mDNS или сканирование портов
- 📥 **Получение последних прошивок** — автоматически скачивает информацию с сайта Bambu Lab
- 🔄 **Обновление через MQTT** — безопасное обновление в режиме LAN Only
- 🖥️ **Работает везде** — Windows, Linux, macOS

## 📋 Поддерживаемые принтеры

- Bambu Lab X1 / X1 Carbon
- Bambu Lab X1E
- Bambu Lab P1P / P1S
- Bambu Lab A1
- Bambu Lab A1 Mini

## 🔧 Что понадобится

Перед обновлением подготовьте:

1. **IP-адрес принтера** — найдите в настройках сети на экране принтера
2. **Serial Number** — Настройки → Устройство → Serial Number
3. **Access Code** — Настройки → Сеть → LAN Only Mode → Access Code (8 цифр)

## 📖 Как использовать

1. Запустите программу
2. Выберите метод сканирования (mDNS / сканирование портов / ручной ввод IP)
3. Выберите найденный принтер или введите IP вручную
4. Введите Serial Number принтера
5. Выберите модель принтера
6. Введите Access Code
7. Подтвердите обновление

Программа автоматически:
- Найдёт последнюю версию прошивки
- Подключится к принтеру
- Отправит команду обновления

## 🛠️ Сборка из исходников (для разработчиков)

### Требования
- Python 3.9+
- pip

### Установка зависимостей
```bash
pip install -r requirements.txt
```

### Запуск
```bash
python bambu_updater.py
```

### Сборка исполняемого файла
```bash
pip install pyinstaller
python build.py
```

Готовый файл будет в папке `releases/`

## ⚠️ Важно

- Не выключайте принтер во время обновления
- Обновление занимает 10-30 минут
- Принтер должен быть подключён к той же сети

## 📄 Лицензия

MIT License

## 🙏 Благодарности

- Сообщество Bambu Lab за документацию протокола
- [lunDreame](https://github.com/lunDreame) за информацию о прошивках

