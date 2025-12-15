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
import asyncio
import threading
from dataclasses import dataclass, field
from typing import Optional

import aiohttp
from bs4 import BeautifulSoup
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.live import Live
from zeroconf import ServiceBrowser, ServiceListener, Zeroconf
import paho.mqtt.client as mqtt

console = Console()

# Bambu Lab printer models mapping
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
    """Represents a discovered Bambu Lab printer."""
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


class PrinterScanner(ServiceListener):
    """Scans the network for Bambu Lab printers using mDNS."""
    
    def __init__(self):
        self.printers: list[BambuPrinter] = []
        self._lock = threading.Lock()
    
    def update_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        pass
    
    def remove_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        pass
    
    def add_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        info = zc.get_service_info(type_, name)
        if info:
            addresses = info.parsed_addresses()
            if addresses:
                ip = addresses[0]
                printer_name = name.replace("._bambu._tcp.local.", "").replace(type_.replace("_tcp.local.", ""), "").strip("._")
                
                # Try to extract serial from name
                serial = ""
                if "Bambu" in printer_name or "BL" in printer_name:
                    parts = printer_name.split()
                    if len(parts) > 1:
                        serial = parts[-1]
                
                with self._lock:
                    # Avoid duplicates
                    if not any(p.ip == ip for p in self.printers):
                        self.printers.append(BambuPrinter(
                            name=printer_name,
                            ip=ip,
                            serial=serial
                        ))


def scan_network_mdns(timeout: float = 5.0) -> list[BambuPrinter]:
    """Scan network for Bambu Lab printers using mDNS."""
    zeroconf = Zeroconf()
    listener = PrinterScanner()
    
    # Bambu Lab uses these service types
    service_types = [
        "_bambu._tcp.local.",
        "_bambulab._tcp.local.", 
        "_http._tcp.local.",
    ]
    
    browsers = []
    for service_type in service_types:
        try:
            browser = ServiceBrowser(zeroconf, service_type, listener)
            browsers.append(browser)
        except Exception:
            pass
    
    time.sleep(timeout)
    zeroconf.close()
    
    return listener.printers


def scan_network_ports(subnet: str = None, timeout: float = 0.5) -> list[BambuPrinter]:
    """Scan network for Bambu Lab printers by checking port 8883."""
    printers = []
    
    if subnet is None:
        # Try to detect local subnet
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            subnet = ".".join(local_ip.split(".")[:-1])
        except Exception:
            subnet = "192.168.1"
    
    def check_host(ip: str) -> Optional[BambuPrinter]:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex((ip, 8883))
            sock.close()
            if result == 0:
                return BambuPrinter(name=f"Bambu Printer", ip=ip)
        except Exception:
            pass
        return None
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task(f"[cyan]Scanning {subnet}.0/24...", total=254)
        
        threads = []
        results = []
        
        for i in range(1, 255):
            ip = f"{subnet}.{i}"
            t = threading.Thread(target=lambda ip=ip: results.append(check_host(ip)))
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
            progress.advance(task)
    
    printers = [r for r in results if r is not None]
    return printers


async def fetch_firmware_url(session: aiohttp.ClientSession, url: str) -> Optional[str]:
    """Fetch firmware download URL from Bambu Lab website."""
    try:
        async with session.get(url) as response:
            text = await response.text()
            soup = BeautifulSoup(text, 'html.parser')
            
            # Try multiple selectors for offline firmware link
            selectors = [
                'a[href*="offline"]',
                'a:contains("Offline")',
                '.download-link',
                'a[href*=".zip"]',
            ]
            
            # Look for offline firmware URL in the page
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                if 'offline' in href.lower() and '.zip' in href.lower():
                    return href
            
            # Try the specific selector from original script
            selector = soup.select_one("#__next > div > div > div > div.portal-css-npiem8 > div.pageContent.MuiBox-root.portal-css-0 > div > div > div.portal-css-1v0qi56 > div.flex > div.detailContent > div > div > div.portal-css-kyyjle > div.top > div.versionContent > div > div.linkContent.pc > a:nth-child(2)")
            if selector:
                return selector.get("href")
                
    except Exception as e:
        console.print(f"[red]Error fetching {url}: {e}[/red]")
    return None


def parse_firmware_url(url: str) -> Optional[FirmwareInfo]:
    """Parse firmware URL to extract version and device info."""
    # Pattern: offline/{device_code}/{version}/{hash}/offline-{filename}.zip
    pattern = r"offline\/([\w-]+)\/([\d\.]+)\/([\w]+)\/offline-([\w\-\.]+)\.zip"
    match = re.search(pattern, url)
    
    if match:
        device_code, version, product_hash, filename = match.groups()
        
        # Build the OTA JSON URL
        ota_url = f"https://public-cdn.bblmw.com/upgrade/device/{device_code}/{version}/product/{product_hash}/{filename}.json.sig"
        
        return FirmwareInfo(
            model=device_code,
            version=version,
            url=ota_url,
            device_code=device_code
        )
    return None


async def fetch_all_firmwares() -> dict[str, FirmwareInfo]:
    """Fetch latest firmware info for all printer models."""
    firmwares = {}
    
    async with aiohttp.ClientSession() as session:
        for model, url in FIRMWARE_PAGES.items():
            console.print(f"  [dim]Checking {model}...[/dim]")
            firmware_url = await fetch_firmware_url(session, url)
            
            if firmware_url:
                info = parse_firmware_url(firmware_url)
                if info:
                    firmwares[model] = info
                    console.print(f"  [green]✓[/green] {model}: v{info.version}")
                else:
                    console.print(f"  [yellow]⚠[/yellow] {model}: Could not parse URL")
            else:
                console.print(f"  [red]✗[/red] {model}: Not found")
    
    return firmwares


class MQTTUpdater:
    """Handles MQTT connection and firmware update commands."""
    
    def __init__(self, printer: BambuPrinter):
        self.printer = printer
        self.client = mqtt.Client(protocol=mqtt.MQTTv311)
        self.connected = False
        self.messages = []
        self._setup_client()
    
    def _setup_client(self):
        """Setup MQTT client with SSL and callbacks."""
        self.client.username_pw_set("bblp", self.printer.access_code)
        
        # SSL context - disable certificate verification for local connection
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE
        self.client.tls_set_context(ssl_context)
        self.client.tls_insecure_set(True)
        
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect
    
    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.connected = True
            console.print("[green]✓ Connected to printer![/green]")
            # Subscribe to report topic
            topic = f"device/{self.printer.serial}/report"
            client.subscribe(topic)
            console.print(f"[dim]Subscribed to: {topic}[/dim]")
        else:
            error_messages = {
                1: "Incorrect protocol version",
                2: "Invalid client identifier", 
                3: "Server unavailable",
                4: "Bad username or password (check access code)",
                5: "Not authorized",
            }
            msg = error_messages.get(rc, f"Unknown error ({rc})")
            console.print(f"[red]✗ Connection failed: {msg}[/red]")
    
    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode())
            self.messages.append(payload)
            
            # Check for upgrade status
            if "print" in payload:
                print_info = payload.get("print", {})
                if "upgrade_state" in print_info:
                    state = print_info["upgrade_state"]
                    console.print(f"[cyan]Upgrade state: {state}[/cyan]")
        except Exception:
            pass
    
    def _on_disconnect(self, client, userdata, rc):
        self.connected = False
        if rc != 0:
            console.print("[yellow]Disconnected unexpectedly[/yellow]")
    
    def connect(self, timeout: float = 10.0) -> bool:
        """Connect to the printer."""
        try:
            console.print(f"[dim]Connecting to {self.printer.ip}:8883...[/dim]")
            self.client.connect(self.printer.ip, 8883, keepalive=60)
            self.client.loop_start()
            
            # Wait for connection
            start = time.time()
            while not self.connected and (time.time() - start) < timeout:
                time.sleep(0.1)
            
            return self.connected
        except Exception as e:
            console.print(f"[red]Connection error: {e}[/red]")
            return False
    
    def disconnect(self):
        """Disconnect from printer."""
        self.client.loop_stop()
        self.client.disconnect()
    
    def get_printer_info(self) -> Optional[dict]:
        """Request printer info via MQTT."""
        if not self.connected:
            return None
        
        topic = f"device/{self.printer.serial}/request"
        payload = {
            "pushing": {
                "sequence_id": "0",
                "command": "pushall"
            }
        }
        
        self.client.publish(topic, json.dumps(payload))
        time.sleep(2)  # Wait for response
        
        return self.messages[-1] if self.messages else None
    
    def send_upgrade_command(self, firmware: FirmwareInfo) -> bool:
        """Send firmware upgrade command."""
        if not self.connected:
            console.print("[red]Not connected to printer[/red]")
            return False
        
        topic = f"device/{self.printer.serial}/request"
        
        # Upgrade command
        payload = {
            "upgrade": {
                "sequence_id": "0",
                "command": "start",
                "src_id": 1,
                "url": firmware.url,
                "module": "ota",
                "version": firmware.version
            }
        }
        
        console.print(f"\n[bold]Sending upgrade command:[/bold]")
        console.print(f"  Version: [cyan]{firmware.version}[/cyan]")
        console.print(f"  URL: [dim]{firmware.url}[/dim]")
        
        try:
            result = self.client.publish(topic, json.dumps(payload))
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                console.print("[green]✓ Upgrade command sent successfully![/green]")
                console.print("[yellow]Check your printer screen for update progress.[/yellow]")
                return True
            else:
                console.print(f"[red]Failed to send command: {result.rc}[/red]")
                return False
        except Exception as e:
            console.print(f"[red]Error sending command: {e}[/red]")
            return False


def display_banner():
    """Display application banner."""
    banner = """
╔══════════════════════════════════════════════════════════╗
║        🖨️  Bambu Lab Firmware Updater  🖨️                ║
║     Cross-platform CLI tool for firmware updates         ║
╚══════════════════════════════════════════════════════════╝
    """
    console.print(Panel(banner, style="bold blue"))


def select_printer(printers: list[BambuPrinter]) -> Optional[BambuPrinter]:
    """Display printer selection menu."""
    if not printers:
        console.print("[yellow]No printers found![/yellow]")
        return None
    
    table = Table(title="Found Printers")
    table.add_column("#", style="cyan", justify="center")
    table.add_column("Name", style="green")
    table.add_column("IP Address", style="yellow")
    table.add_column("Serial", style="dim")
    
    for i, printer in enumerate(printers, 1):
        table.add_row(str(i), printer.name, printer.ip, printer.serial or "Unknown")
    
    console.print(table)
    
    choice = Prompt.ask(
        "\nSelect printer number (or 'm' for manual IP)",
        default="1"
    )
    
    if choice.lower() == 'm':
        ip = Prompt.ask("Enter printer IP address")
        return BambuPrinter(name="Manual", ip=ip)
    
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(printers):
            return printers[idx]
    except ValueError:
        pass
    
    console.print("[red]Invalid selection[/red]")
    return None


def select_model() -> str:
    """Display model selection menu."""
    table = Table(title="Printer Models")
    table.add_column("#", style="cyan", justify="center")
    table.add_column("Model", style="green")
    table.add_column("Device Code", style="dim")
    
    models = list(PRINTER_MODELS.keys())
    for i, model in enumerate(models, 1):
        info = PRINTER_MODELS[model]
        table.add_row(str(i), info["name"], info["code"])
    
    console.print(table)
    
    choice = Prompt.ask("Select your printer model", default="1")
    
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(models):
            return models[idx]
    except ValueError:
        pass
    
    return "X1"  # Default


def main():
    """Main application entry point."""
    display_banner()
    
    # Step 1: Scan for printers
    console.print("\n[bold cyan]Step 1: Scanning for printers...[/bold cyan]")
    
    scan_method = Prompt.ask(
        "Scan method",
        choices=["mdns", "port", "manual"],
        default="mdns"
    )
    
    printers = []
    if scan_method == "mdns":
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task("[cyan]Scanning network via mDNS...", total=None)
            printers = scan_network_mdns(timeout=5.0)
    elif scan_method == "port":
        subnet = Prompt.ask("Enter subnet (e.g., 192.168.1)", default="192.168.1")
        printers = scan_network_ports(subnet=subnet)
    else:
        ip = Prompt.ask("Enter printer IP address")
        printers = [BambuPrinter(name="Manual", ip=ip)]
    
    # Select printer
    printer = select_printer(printers)
    if not printer:
        console.print("[red]No printer selected. Exiting.[/red]")
        return
    
    # Step 2: Get printer details
    console.print(f"\n[bold cyan]Step 2: Configure printer details[/bold cyan]")
    
    if not printer.serial:
        printer.serial = Prompt.ask("Enter printer Serial Number (e.g., 01S00C123456789)")
    
    model = select_model()
    printer.model = model
    
    printer.access_code = Prompt.ask("Enter Access Code (8 digits)", password=True)
    
    # Step 3: Fetch firmware info
    console.print(f"\n[bold cyan]Step 3: Fetching latest firmware...[/bold cyan]")
    
    firmwares = asyncio.run(fetch_all_firmwares())
    
    if model not in firmwares:
        console.print(f"[red]Could not find firmware for {model}[/red]")
        
        # Allow manual URL entry
        if Confirm.ask("Would you like to enter firmware URL manually?"):
            url = Prompt.ask("Enter firmware JSON URL")
            version = Prompt.ask("Enter version (e.g., 01.05.02.00)")
            firmwares[model] = FirmwareInfo(
                model=model,
                version=version,
                url=url,
                device_code=PRINTER_MODELS[model]["code"]
            )
        else:
            return
    
    firmware = firmwares[model]
    
    # Step 4: Confirm and update
    console.print(f"\n[bold cyan]Step 4: Confirm update[/bold cyan]")
    
    table = Table(title="Update Summary")
    table.add_column("Parameter", style="cyan")
    table.add_column("Value", style="green")
    table.add_row("Printer IP", printer.ip)
    table.add_row("Serial Number", printer.serial)
    table.add_row("Model", PRINTER_MODELS[model]["name"])
    table.add_row("Firmware Version", firmware.version)
    table.add_row("Firmware URL", firmware.url[:60] + "..." if len(firmware.url) > 60 else firmware.url)
    
    console.print(table)
    
    if not Confirm.ask("\n[bold yellow]Proceed with firmware update?[/bold yellow]"):
        console.print("[dim]Update cancelled.[/dim]")
        return
    
    # Step 5: Connect and update
    console.print(f"\n[bold cyan]Step 5: Updating firmware...[/bold cyan]")
    
    updater = MQTTUpdater(printer)
    
    if not updater.connect():
        console.print("[red]Failed to connect to printer. Check:[/red]")
        console.print("  - Printer is on and connected to network")
        console.print("  - Access code is correct")
        console.print("  - LAN mode is enabled on printer")
        return
    
    try:
        # Send update command
        if updater.send_upgrade_command(firmware):
            console.print("\n[bold green]✓ Update initiated successfully![/bold green]")
            console.print("[yellow]The printer will download and install the firmware.[/yellow]")
            console.print("[yellow]This may take 10-30 minutes. Do not power off the printer.[/yellow]")
            
            # Monitor for a bit
            if Confirm.ask("Monitor update progress?", default=False):
                console.print("\n[dim]Monitoring... Press Ctrl+C to stop[/dim]")
                try:
                    while True:
                        time.sleep(5)
                        updater.get_printer_info()
                except KeyboardInterrupt:
                    console.print("\n[dim]Monitoring stopped.[/dim]")
    finally:
        updater.disconnect()
    
    console.print("\n[bold]Done! Check your printer for update status.[/bold]")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[dim]Cancelled by user.[/dim]")
        sys.exit(0)

