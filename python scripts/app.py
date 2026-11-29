#!/usr/bin/env python3
"""Lightweight host-health dashboard for Homarr."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import subprocess
from urllib.parse import urlencode
from urllib.request import urlopen

from config import NETDATA_URL, DASHBOARD_HOST, DASHBOARD_PORT, DISKS, TEMP_CHARTS, STORAGE


def netdata_temperature(chart):
    try:
        query = urlencode({"chart": chart, "after": -60, "points": 1})
        url = f"{NETDATA_URL.rstrip('/')}/api/v1/data?{query}"
        with urlopen(url, timeout=3) as response:
            data = json.loads(response.read())
        return round(float(data["data"][-1][1]), 1)
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None


def smart_data(device):
    try:
        output = subprocess.check_output(
            ["smartctl", "-A", "-H", "-i", device],
            stderr=subprocess.STDOUT,
            text=True,
            timeout=5,
        )

        health = "UNKNOWN"
        if "PASSED" in output:
            health = "PASSED"
        elif "FAILED" in output:
            health = "FAILED"

        temperature = None
        errors = {}

        for line in output.splitlines():
            fields = line.split()
            if len(fields) < 10:
                continue

            attribute = fields[1]
            raw_value = " ".join(fields[9:])

            if attribute in (
                "Temperature_Celsius",
                "Airflow_Temperature_Cel",
                "Temperature_Internal",
            ):
                numbers = re.findall(r"\d+", raw_value)
                if numbers:
                    value = int(numbers[0])
                    if attribute == "Temperature_Celsius":
                        temperature = value
                    elif temperature is None:
                        temperature = value

            if attribute in (
                "Reallocated_Sector_Ct",
                "Current_Pending_Sector",
                "Offline_Uncorrectable",
            ):
                numbers = re.findall(r"\d+", raw_value)
                if numbers:
                    errors[attribute] = int(numbers[0])

        return {"health": health, "temperature": temperature, "errors": errors}

    except (subprocess.SubprocessError, OSError):
        # Keep implementation details out of the public API response.
        return {"health": "UNKNOWN", "temperature": None, "errors": {}}


def storage_data(path):
    try:
        output = subprocess.check_output(["df", "-P", "-B1", path], text=True)
        values = output.strip().splitlines()[-1].split()

        total, used, available = map(int, values[1:4])
        percent = int(values[4].replace("%", ""))

        return {
            "total": round(total / 1024**3, 1),
            "used": round(used / 1024**3, 1),
            "available": round(available / 1024**3, 1),
            "percent": percent,
        }
    except (subprocess.SubprocessError, OSError, ValueError, IndexError):
        return None


def collect_health():
    return {
        "temperatures": {
            name: netdata_temperature(chart)
            for name, chart in TEMP_CHARTS.items()
        },
        "disks": {
            name: smart_data(device)
            for name, device in DISKS.items()
        },
        "storage": {
            name: storage_data(path)
            for name, path in STORAGE.items()
        },
    }


HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Host Health Dashboard</title>
<style>
*{box-sizing:border-box}
body{margin:0;padding:16px;background:#111827;color:#f3f4f6;font-family:Arial,sans-serif}
h1{font-size:20px;margin:0 0 16px;color:#60a5fa}
h2{font-size:14px;color:#9ca3af;margin:0 0 12px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}
.card{background:#1f2937;border:1px solid #374151;border-radius:12px;padding:16px}
.value{font-size:30px;font-weight:bold;margin:8px 0}
.good{color:#34d399}.warn{color:#fbbf24}.bad{color:#f87171}
.small{color:#9ca3af;font-size:12px}
.bar{height:10px;background:#374151;border-radius:10px;overflow:hidden;margin:10px 0}
.fill{height:100%;border-radius:10px;background:#34d399}
.updated{color:#9ca3af;font-size:11px;margin-top:14px}
section{margin-bottom:16px}
</style>
</head>
<body>
<h1>HOST HEALTH</h1>
<section><h2>HARDWARE TEMPERATURES</h2><div class="grid" id="temps"></div></section>
<section><h2>DISK HEALTH</h2><div class="grid" id="disks"></div></section>
<section><h2>STORAGE</h2><div class="grid" id="storage"></div></section>
<div class="updated" id="updated">Loading...</div>
<script>
function classForTemperature(value, warning, critical) {
    if (value === null || value === undefined) return "small";
    if (value >= critical) return "bad";
    if (value >= warning) return "warn";
    return "good";
}
function classForStorage(percent) {
    if (percent >= 90) return "bad";
    if (percent >= 80) return "warn";
    return "good";
}
function makeCard(title) {
    const card = document.createElement("div");
    card.className = "card";
    const heading = document.createElement("h2");
    heading.textContent = title;
    card.appendChild(heading);
    return card;
}
function makeValue(text, className) {
    const value = document.createElement("div");
    value.className = "value " + className;
    value.textContent = text;
    return value;
}
async function refresh() {
    try {
        const response = await fetch("/api/health");
        if (!response.ok) throw new Error("HTTP " + response.status);
        const data = await response.json();

        const temps = document.getElementById("temps");
        temps.replaceChildren();
        for (const [name, value] of Object.entries(data.temperatures)) {
            const warning = name.toLowerCase().includes("gpu") ? 80 : 75;
            const card = makeCard(name);
            card.appendChild(makeValue(value !== null ? value + " °C" : "N/A",
                classForTemperature(value, warning, 90)));
            temps.appendChild(card);
        }

        const disks = document.getElementById("disks");
        disks.replaceChildren();
        for (const [name, disk] of Object.entries(data.disks)) {
            const temperature = disk.temperature;
            const health = disk.health;
            const isHdd = name.toLowerCase().includes("hdd");
            const healthClass = health === "PASSED" ? "good" :
                health === "FAILED" ? "bad" : "warn";
            const card = makeCard(name);
            card.appendChild(makeValue(temperature !== null ? temperature + " °C" : "N/A",
                classForTemperature(temperature, isHdd ? 45 : 50, isHdd ? 50 : 60)));
            const healthText = document.createElement("div");
            healthText.className = healthClass;
            healthText.textContent = "SMART: " + health;
            card.appendChild(healthText);
            disks.appendChild(card);
        }

        const storage = document.getElementById("storage");
        storage.replaceChildren();
        for (const [name, item] of Object.entries(data.storage)) {
            if (!item) continue;
            const card = makeCard(name);
            card.appendChild(makeValue(item.percent + "%", classForStorage(item.percent)));

            const bar = document.createElement("div");
            bar.className = "bar";
            const fill = document.createElement("div");
            fill.className = "fill";
            fill.style.width = Math.min(100, Math.max(0, item.percent)) + "%";
            bar.appendChild(fill);
            card.appendChild(bar);

            const details = document.createElement("div");
            details.className = "small";
            details.textContent = item.used + " GB used / " + item.available + " GB free";
            card.appendChild(details);
            storage.appendChild(card);
        }

        document.getElementById("updated").textContent =
            "Last update: " + new Date().toLocaleTimeString();
    } catch (error) {
        document.getElementById("updated").textContent =
            "Error loading health data.";
        console.error(error);
    }
}
refresh();
setInterval(refresh, 10000);
</script>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/health":
            payload = json.dumps(collect_health()).encode()
            content_type = "application/json; charset=utf-8"
        elif self.path == "/" or self.path == "/index.html":
            payload = HTML.encode()
            content_type = "text/html; charset=utf-8"
        else:
            payload = b"Not found"
            content_type = "text/plain; charset=utf-8"
            self.send_response(404)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} - {fmt % args}")


if __name__ == "__main__":
    print(f"Dashboard listening on {DASHBOARD_HOST}:{DASHBOARD_PORT}")
    ThreadingHTTPServer((DASHBOARD_HOST, DASHBOARD_PORT), Handler).serve_forever()
