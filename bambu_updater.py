#!/usr/bin/env python3
"""
Bambu Lab Firmware Updater
Cross-platform CLI tool for updating Bambu Lab 3D printers via MQTT.
Works on Linux, macOS, and Windows.
"""

import re
import ssl
import sys
import json
import time
import socket
import argparse
import logging
import platform
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

import cloudscraper
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.progress import Progress, SpinnerColumn, TextColumn
import paho.mqtt.client as mqtt

console = Console()

# ============================================================================
# LOGGING SETUP
# ============================================================================

def get_log_path() -> Path:
    """Get platform-appropriate log file path."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"bambu_updater_{timestamp}.log"
    
    # Try current directory first, then temp
    try:
        log_path = Path.cwd() / filename
        log_path.touch()
        return log_path
    except Exception:
        pass
    
    # Fallback to temp directory
    if platform.system() == "Windows":
        temp_dir = Path.home() / "AppData" / "Local" / "Temp"
    else:
        temp_dir = Path("/tmp")
    
    return temp_dir / filename


LOG_PATH = get_log_path()

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(LOG_PATH, encoding='utf-8'),
    ]
)
logger = logging.getLogger("bambu_updater")

# Log system info at startup
logger.info("=" * 60)
logger.info("Bambu Lab Firmware Updater started")
logger.info(f"Platform: {platform.system()} {platform.release()}")
logger.info(f"Python: {platform.python_version()}")
logger.info(f"Log file: {LOG_PATH}")
logger.info("=" * 60)

# ============================================================================
# LOCALIZATION
# ============================================================================

LANG = "en"  # Default language

TEXTS = {
    "en": {
        "select_language": "Select language / Выберите язык",
        "banner_title": "🖨️  Bambu Lab Firmware Updater",
        "banner_subtitle": "Update Chinese region-locked printers via LAN (no cloud needed)",
        
        "step1_title": "Step 1: Connection info",
        "step1_hint_title": "📍 Where to find",
        "step1_hint": (
            "[bold]On your printer go to:[/bold]\n"
            "  Settings → Network → LAN Only Mode\n\n"
            "[dim]Enable LAN Only Mode if disabled.[/dim]\n"
            "[dim]You'll see IP Address and Access Code there.[/dim]"
        ),
        "enter_ip": "Enter printer IP address",
        "enter_access_code": "Enter Access Code (8 digits)",
        "printer_found": "✓ Printer found at",
        "printer_not_found": "⚠ Could not connect to",
        "continue_anyway": "Continue anyway?",
        
        "step2_title": "Step 2: Serial Number",
        "step2_hint_title": "📍 Where to find", 
        "step2_hint": (
            "[bold]On your printer go to:[/bold]\n"
            "  Settings → Device\n\n"
            "[dim]Serial Number is displayed there (e.g., 01P00A123456789)[/dim]"
        ),
        "enter_serial": "Enter Serial Number",
        
        "step3_title": "Step 3: Printer model",
        "select_model": "Select your printer model",
        
        "step4_title": "Step 4: Fetching firmware",
        "checking": "Checking",
        "found": "✓",
        "not_found": "✗ Not found",
        "firmware_not_found": "Could not find firmware for",
        "enter_url_manually": "Would you like to enter firmware URL manually?",
        "enter_firmware_url": "Enter firmware JSON URL",
        "enter_version": "Enter version (e.g., 01.05.02.00)",
        
        "step5_title": "Step 5: Confirm update",
        "update_summary": "Update Summary",
        "param": "Parameter",
        "value": "Value",
        "proceed_update": "Proceed with firmware update?",
        "cancelled": "Update cancelled.",
        
        "step6_title": "Step 6: Updating",
        "connecting": "Connecting to",
        "connected": "✓ Connected to printer!",
        "subscribed": "Subscribed to:",
        "connection_failed": "✗ Connection failed:",
        "sending_command": "Sending upgrade command:",
        "version": "Version",
        "command_sent": "✓ Upgrade command sent successfully!",
        "check_printer": "Check your printer screen for update progress.",
        "update_time": "This may take 10-30 minutes. Do not power off the printer.",
        "warning_reboot": "⚠️  IF UPDATE FAILS: Reboot the printer and try again!",
        "warning_step": "💡 TIP: Update step by step (e.g. 01.03→01.04→01.05→01.06→01.07)",
        "connect_failed_tips": "Failed to connect to printer. Check:",
        "tip1": "- Printer is on and connected to network",
        "tip2": "- Access code is correct",
        "tip3": "- LAN mode is enabled on printer",
        "done": "Done! Check your printer for update status.",
        
        "error_bad_password": "Bad username or password (check access code)",
        "log_saved": "Log file saved to:",
        "log_hint": "If you have issues, send this file for support.",
    },
    "ru": {
        "select_language": "Select language / Выберите язык",
        "banner_title": "🖨️  Bambu Lab Firmware Updater",
        "banner_subtitle": "Обновление китайских принтеров через локальную сеть (без облака)",
        
        "step1_title": "Шаг 1: Данные для подключения",
        "step1_hint_title": "📍 Где найти",
        "step1_hint": (
            "[bold]На принтере перейдите:[/bold]\n"
            "  Settings → Network → LAN Only Mode\n\n"
            "[dim]Включите LAN Only Mode если выключен.[/dim]\n"
            "[dim]Там вы увидите IP Address и Access Code.[/dim]"
        ),
        "enter_ip": "Введите IP-адрес принтера",
        "enter_access_code": "Введите Access Code (8 цифр)",
        "printer_found": "✓ Принтер найден:",
        "printer_not_found": "⚠ Не удалось подключиться к",
        "continue_anyway": "Продолжить всё равно?",
        
        "step2_title": "Шаг 2: Серийный номер",
        "step2_hint_title": "📍 Где найти",
        "step2_hint": (
            "[bold]На принтере перейдите:[/bold]\n"
            "  Settings → Device\n\n"
            "[dim]Серийный номер отображается там (например, 01P00A123456789)[/dim]"
        ),
        "enter_serial": "Введите Serial Number",
        
        "step3_title": "Шаг 3: Модель принтера",
        "select_model": "Выберите модель принтера",
        
        "step4_title": "Шаг 4: Получение прошивки",
        "checking": "Проверяю",
        "found": "✓",
        "not_found": "✗ Не найдено",
        "firmware_not_found": "Не удалось найти прошивку для",
        "enter_url_manually": "Хотите ввести URL прошивки вручную?",
        "enter_firmware_url": "Введите URL прошивки (JSON)",
        "enter_version": "Введите версию (например, 01.05.02.00)",
        
        "step5_title": "Шаг 5: Подтверждение",
        "update_summary": "Сводка обновления",
        "param": "Параметр",
        "value": "Значение",
        "proceed_update": "Начать обновление прошивки?",
        "cancelled": "Обновление отменено.",
        
        "step6_title": "Шаг 6: Обновление",
        "connecting": "Подключение к",
        "connected": "✓ Подключено к принтеру!",
        "subscribed": "Подписка на:",
        "connection_failed": "✗ Ошибка подключения:",
        "sending_command": "Отправка команды обновления:",
        "version": "Версия",
        "command_sent": "✓ Команда обновления отправлена!",
        "check_printer": "Проверьте экран принтера для отслеживания прогресса.",
        "update_time": "Обновление займёт 10-30 минут. Не выключайте принтер.",
        "warning_reboot": "⚠️  ЕСЛИ ОШИБКА: Перезагрузите принтер и попробуйте снова!",
        "warning_step": "💡 СОВЕТ: Обновляйтесь пошагово (напр. 01.03→01.04→01.05→01.06→01.07)",
        "connect_failed_tips": "Не удалось подключиться. Проверьте:",
        "tip1": "- Принтер включен и подключён к сети",
        "tip2": "- Access code правильный",
        "tip3": "- LAN Only Mode включен на принтере",
        "done": "Готово! Проверьте статус обновления на принтере.",
        
        "error_bad_password": "Неверный access code",
        "log_saved": "Лог-файл сохранён:",
        "log_hint": "Если возникли проблемы, отправьте этот файл для поддержки.",
    }
}


def t(key: str) -> str:
    """Get translated text."""
    return TEXTS.get(LANG, TEXTS["en"]).get(key, key)


# ============================================================================
# DATA CLASSES
# ============================================================================

PRINTER_MODELS = {
    "X1": {"code": "BL-P001", "name": "X1 / X1 Carbon"},
    "X1E": {"code": "C13", "name": "X1E"},
    "P1P": {"code": "C11", "name": "P1P"},
    "P1S": {"code": "C11", "name": "P1S"},
    "A1": {"code": "N2S", "name": "A1"},
    "A1mini": {"code": "N1", "name": "A1 Mini"},
}

FIRMWARE_PAGES = {
    "X1": "https://bambulab.com/en/support/firmware-download/x1",
    "X1E": "https://bambulab.com/en/support/firmware-download/x1e",
    "P1P": "https://bambulab.com/en/support/firmware-download/p1",
    "P1S": "https://bambulab.com/en/support/firmware-download/p1",
    "A1": "https://bambulab.com/en/support/firmware-download/a1",
    "A1mini": "https://bambulab.com/en/support/firmware-download/a1-mini",
}


@dataclass
class BambuPrinter:
    """Represents a Bambu Lab printer."""
    name: str
    ip: str
    port: int = 8883
    serial: str = ""
    model: str = ""
    access_code: str = ""


@dataclass
class FirmwareInfo:
    """Represents firmware information."""
    model: str
    version: str
    url: str
    device_code: str


# ============================================================================
# NETWORK
# ============================================================================

def check_printer_connection(ip: str, port: int = 8883, timeout: float = 2.0) -> bool:
    """Check if printer is reachable on MQTT port."""
    logger.info(f"Checking connection to {ip}:{port}")
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((ip, port))
        sock.close()
        success = result == 0
        logger.info(f"Connection check result: {'OK' if success else 'FAILED'} (code: {result})")
        return success
    except Exception as e:
        logger.error(f"Connection check error: {e}")
        return False


# ============================================================================
# FIRMWARE FETCHING (from fetch.py logic)
# ============================================================================

def fetch_firmware_url(url: str) -> Optional[str]:
    """Fetch firmware download URL from Bambu Lab website using cloudscraper."""
    logger.info(f"Fetching firmware page: {url}")
    try:
        scraper = cloudscraper.create_scraper()
        response = scraper.get(url)
        logger.info(f"Response status: {response.status_code}")
        text = response.text
        logger.debug(f"Response length: {len(text)} bytes")
        
        # Search for offline firmware URL in the raw HTML
        pattern = r'https://public-cdn\.bblmw\.com/upgrade/device/offline/[^"]+\.zip'
        match = re.search(pattern, text)
        
        if match:
            href = match.group(0)
            logger.info(f"Found firmware URL: {href}")
            return href
        
        logger.warning("No firmware URL found in page")
        if 'public-cdn' in text:
            logger.debug("'public-cdn' found but pattern didn't match")
        else:
            logger.debug("'public-cdn' not in page - possible Cloudflare block")
                    
    except Exception as e:
        logger.error(f"Error fetching firmware: {e}", exc_info=True)
        console.print(f"[red]Error: {e}[/red]")
    return None


def parse_firmware_url(offline_url: str) -> Optional[FirmwareInfo]:
    """Parse offline firmware URL to extract version info and build OTA URL."""
    logger.info(f"Parsing firmware URL: {offline_url}")
    
    # Pattern: offline/{device}/{version}/{hash}/offline-{filename}.zip
    # Example: offline/N1/01.07.00.00/3b63468a6f/offline-ota-n1_v01.07.00.00-20251024143133.zip
    pattern = r"offline/([\w-]+)/([\d\.]+)/(\w+)/offline-([\w\-\.]+)\.zip"
    match = re.search(pattern, offline_url)
    
    if match:
        device_code, version, product_hash, filename = match.groups()
        logger.info(f"Parsed: device={device_code}, version={version}, hash={product_hash}")
        
        # Build OTA JSON URL
        # Example: https://public-cdn.bblmw.com/upgrade/device/N1/01.07.00.00/product/3b63468a6f/ota-n1_v01.07.00.00-20251024143133.json.sig
        # Remove 'offline-' prefix from filename for OTA URL
        ota_filename = filename.replace("offline-", "")
        ota_url = (
            f"https://public-cdn.bblmw.com/upgrade/device/{device_code}/"
            f"{version}/product/{product_hash}/{ota_filename}.json.sig"
        )
        
        logger.info(f"Built OTA URL: {ota_url}")
        
        return FirmwareInfo(
            model=device_code,
            version=version,
            url=ota_url,
            device_code=device_code
        )
    
    logger.error(f"Failed to parse firmware URL: {offline_url}")
    return None


def fetch_all_firmware_versions(model: str) -> list[FirmwareInfo]:
    """Fetch all available firmware versions for a model."""
    if model not in FIRMWARE_PAGES:
        return []
    
    url = FIRMWARE_PAGES[model]
    device_code = PRINTER_MODELS[model]["code"]
    
    # Map model to device code in URL
    device_url_code = {
        "X1": "BL-P001", "X1E": "C13", "P1P": "C11", "P1S": "C11",
        "A1": "N2S", "A1mini": "N1"
    }.get(model, device_code)
    
    logger.info(f"Fetching all firmware versions for {model} ({device_url_code})")
    
    try:
        scraper = cloudscraper.create_scraper()
        response = scraper.get(url)
        
        # Find all firmware URLs
        pattern = rf'https://public-cdn\.bblmw\.com/upgrade/device/offline/({device_url_code})/([\d\.]+)/(\w+)/offline-([\w\-\.]+)\.zip'
        matches = re.findall(pattern, response.text)
        
        # Build firmware list (unique versions)
        seen = set()
        firmwares = []
        for device, version, hash_id, filename in matches:
            if version not in seen:
                seen.add(version)
                ota_url = f"https://public-cdn.bblmw.com/upgrade/device/{device}/{version}/product/{hash_id}/{filename.replace('offline-', '')}.json.sig"
                firmwares.append(FirmwareInfo(
                    model=model,
                    version=version,
                    url=ota_url,
                    device_code=device
                ))
        
        # Sort by version descending
        firmwares.sort(key=lambda f: f.version, reverse=True)
        logger.info(f"Found {len(firmwares)} versions: {[f.version for f in firmwares]}")
        return firmwares
        
    except Exception as e:
        logger.error(f"Error fetching firmware versions: {e}")
        return []


def fetch_firmware_for_model(model: str) -> Optional[FirmwareInfo]:
    """Fetch firmware info for a specific model (latest or user selected)."""
    firmwares = fetch_all_firmware_versions(model)
    
    if not firmwares:
        console.print(f"  [red]{t('not_found')}[/red]: {model}")
        return None
    
    # Show available versions
    console.print(f"\n  [green]{t('found')}[/green] {len(firmwares)} versions:")
    
    table = Table()
    table.add_column("#", style="cyan", justify="center")
    table.add_column(t("version"), style="green")
    
    for i, fw in enumerate(firmwares, 1):
        table.add_row(str(i), fw.version)
    
    console.print(table)
    
    choice = Prompt.ask(
        "Select version (1 = latest)",
        default="1"
    )
    
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(firmwares):
            selected = firmwares[idx]
            logger.info(f"User selected firmware version: {selected.version}")
            return selected
    except ValueError:
        pass
    
    return firmwares[0]  # Default to latest


# ============================================================================
# MQTT UPDATER
# ============================================================================

class MQTTUpdater:
    """Handles MQTT connection and firmware update commands."""
    
    def __init__(self, printer: BambuPrinter):
        self.printer = printer
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv311)
        self.connected = False
        self._setup_client()
        logger.info(f"MQTTUpdater initialized for {printer.ip} (serial: {printer.serial})")
    
    def _setup_client(self):
        """Setup MQTT client with SSL."""
        self.client.username_pw_set("bblp", self.printer.access_code)
        
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE
        self.client.tls_set_context(ssl_context)
        self.client.tls_insecure_set(True)
        
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
    
    def _on_connect(self, client, userdata, flags, reason_code, properties):
        logger.info(f"MQTT on_connect callback: rc={reason_code}, flags={flags}")
        if reason_code == 0:
            self.connected = True
            console.print(f"[green]{t('connected')}[/green]")
            topic = f"device/{self.printer.serial}/report"
            client.subscribe(topic)
            logger.info(f"Subscribed to topic: {topic}")
            console.print(f"[dim]{t('subscribed')} {topic}[/dim]")
        else:
            error_messages = {
                1: "Incorrect protocol version",
                2: "Invalid client identifier",
                3: "Server unavailable",
                4: t("error_bad_password"),
                5: "Not authorized",
            }
            msg = error_messages.get(reason_code.value, f"Error code: {reason_code}")
            logger.error(f"MQTT connection failed: {msg} (rc={reason_code})")
            console.print(f"[red]{t('connection_failed')} {msg}[/red]")
    
    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties):
        self.connected = False
        logger.info(f"MQTT disconnected: rc={reason_code}")
    
    def _on_message(self, client, userdata, msg):
        """Log incoming messages."""
        try:
            payload = json.loads(msg.payload.decode())
            logger.debug(f"MQTT message on {msg.topic}: {json.dumps(payload, indent=2)}")
        except Exception:
            logger.debug(f"MQTT message on {msg.topic}: {msg.payload}")
    
    def connect(self, timeout: float = 10.0) -> bool:
        """Connect to the printer."""
        logger.info(f"Connecting to MQTT broker at {self.printer.ip}:8883")
        try:
            console.print(f"[dim]{t('connecting')} {self.printer.ip}:8883...[/dim]")
            self.client.connect(self.printer.ip, 8883, keepalive=60)
            self.client.loop_start()
            
            start = time.time()
            while not self.connected and (time.time() - start) < timeout:
                time.sleep(0.1)
            
            if self.connected:
                logger.info("MQTT connection successful")
            else:
                logger.error(f"MQTT connection timeout after {timeout}s")
            
            return self.connected
        except Exception as e:
            logger.error(f"MQTT connection error: {e}", exc_info=True)
            console.print(f"[red]{t('connection_failed')} {e}[/red]")
            return False
    
    def disconnect(self):
        """Disconnect from printer."""
        logger.info("Disconnecting from MQTT")
        self.client.loop_stop()
        self.client.disconnect()
    
    def send_upgrade_command(self, firmware: FirmwareInfo) -> bool:
        """Send firmware upgrade command."""
        if not self.connected:
            logger.error("Cannot send upgrade command: not connected")
            return False
        
        topic = f"device/{self.printer.serial}/request"
        
        # Format for Chinese printers (region-locked)
        payload = {
            "user_id": "0",
            "upgrade": {
                "sequence_id": "0",
                "command": "upgrade_history",
                "src_id": 2,
                "firmware_optional": {
                    "firmware": {
                        "version": firmware.version,
                        "url": firmware.url,
                        "force_update": False,
                        "description": "",
                        "status": "release"
                    },
                    "ams": []
                }
            }
        }
        
        logger.info(f"Sending upgrade command to {topic}")
        logger.info(f"Payload: {json.dumps(payload, indent=2)}")
        
        console.print(f"\n[bold]{t('sending_command')}[/bold]")
        console.print(f"  {t('version')}: [cyan]{firmware.version}[/cyan]")
        console.print(f"  URL: [dim]{firmware.url}[/dim]")
        
        try:
            result = self.client.publish(topic, json.dumps(payload))
            logger.info(f"Publish result: rc={result.rc}")
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info("Upgrade command sent successfully")
                console.print(f"[green]{t('command_sent')}[/green]")
                console.print(f"[yellow]{t('check_printer')}[/yellow]")
                console.print(f"[yellow]{t('update_time')}[/yellow]")
                console.print()
                console.print(Panel(
                    f"[bold red]{t('warning_reboot')}[/bold red]\n\n"
                    f"[bold cyan]{t('warning_step')}[/bold cyan]",
                    title="⚠️ IMPORTANT / ВАЖНО",
                    border_style="red"
                ))
                return True
            else:
                logger.error(f"Publish failed with rc={result.rc}")
        except Exception as e:
            logger.error(f"Error sending upgrade command: {e}", exc_info=True)
            console.print(f"[red]Error: {e}[/red]")
        return False


# ============================================================================
# UI
# ============================================================================

def display_banner():
    """Display application banner."""
    banner = f"[bold]{t('banner_title')}[/bold]\n\n{t('banner_subtitle')}"
    console.print(Panel(banner, style="bold blue"))


def show_log_info():
    """Show log file location."""
    console.print(f"\n[dim]{'─' * 50}[/dim]")
    console.print(f"[dim]{t('log_saved')}[/dim]")
    console.print(f"[cyan]{LOG_PATH}[/cyan]")
    console.print(f"[dim]{t('log_hint')}[/dim]")


def select_language() -> str:
    """Ask user to select language."""
    console.print("\n[bold]Select language / Выберите язык:[/bold]")
    console.print("  1. English")
    console.print("  2. Русский")
    
    choice = Prompt.ask("\nChoice / Выбор", choices=["1", "2"], default="1")
    return "ru" if choice == "2" else "en"


def select_model() -> str:
    """Display model selection menu."""
    table = Table(title=t("select_model"))
    table.add_column("#", style="cyan", justify="center")
    table.add_column("Model", style="green")
    
    models = list(PRINTER_MODELS.keys())
    for i, model in enumerate(models, 1):
        info = PRINTER_MODELS[model]
        table.add_row(str(i), info["name"])
    
    console.print(table)
    
    choice = Prompt.ask(t("select_model"), default="1")
    
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(models):
            return models[idx]
    except ValueError:
        pass
    
    return "P1S"  # Default


# ============================================================================
# MAIN
# ============================================================================

def main():
    """Main application entry point."""
    global LANG
    
    # Select language first
    LANG = select_language()
    logger.info(f"Language selected: {LANG}")
    
    display_banner()
    
    # Step 1: Connection info
    console.print(f"\n[bold cyan]{t('step1_title')}[/bold cyan]")
    console.print(Panel(t("step1_hint"), title=t("step1_hint_title"), border_style="blue"))
    
    ip = Prompt.ask(f"\n{t('enter_ip')}")
    logger.info(f"User entered IP: {ip}")
    
    if check_printer_connection(ip):
        console.print(f"[green]{t('printer_found')} {ip}[/green]")
    else:
        console.print(f"[yellow]{t('printer_not_found')} {ip}:8883[/yellow]")
        if not Confirm.ask(t("continue_anyway")):
            return
    
    access_code = Prompt.ask(t("enter_access_code"))
    
    # Step 2: Serial number
    console.print(f"\n[bold cyan]{t('step2_title')}[/bold cyan]")
    console.print(Panel(t("step2_hint"), title=t("step2_hint_title"), border_style="blue"))
    
    serial = Prompt.ask(f"\n{t('enter_serial')}")
    logger.info(f"User entered serial: {serial}")
    
    # Step 3: Model
    console.print(f"\n[bold cyan]{t('step3_title')}[/bold cyan]")
    model = select_model()
    logger.info(f"User selected model: {model}")
    
    # Step 4: Fetch firmware
    console.print(f"\n[bold cyan]{t('step4_title')}[/bold cyan]")
    
    firmware = fetch_firmware_for_model(model)
    
    if not firmware:
        logger.error(f"Could not find firmware for model: {model}")
        console.print(f"[red]{t('firmware_not_found')} {model}[/red]")
        
        if Confirm.ask(t("enter_url_manually")):
            url = Prompt.ask(t("enter_firmware_url"))
            version = Prompt.ask(t("enter_version"))
            firmware = FirmwareInfo(
                model=model,
                version=version,
                url=url,
                device_code=PRINTER_MODELS[model]["code"]
            )
            logger.info(f"User entered manual firmware: {url} v{version}")
        else:
            show_log_info()
            return
    else:
        logger.info(f"Found firmware: {firmware.version} - {firmware.url}")
    
    # Step 5: Confirm
    console.print(f"\n[bold cyan]{t('step5_title')}[/bold cyan]")
    
    table = Table(title=t("update_summary"))
    table.add_column(t("param"), style="cyan")
    table.add_column(t("value"), style="green")
    table.add_row("IP", ip)
    table.add_row("Serial", serial)
    table.add_row("Model", PRINTER_MODELS[model]["name"])
    table.add_row(t("version"), firmware.version)
    
    console.print(table)
    
    if not Confirm.ask(f"\n[bold yellow]{t('proceed_update')}[/bold yellow]"):
        console.print(f"[dim]{t('cancelled')}[/dim]")
        return
    
    # Step 6: Update
    console.print(f"\n[bold cyan]{t('step6_title')}[/bold cyan]")
    
    printer = BambuPrinter(
        name="Bambu Printer",
        ip=ip,
        serial=serial,
        model=model,
        access_code=access_code
    )
    
    updater = MQTTUpdater(printer)
    
    if not updater.connect():
        console.print(f"[red]{t('connect_failed_tips')}[/red]")
        console.print(f"  {t('tip1')}")
        console.print(f"  {t('tip2')}")
        console.print(f"  {t('tip3')}")
        show_log_info()
        return
    
    try:
        updater.send_upgrade_command(firmware)
    finally:
        updater.disconnect()
    
    console.print(f"\n[bold]{t('done')}[/bold]")
    
    # Show log file path
    show_log_info()


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Bambu Lab Firmware Updater"
    )
    parser.add_argument("--ip", help="Printer IP address")
    parser.add_argument("--serial", help="Printer serial number")
    parser.add_argument("--model", choices=list(PRINTER_MODELS.keys()), help="Printer model")
    parser.add_argument("--code", help="Access code (8 digits)")
    parser.add_argument("--lang", choices=["en", "ru"], default="en", help="Language")
    parser.add_argument("-y", "--yes", action="store_true", help="Skip confirmation")
    
    return parser.parse_args()


def main_cli():
    """CLI entry point."""
    global LANG
    args = parse_args()
    
    # Direct mode with all arguments
    if args.ip and args.serial and args.model and args.code:
        LANG = args.lang
        display_banner()
        
        console.print(f"\n[cyan]Direct update mode[/cyan]")
        
        printer = BambuPrinter(
            name="CLI",
            ip=args.ip,
            serial=args.serial,
            model=args.model,
            access_code=args.code
        )
        
        firmware = fetch_firmware_for_model(args.model)
        if not firmware:
            console.print(f"[red]{t('firmware_not_found')} {args.model}[/red]")
            return
        
        if not args.yes:
            if not Confirm.ask(t("proceed_update")):
                return
        
        updater = MQTTUpdater(printer)
        if updater.connect():
            try:
                updater.send_upgrade_command(firmware)
            finally:
                updater.disconnect()
        return
    
    # Interactive mode
    main()


if __name__ == "__main__":
    try:
        main_cli()
    except KeyboardInterrupt:
        console.print("\n[dim]Cancelled.[/dim]")
        sys.exit(0)
