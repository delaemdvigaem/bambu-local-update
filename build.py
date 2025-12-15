#!/usr/bin/env python3
"""
Build script for Bambu Lab Firmware Updater.
Creates standalone executables for Windows, Linux, and macOS.
"""

import os
import sys
import platform
import subprocess
import shutil

def get_platform_name():
    """Get platform-specific name for the output file."""
    system = platform.system().lower()
    machine = platform.machine().lower()
    
    if system == "windows":
        return "windows-x64" if "64" in machine or machine == "amd64" else "windows-x86"
    elif system == "darwin":
        return "macos-arm64" if machine == "arm64" else "macos-x64"
    else:  # Linux
        return "linux-arm64" if machine == "aarch64" else "linux-x64"

def build():
    """Build the executable using PyInstaller."""
    
    # Check if PyInstaller is installed
    try:
        import PyInstaller
    except ImportError:
        print("PyInstaller not found. Installing...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)
    
    platform_name = get_platform_name()
    output_name = f"bambu-updater-{platform_name}"
    
    # Add .exe extension on Windows
    if platform.system().lower() == "windows":
        output_name += ".exe"
    
    print(f"\n🔨 Building {output_name}...\n")
    
    # PyInstaller command
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",                    # Single executable
        "--console",                    # Console application
        "--clean",                      # Clean cache
        "--name", output_name.replace(".exe", ""),
        "--add-data", f"requirements.txt{os.pathsep}.",  # Include for reference
        "bambu_updater.py"
    ]
    
    # Run PyInstaller
    result = subprocess.run(cmd, cwd=os.path.dirname(os.path.abspath(__file__)))
    
    if result.returncode == 0:
        dist_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")
        print(f"\n✅ Build successful!")
        print(f"📦 Executable location: {dist_path}/{output_name}")
        
        # Create releases directory
        releases_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "releases")
        os.makedirs(releases_dir, exist_ok=True)
        
        # Copy to releases
        src = os.path.join(dist_path, output_name)
        dst = os.path.join(releases_dir, output_name)
        if os.path.exists(src):
            shutil.copy2(src, dst)
            print(f"📁 Copied to: {dst}")
    else:
        print("\n❌ Build failed!")
        sys.exit(1)

if __name__ == "__main__":
    build()

