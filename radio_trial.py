"""Pair Windows WLAN snapshots with ICMP replies to the local wireless gateway."""
import argparse
import csv
import json
import locale
import re
import socket
import subprocess
import tempfile
import time
from datetime import datetime
from ipaddress import IPv4Address
from pathlib import Path

from netcheck import probe_once
from radio_report import render_radio
from review import metrics, MISSING

GATEWAY = """
$ErrorActionPreference = 'Stop'
foreach ($adapter in [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()) {
    if ($adapter.OperationalStatus -eq 'Up' -and $adapter.NetworkInterfaceType -eq 'Wireless80211') {
        $properties = $adapter.GetIPProperties()
        foreach ($g in $properties.GatewayAddresses) {
            if ($g.Address.AddressFamily -eq 'InterNetwork') {
                foreach ($u in $properties.UnicastAddresses) {
                    if ($u.Address.AddressFamily -eq 'InterNetwork') {
                        Write-Output ($g.Address.ToString() + ' ' + $u.Address.ToString())
                    }
                }
            }
        }
    }
}
"""


def gateway():
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", GATEWAY],
                            capture_output=True, timeout=12, check=True)
    pairs = {tuple(line.split()) for line in result.stdout.decode("ascii").splitlines() if line.strip()}
    if len(pairs) != 1:
        raise ValueError("需要唯一的 WLAN IPv4 网关和本机地址")
    target, address = pairs.pop()
    return str(IPv4Address(target)), address


def parse_radio(text):
    fields = {}
    for line in text.splitlines():
        key, sep, value = line.replace("：", ":").partition(":")
        if sep:
            key = key.strip().lower().replace(" ", "")
            if key in ("state", "状态") and key in fields:
                raise ValueError("检测到多个无线接口，无法唯一匹配")
            fields[key] = value.strip()

    def field(*names):
        return next((fields[k] for k in names if k in fields), "")

    def number(*names):
        raw = field(*names).replace(",", ".")
        match = re.match(r"(-?\d+(?:\.\d+)?)", raw)
        return float(match[1]) if match else None

    bssid = field("bssid", "apbssid", "接入点bssid")
    rssi = number("rssi", "rssi(dbm)", "rssi（dbm）")
    channel = number("channel", "信道", "频道")
    band = field("band", "频带", "波段", "频段")
    radio = field("radiotype", "无线电类型", "无线类型")
    if rssi is None or not -127 < rssi < 0 or not channel or not bssid:
        raise ValueError("缺少 RSSI、信道或接入点标识，请检查 WLAN 连接与系统定位权限")
    return bssid, dict(rssi_dbm=rssi, channel=channel, band=band, radio=radio,
                       rx_mbps=number("receiverate(mbps)", "接收速率(mbps)", "接收速率（mbps）"),
                       tx_mbps=number("transmitrate(mbps)", "传输速率(mbps)", "传输速率（mbps）"))


def snapshot():
    raw = subprocess.run(["netsh.exe", "wlan", "show", "interfaces"],
                         capture_output=True, check=True, timeout=10).stdout
    try:
        return parse_radio(raw.decode("utf-8"))
    except UnicodeDecodeError:
        return parse_radio(raw.decode(locale.getpreferredencoding(False), errors="replace"))


def collect(count):
    target, address = gateway()
    rows = []
    aps = {}
    for index in range(1, count + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
            route.connect((target, 9))
            if route.getsockname()[0] != address:
                raise ValueError("网关路由变化，停止采样")
        ap, radio = snapshot()
        measured = datetime.now().astimezone().isoformat(timespec="milliseconds")
        start = time.monotonic()
        reply = probe_once(target)
        elapsed = round(1000 * (time.monotonic() - start))
        if reply["status"] not in MISSING | {"Success"}:
            raise ValueError("探测执行异常")
        rows.append(dict(probe=index, sampled_at=measured, ap=aps.setdefault(ap, len(aps)+1),
                         **radio, **reply, pair_elapsed_ms=elapsed))
    if gateway() != (target, address):
        raise ValueError("采样期间网关发生变化")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=20)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    try:
        rows = collect(args.count)
        runs = Path(__file__).resolve().parent / "runs"
        runs.mkdir(exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix="radio-", dir=runs))
        with (folder / "radio.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        stats = metrics([r["rtt_ms"] for r in rows])
        stats.update(count=len(rows), aps=len({r["ap"] for r in rows}),
                     channels=sorted({r["channel"] for r in rows}),
                     rssi_range_dbm=[min(r["rssi_dbm"] for r in rows), max(r["rssi_dbm"] for r in rows)])
        summary = json.dumps(stats, indent=2)
        (folder / "summary.json").write_text(summary, encoding="utf-8")
        (folder / "radio.html").write_text(render_radio(rows), encoding="utf-8")
        print(folder, summary)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.exit(2, f"ERROR: {error}\n")


if __name__ == "__main__":
    main()
