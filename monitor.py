"""Read-only Jetson metrics. Expose through a local SSH tunnel only."""
import json
import re
import sys
import os
import shutil
import socket
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def cpu():
    values = list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
    return sum(values), sum(values[3:5])


def sensor(pattern, divisor):
    values = []
    for path in Path("/sys").glob(pattern):
        try:
            # A sleeping Jetson thermal zone can return EAGAIN (None).
            raw = path.read_bytes()
            if raw:
                values.append(int(raw) / divisor)
        except (OSError, ValueError):
            pass
    return round(max(values), 1) if values else None


def online(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.25):
            return True
    except OSError:
        return False


def tailscale(*args):
    try:
        output = subprocess.check_output(["/usr/bin/tailscale", *args, "--json"],
                                         timeout=1, stderr=subprocess.DEVNULL)
        return json.loads(output) or {}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def remote_url(host, config):
    endpoint = host + ":443"
    handler = config.get("Web", {}).get(endpoint, {}).get("Handlers", {}).get("/", {})
    if (host.endswith(".ts.net") and config.get("TCP", {}).get("443", {}).get("HTTPS")
            and not (config.get("AllowFunnel") or {}).get(endpoint)
            and handler.get("Proxy", "").rstrip("/") == "http://127.0.0.1:8096"):
        return "https://" + host
    return ""


def volume():
    mount = Path(os.environ.get("MEDIA_MOUNT", "/"))
    uuid = os.environ.get("MEDIA_UUID")
    try:
        if (uuid and mount.is_absolute() and mount != Path("/") and mount.is_mount()
                and mount.stat().st_dev != Path("/").stat().st_dev
                and (mount / "home-control/.home-control-volume").read_text().strip() == uuid):
            disk = shutil.disk_usage(mount)
            return disk.total, disk.free
    except OSError:
        pass
    return 0, 0


def snapshot():
    total, free = volume()
    start, idle = cpu()
    time.sleep(0.25)
    end, idle_end = cpu()
    mem = {line.split(":")[0]: int(line.split()[1])
           for line in Path("/proc/meminfo").read_text().splitlines()}
    services = {name: online(port) for name, port in
                [("Jellyfin", 8096), ("qBittorrent", 8080), ("Seerr", 5055),
                 ("Radarr", 7878), ("Sonarr", 8989), ("Prowlarr", 9696)]}
    ts = tailscale("status")
    connected = ts.get("BackendState") == "Running"
    host = (ts.get("Self") or {}).get("DNSName", "").rstrip(".")
    remote = remote_url(host, tailscale("serve", "status")) if connected and services["Jellyfin"] else ""
    gpu = sensor("class/devfreq/*gpu*/device/load", 10)
    if gpu is None:
        gpu = sensor("devices/platform/*gpu*/load", 10)
    return dict(version=1, cpu=100 * (1 - (idle_end - idle) / max(1, end - start)),
                memory=100 * (1 - mem["MemAvailable"] / mem["MemTotal"]),
                uptime=float(Path("/proc/uptime").read_text().split()[0]),
                temp=sensor("class/thermal/thermal_zone*/temp", 1000), gpu=gpu,
                total=total, free=free, services=services, connected=connected, remote=remote)


class Handler(BaseHTTPRequestHandler):
    def log_request(self, code="-", size="-"):
        if isinstance(code, int) and (code >= 400 or os.getenv("HC_LOG_REQUESTS") == "1"):
            value = getattr(self, "headers", {}).get("X-Request-ID", "")
            print(json.dumps(dict(service="monitor", status=code,
                                  request_id=value if re.fullmatch("[a-f0-9]{24}", value) else None)),
                  file=sys.stderr, flush=True)

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/status" or self.headers.get("Host") != "127.0.0.1:8765":
            self.send_error(404)
            return
        try:
            body = json.dumps(snapshot()).encode()
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            self.send_error(503)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
