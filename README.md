# 🖨️ Bambu Lab Firmware Updater

**[🇷🇺 Русский](#ru) | [🇬🇧 English](#en)**

---

<a name="ru"></a>
## 🇷🇺 Русский

### Описание

CLI-утилита для обновления **китайских (region-locked)** 3D-принтеров Bambu Lab до последней версии прошивки, которая ещё поддерживает MQTT-обновления.

> ⚠️ **Важно:** После обновления до этих версий, дальнейшие обновления через MQTT будут заблокированы. Последующие обновления только через SD-карту или официальное приложение.

### Поддерживаемые принтеры и версии

| Модель | Целевая версия |
|--------|----------------|
| A1 | 01.04.00.00 |
| A1 Mini | 01.04.00.00 |
| P1P / P1S | 01.07.00.00 |
| X1 / X1 Carbon | 01.08.05.00 |
| X1E | 01.01.02.00 |

### ❌ Не поддерживается

- **Глобальные принтеры (Европа, США)** — заблокированы с января 2025, ошибка 302/305
- Обновление до версий новее указанных выше

### Скачивание

Скачайте готовый файл для вашей системы из [Releases](../../releases):

| Система | Файл |
|---------|------|
| 🪟 Windows | `bambu-updater-windows-x64.exe` |
| 🐧 Linux | `bambu-updater-linux-x64` |
| 🍎 macOS Intel | `bambu-updater-macos-x64` |
| 🍎 macOS M1/M2/M3 | `bambu-updater-macos-arm64` |

### Запуск

**Windows:** Дважды кликните на `.exe` файл

**Linux/macOS:**
```bash
chmod +x bambu-updater-linux-x64
./bambu-updater-linux-x64
```

### Перед запуском

Вам понадобятся данные с принтера:

| Параметр | Где найти |
|----------|-----------|
| **IP-адрес** | Settings → Network → LAN Only Mode |
| **Access Code** | Settings → Network → LAN Only Mode |
| **Serial Number** | Settings → Device |

> 💡 Включите **LAN Only Mode** если он выключен

### Что дальше?

После обновления через эту утилиту, для дальнейших обновлений используйте:
- **SD-карту** — скачайте offline-прошивку с сайта Bambu Lab
- **Официальное приложение** Bambu Studio / Bambu Handy

### Сборка из исходников

```bash
pip install -r requirements.txt
python bambu_updater.py
```

### Если что-то не работает

Программа создаёт лог-файл `bambu_updater_*.log` — отправьте его для диагностики.

---

<a name="en"></a>
## 🇬🇧 English

### Description

CLI tool for updating **Chinese (region-locked)** Bambu Lab 3D printers to the last firmware version that still supports MQTT updates.

> ⚠️ **Important:** After updating to these versions, further MQTT updates will be blocked. Future updates require SD card or official app only.

### Supported Printers and Versions

| Model | Target Version |
|-------|----------------|
| A1 | 01.04.00.00 |
| A1 Mini | 01.04.00.00 |
| P1P / P1S | 01.07.00.00 |
| X1 / X1 Carbon | 01.08.05.00 |
| X1E | 01.01.02.00 |

### ❌ Not Supported

- **Global printers (Europe, USA)** — blocked since January 2025, error 302/305
- Updates to versions newer than those listed above

### Download

Download the file for your system from [Releases](../../releases):

| System | File |
|--------|------|
| 🪟 Windows | `bambu-updater-windows-x64.exe` |
| 🐧 Linux | `bambu-updater-linux-x64` |
| 🍎 macOS Intel | `bambu-updater-macos-x64` |
| 🍎 macOS M1/M2/M3 | `bambu-updater-macos-arm64` |

### Running

**Windows:** Double-click the `.exe` file

**Linux/macOS:**
```bash
chmod +x bambu-updater-linux-x64
./bambu-updater-linux-x64
```

### Before You Start

You'll need these from your printer:

| Parameter | Where to find |
|-----------|---------------|
| **IP Address** | Settings → Network → LAN Only Mode |
| **Access Code** | Settings → Network → LAN Only Mode |
| **Serial Number** | Settings → Device |

> 💡 Enable **LAN Only Mode** if it's disabled

### What's Next?

After updating via this tool, for future updates use:
- **SD card** — download offline firmware from Bambu Lab website
- **Official app** Bambu Studio / Bambu Handy

### Building from Source

```bash
pip install -r requirements.txt
python bambu_updater.py
```

### Troubleshooting

The program creates a log file `bambu_updater_*.log` — send it for diagnostics.

---

## License

MIT
