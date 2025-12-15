#!/usr/bin/env python3
"""
Bambu Lab Firmware Updater
Update Chinese region-locked Bambu Lab printers to the last "safe" firmware version
that still allows MQTT updates. After this version, only SD card updates work.

Works on Linux, macOS, and Windows.
"""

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
from threading import Event, Lock

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
import paho.mqtt.client as mqtt

console = Console()

# ============================================================================
# LOGGING SETUP
# ============================================================================

def get_log_path() -> Path:
    """Get platform-appropriate log file path."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"bambu_updater_{timestamp}.log"
    
    try:
        log_path = Path.cwd() / filename
        log_path.touch()
        return log_path
    except Exception:
        pass
    
    if platform.system() == "Windows":
        temp_dir = Path.home() / "AppData" / "Local" / "Temp"
    else:
        temp_dir = Path("/tmp")
    
    return temp_dir / filename


LOG_PATH = get_log_path()

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(LOG_PATH, encoding='utf-8'),
    ]
)
logger = logging.getLogger("bambu_updater")

logger.info("=" * 60)
logger.info("Bambu Lab Firmware Updater started")
logger.info(f"Platform: {platform.system()} {platform.release()}")
logger.info(f"Python: {platform.python_version()}")
logger.info(f"Log file: {LOG_PATH}")
logger.info("=" * 60)

# ============================================================================
# LOCALIZATION
# ============================================================================

LANG = "en"

TEXTS = {
    "en": {
        "select_language": "Select language / Выберите язык",
        "banner_title": "🖨️  Bambu Lab Firmware Updater",
        "banner_subtitle": "Update Chinese region-locked printers to last MQTT-compatible firmware",
        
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
        
        "step4_title": "Step 4: Confirm update",
        "update_summary": "Update Summary",
        "param": "Parameter",
        "value": "Value",
        "target_version": "Target version",
        "proceed_update": "Proceed with firmware update?",
        "cancelled": "Update cancelled.",
        
        "step5_title": "Step 5: Updating",
        "connecting": "Connecting to",
        "connected": "✓ Connected to printer!",
        "subscribed": "Subscribed to:",
        "connection_failed": "✗ Connection failed:",
        "sending_command": "Sending upgrade command:",
        "version": "Version",
        "command_sent": "✓ Upgrade command sent successfully!",
        "check_printer": "Check your printer screen for update progress.",
        "update_time": "This may take 10-30 minutes. Do not power off the printer.",
        "warning_title": "⚠️ IMPORTANT",
        "warning_text": (
            "After this update, MQTT firmware updates will be BLOCKED.\n"
            "Future updates will require SD card or official app."
        ),
        "connect_failed_tips": "Failed to connect to printer. Check:",
        "tip1": "- Printer is on and connected to network",
        "tip2": "- Access code is correct",
        "tip3": "- LAN mode is enabled on printer",
        "done": "Done! Check your printer for update status.",
        "monitor_prompt": "Monitor update progress? (recommended)",
        "monitoring": "Monitoring update status... Press Ctrl+C to stop.",
        
        "error_bad_password": "Bad username or password (check access code)",
        "log_saved": "Log file saved to:",
        "log_hint": "If you have issues, send this file for support.",
    },
    "ru": {
        "select_language": "Select language / Выберите язык",
        "banner_title": "🖨️  Bambu Lab Firmware Updater",
        "banner_subtitle": "Обновление китайских принтеров до последней MQTT-совместимой прошивки",
        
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
        
        "step4_title": "Шаг 4: Подтверждение",
        "update_summary": "Сводка обновления",
        "param": "Параметр",
        "value": "Значение",
        "target_version": "Целевая версия",
        "proceed_update": "Начать обновление прошивки?",
        "cancelled": "Обновление отменено.",
        
        "step5_title": "Шаг 5: Обновление",
        "connecting": "Подключение к",
        "connected": "✓ Подключено к принтеру!",
        "subscribed": "Подписка на:",
        "connection_failed": "✗ Ошибка подключения:",
        "sending_command": "Отправка команды обновления:",
        "version": "Версия",
        "command_sent": "✓ Команда обновления отправлена!",
        "check_printer": "Проверьте экран принтера для отслеживания прогресса.",
        "update_time": "Обновление займёт 10-30 минут. Не выключайте принтер.",
        "warning_title": "⚠️ ВАЖНО",
        "warning_text": (
            "После этого обновления MQTT-обновления будут ЗАБЛОКИРОВАНЫ.\n"
            "Дальнейшие обновления только через SD-карту или офиц. приложение."
        ),
        "connect_failed_tips": "Не удалось подключиться. Проверьте:",
        "tip1": "- Принтер включен и подключён к сети",
        "tip2": "- Access code правильный",
        "tip3": "- LAN Only Mode включен на принтере",
        "done": "Готово! Проверьте статус обновления на принтере.",
        "monitor_prompt": "Понаблюдать прогресс обновления? (рекомендуется)",
        "monitoring": "Слежение за статусом обновления... Нажмите Ctrl+C чтобы остановить.",
        
        "error_bad_password": "Неверный access code",
        "log_saved": "Лог-файл сохранён:",
        "log_hint": "Если возникли проблемы, отправьте этот файл для поддержки.",
    }
}


def t(key: str) -> str:
    """Get translated text."""
    return TEXTS.get(LANG, TEXTS["en"]).get(key, key)


# ============================================================================
# HARDCODED FIRMWARE DATA
# Last versions that allow MQTT updates on Chinese region-locked printers
# ============================================================================

FIRMWARE_PAYLOADS = {
    "A1": {
        "name": "A1",
        "version": "01.04.00.00",
        "payload": {
            "user_id": "0",
            "upgrade": {
                "sequence_id": "0",
                "command": "upgrade_history",
                "src_id": 2,
                "firmware_optional": {
                    "firmware": {
                        "version": "01.04.00.00",
                        "url": "https://public-cdn.bblmw.com/upgrade/device/N2S/01.04.00.00/product/1496eccbb7/ota-n2s_v01.04.00.00-20241210144933.json.sig",
                        "force_update": False,
                        "description": "",
                        "status": "release"
                    },
                    "ams": []
                }
            }
        }
    },
    "A1mini": {
        "name": "A1 Mini",
        "version": "01.04.00.00",
        "payload": {
            "user_id": "0",
            "upgrade": {
                "sequence_id": "0",
                "command": "upgrade_history",
                "src_id": 2,
                "firmware_optional": {
                    "firmware": {
                        "version": "01.04.00.00",
                        "url": "https://public-cdn.bblmw.com/upgrade/device/N1/01.04.00.00/product/1496eccbb7/ota-n1_v01.04.00.00-20241210144819.json.sig",
                        "force_update": False,
                        "description": "",
                        "status": "release"
                    },
                    "ams": []
                }
            }
        }
    },
    "P1": {
        "name": "P1P / P1S",
        "version": "01.07.00.00",
        "payload": {
            "user_id": "0",
            "upgrade": {
                "sequence_id": "0",
                "command": "upgrade_history",
                "src_id": 2,
                "firmware_optional": {
                    "firmware": {
                        "version": "01.07.00.00",
                        "url": "https://public-cdn.bblmw.com/upgrade/device/C11/01.07.00.00/product/3b63468a6f/ota-p003_v01.07.00.00-20241210145014.json.sig",
                        "force_update": False,
                        "description": "",
                        "status": "release"
                    },
                    "ams": [
                        {
                            "dev_model_name": "BL-A001",
                            "address": 0,
                            "device_id": "",
                            "firmware": [
                                {
                                    "version": "00.00.06.49",
                                    "force_update": False,
                                    "url": "https://public-cdn.bblmw.com/upgrade/device/BL-A001/00.00.06.49/product/ef67633af9/ams-ota_v00.00.06.49-20241021110111.json.sig",
                                    "description": "",
                                    "status": "testing"
                                }
                            ],
                            "firmware_current": None
                        }
                    ]
                }
            }
        }
    },
    "X1": {
        "name": "X1 / X1 Carbon",
        "version": "01.08.05.00",
        "payload": {
            "user_id": "0",
            "upgrade": {
                "sequence_id": "0",
                "command": "upgrade_history",
                "src_id": 2,
                "firmware_optional": {
                    "firmware": {
                        "version": "01.08.05.00",
                        "url": "https://public-cdn.bblmw.com/upgrade/device/BL-P001/01.08.05.00/product/02c0a59ff7/ota-p001_v01.08.05.00-20250312100742.json.sig",
                        "force_update": False,
                        "description": "",
                        "status": "release"
                    },
                    "ams": [
                        {
                            "dev_model_name": "BL-A001",
                            "address": 0,
                            "device_id": "",
                            "firmware": [
                                {
                                    "version": "00.00.06.49",
                                    "force_update": False,
                                    "url": "https://public-cdn.bblmw.com/upgrade/device/BL-A001/00.00.06.49/product/ef67633af9/ams-ota_v00.00.06.49-20241021110111.json.sig",
                                    "description": "",
                                    "status": "testing"
                                }
                            ],
                            "firmware_current": None
                        }
                    ]
                }
            }
        }
    },
    "X1E": {
        "name": "X1E",
        "version": "01.01.02.00",
        "payload": {
            "user_id": "0",
            "upgrade": {
                "sequence_id": "0",
                "command": "upgrade_history",
                "src_id": 2,
                "firmware_optional": {
                    "firmware": {
                        "version": "01.01.02.00",
                        "url": "https://public-cdn.bblmw.com/upgrade/device/C13/01.01.02.00/product/00723464fd/ota-c13_v01.01.02.00-20240716175336.json.sig",
                        "force_update": False,
                        "description": "",
                        "status": "release"
                    },
                    "ams": [
                        {
                            "dev_model_name": "BL-A001",
                            "address": 0,
                            "device_id": "",
                            "firmware": [
                                {
                                    "version": "00.00.06.49",
                                    "force_update": False,
                                    "url": "https://public-cdn.bblmw.com/upgrade/device/BL-A001/00.00.06.49/product/ef67633af9/ams-ota_v00.00.06.49-20241021110111.json.sig",
                                    "description": "",
                                    "status": "testing"
                                }
                            ],
                            "firmware_current": None
                        }
                    ]
                }
            }
        }
    },
}


# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass
class BambuPrinter:
    """Represents a Bambu Lab printer."""
    name: str
    ip: str
    port: int = 8883
    serial: str = ""
    model: str = ""
    access_code: str = ""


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
        
        self._upgrade_reply: Optional[dict] = None
        self._upgrade_state: dict = {}
        self._state_event = Event()
        self._lock = Lock()
    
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
        """Handle incoming MQTT messages."""
        try:
            payload = json.loads(msg.payload.decode())
            logger.debug(f"MQTT message on {msg.topic}: {json.dumps(payload, indent=2)}")
            
            # Capture upgrade reply
            if isinstance(payload, dict) and "upgrade" in payload:
                with self._lock:
                    self._upgrade_reply = payload.get("upgrade")
            
            # Capture upgrade_state from print messages
            if isinstance(payload, dict) and "print" in payload:
                print_data = payload.get("print", {})
                if "upgrade_state" in print_data:
                    with self._lock:
                        self._upgrade_state.update(print_data["upgrade_state"])
                    self._state_event.set()
                    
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
    
    def send_upgrade_command(self, payload: dict, version: str) -> bool:
        """Send firmware upgrade command."""
        if not self.connected:
            logger.error("Cannot send upgrade command: not connected")
            return False
        
        topic = f"device/{self.printer.serial}/request"
        
        logger.info(f"Sending upgrade command to {topic}")
        logger.info(f"Payload: {json.dumps(payload, indent=2)}")
        
        console.print(f"\n[bold]{t('sending_command')}[/bold]")
        console.print(f"  {t('version')}: [cyan]{version}[/cyan]")
        
        try:
            result = self.client.publish(topic, json.dumps(payload))
            logger.info(f"Publish result: rc={result.rc}")
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info("Upgrade command sent successfully")
                console.print(f"[green]{t('command_sent')}[/green]")
                console.print(f"[yellow]{t('check_printer')}[/yellow]")
                console.print(f"[yellow]{t('update_time')}[/yellow]")
                
                # Wait briefly for reply
                time.sleep(2)
                with self._lock:
                    if self._upgrade_reply:
                        console.print()
                        console.print(Panel(
                            json.dumps(self._upgrade_reply, ensure_ascii=False, indent=2),
                            title="Printer reply",
                            border_style="cyan"
                        ))
                
                console.print()
                console.print(Panel(
                    f"[bold red]{t('warning_text')}[/bold red]",
                    title=t("warning_title"),
                    border_style="red"
                ))
                return True
            else:
                logger.error(f"Publish failed with rc={result.rc}")
        except Exception as e:
            logger.error(f"Error sending upgrade command: {e}", exc_info=True)
            console.print(f"[red]Error: {e}[/red]")
        return False
    
    def monitor_upgrade(self, timeout: float = 300.0):
        """Monitor upgrade progress."""
        console.print(f"\n[dim]{t('monitoring')}[/dim]")
        
        last_state = ""
        start = time.time()
        
        try:
            while (time.time() - start) < timeout:
                if self._state_event.wait(timeout=5):
                    self._state_event.clear()
                    
                    with self._lock:
                        state = self._upgrade_state.copy()
                    
                    state_json = json.dumps(state, ensure_ascii=False, indent=2)
                    if state_json != last_state:
                        last_state = state_json
                        console.print(Panel(
                            state_json,
                            title="upgrade_state",
                            border_style="cyan"
                        ))
                        
                        # Check for terminal states
                        status = state.get("status", "")
                        if status in ("UPGRADE_SUCCESS", "IDLE") and state.get("progress") == "100":
                            console.print("[green]✓ Update completed successfully![/green]")
                            break
                        elif status == "UPGRADE_FAIL":
                            console.print("[red]✗ Update failed![/red]")
                            break
        except KeyboardInterrupt:
            console.print("\n[dim]Monitoring stopped.[/dim]")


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
    table.add_column(t("target_version"), style="yellow")
    
    models = list(FIRMWARE_PAYLOADS.keys())
    for i, model_key in enumerate(models, 1):
        model = FIRMWARE_PAYLOADS[model_key]
        table.add_row(str(i), model["name"], model["version"])
    
    console.print(table)
    
    choice = Prompt.ask(t("select_model"), default="1")
    
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(models):
            return models[idx]
    except ValueError:
        pass
    
    return "A1"


# ============================================================================
# MAIN
# ============================================================================

def main():
    """Main application entry point."""
    global LANG
    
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
    model_key = select_model()
    logger.info(f"User selected model: {model_key}")
    
    firmware_data = FIRMWARE_PAYLOADS[model_key]
    
    # Step 4: Confirm
    console.print(f"\n[bold cyan]{t('step4_title')}[/bold cyan]")
    
    table = Table(title=t("update_summary"))
    table.add_column(t("param"), style="cyan")
    table.add_column(t("value"), style="green")
    table.add_row("IP", ip)
    table.add_row("Serial", serial)
    table.add_row("Model", firmware_data["name"])
    table.add_row(t("target_version"), firmware_data["version"])
    
    console.print(table)
    
    console.print()
    console.print(Panel(
        f"[bold yellow]{t('warning_text')}[/bold yellow]",
        title=t("warning_title"),
        border_style="yellow"
    ))
    
    if not Confirm.ask(f"\n[bold yellow]{t('proceed_update')}[/bold yellow]"):
        console.print(f"[dim]{t('cancelled')}[/dim]")
        return
    
    # Step 5: Update
    console.print(f"\n[bold cyan]{t('step5_title')}[/bold cyan]")
    
    printer = BambuPrinter(
        name="Bambu Printer",
        ip=ip,
        serial=serial,
        model=model_key,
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
        if updater.send_upgrade_command(firmware_data["payload"], firmware_data["version"]):
            # Offer to monitor
            if Confirm.ask(f"\n{t('monitor_prompt')}", default=True):
                updater.monitor_upgrade()
    finally:
        updater.disconnect()
    
    console.print(f"\n[bold]{t('done')}[/bold]")
    show_log_info()


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Bambu Lab Firmware Updater for Chinese region-locked printers"
    )
    parser.add_argument("--ip", help="Printer IP address")
    parser.add_argument("--serial", help="Printer serial number")
    parser.add_argument("--model", choices=list(FIRMWARE_PAYLOADS.keys()), help="Printer model")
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
        
        firmware_data = FIRMWARE_PAYLOADS[args.model]
        
        console.print(f"\n[cyan]Direct update mode[/cyan]")
        console.print(f"  Model: {firmware_data['name']}")
        console.print(f"  Version: {firmware_data['version']}")
        
        printer = BambuPrinter(
            name="CLI",
            ip=args.ip,
            serial=args.serial,
            model=args.model,
            access_code=args.code
        )
        
        if not args.yes:
            if not Confirm.ask(t("proceed_update")):
                return
        
        updater = MQTTUpdater(printer)
        if updater.connect():
            try:
                updater.send_upgrade_command(firmware_data["payload"], firmware_data["version"])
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
