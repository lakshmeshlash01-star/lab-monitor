"""
Lab Monitoring Agent
---------------------
Runs ON each lab machine. Collects OS info, hardware info, installed
software, and the current logged-in user, then reports it to the
central backend.

Setup:
  1. pip install psutil requests
  2. Edit agent_config.json with this machine's unique system_number,
     the backend URL, and the shared agent API key.
  3. Run manually (python agent.py) or schedule it:
       - Windows: Task Scheduler, run every login / every N hours
       - Linux: a cron job or a systemd timer

Only run this on machines you own/administer, with users informed
that login + software data is being collected (see your lab's AUP).
"""
import json
import platform
import socket
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import psutil
import requests

CONFIG_PATH = Path(__file__).parent / "agent_config.json"


def load_config():
    with open(CONFIG_PATH) as f:
        return json.load(f)


def get_mac_address():
    mac = uuid.getnode()
    return ":".join(f"{(mac >> ele) & 0xff:02x}" for ele in range(40, -1, -8))


def get_basic_info():
    return {
        "hostname": socket.gethostname(),
        "os_name": platform.system(),
        "os_version": f"{platform.release()} ({platform.version()})",
        "cpu": platform.processor() or platform.machine(),
        "ram": f"{round(psutil.virtual_memory().total / (1024**3), 1)} GB",
        "disk": f"{round(psutil.disk_usage('/').total / (1024**3), 1)} GB",
        "ip_address": socket.gethostbyname(socket.gethostname()),
        "mac_address": get_mac_address(),
    }


def get_current_user():
    """Returns the first active console/session user and their login time (UTC ISO string)."""
    users = psutil.users()
    if not users:
        return None, None
    u = users[0]
    login_dt = datetime.fromtimestamp(u.started, tz=timezone.utc)
    return u.name, login_dt.strftime("%Y-%m-%d %H:%M:%S")


def get_installed_software_windows():
    """Reads installed programs from the Windows registry (works without admin rights)."""
    import winreg
    software = []
    uninstall_paths = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, path in uninstall_paths:
        try:
            key = winreg.OpenKey(hive, path)
        except FileNotFoundError:
            continue
        for i in range(winreg.QueryInfoKey(key)[0]):
            try:
                subkey_name = winreg.EnumKey(key, i)
                subkey = winreg.OpenKey(key, subkey_name)
                name = winreg.QueryValueEx(subkey, "DisplayName")[0]
                try:
                    version = winreg.QueryValueEx(subkey, "DisplayVersion")[0]
                except FileNotFoundError:
                    version = None
                try:
                    publisher = winreg.QueryValueEx(subkey, "Publisher")[0]
                except FileNotFoundError:
                    publisher = None
                try:
                    install_date = winreg.QueryValueEx(subkey, "InstallDate")[0]
                except FileNotFoundError:
                    install_date = None
                software.append({
                    "name": name, "version": version,
                    "publisher": publisher, "install_date": install_date
                })
            except (FileNotFoundError, OSError):
                continue
    return software


def get_installed_software_linux():
    software = []
    try:
        # Debian/Ubuntu
        out = subprocess.check_output(
            ["dpkg-query", "-W", "-f=${Package}\t${Version}\t${Maintainer}\n"],
            text=True, stderr=subprocess.DEVNULL
        )
        for line in out.strip().split("\n"):
            parts = line.split("\t")
            if len(parts) == 3:
                software.append({
                    "name": parts[0], "version": parts[1],
                    "publisher": parts[2], "install_date": None
                })
        return software
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass

    try:
        # RHEL/Fedora/CentOS
        out = subprocess.check_output(
            ["rpm", "-qa", "--qf", "%{NAME}\t%{VERSION}\t%{VENDOR}\n"],
            text=True, stderr=subprocess.DEVNULL
        )
        for line in out.strip().split("\n"):
            parts = line.split("\t")
            if len(parts) == 3:
                software.append({
                    "name": parts[0], "version": parts[1],
                    "publisher": parts[2], "install_date": None
                })
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    return software


def get_installed_software():
    system = platform.system()
    if system == "Windows":
        return get_installed_software_windows()
    elif system == "Linux":
        return get_installed_software_linux()
    else:
        return []


def main():
    config = load_config()

    payload = get_basic_info()
    payload["system_number"] = config["system_number"]
    payload["location"] = config.get("location", "")
    payload["software"] = get_installed_software()

    username, login_time = get_current_user()
    payload["current_user"] = username
    payload["login_time"] = login_time

    headers = {"X-Agent-Key": config["agent_api_key"], "Content-Type": "application/json"}
    url = config["backend_url"].rstrip("/") + "/api/report"

    resp = requests.post(url, json=payload, headers=headers, timeout=15)
    if resp.status_code == 200:
        print(f"[OK] Reported data for {config['system_number']}")
    else:
        print(f"[ERROR] {resp.status_code}: {resp.text}", file=sys.stderr)


if __name__ == "__main__":
    main()
