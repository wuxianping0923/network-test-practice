import argparse
import os
import subprocess
import json
import logging
from pathlib import Path
from report import write_report
from ipaddress import IPv4Address


def probe_once(target):
    script = """
$ErrorActionPreference = 'Stop'
$address = [System.Net.IPAddress]::Parse($env:NETCHECK_TARGET)
$ping = [System.Net.NetworkInformation.Ping]::new()
try {
    $reply = $ping.Send($address, 1000)
    $rtt = $null
if ($reply.Status.ToString() -eq 'Success') {
    $rtt = $reply.RoundtripTime
}
@{
    status = $reply.Status.ToString()
    rtt_ms = $rtt
} | ConvertTo-Json -Compress
} finally {
    $ping.Dispose()
}
"""

    env = os.environ.copy()
    env["NETCHECK_TARGET"] = str(target)

    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        env=env,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
        check=True,
    )
    return json.loads(result.stdout)
def main():
    parser = argparse.ArgumentParser(description="Measure ICMP latency and loss")
    parser.add_argument("--target", type=IPv4Address, default="127.0.0.1")
    parser.add_argument("--count", type=int, default=4)
    args = parser.parse_args()

    if args.count < 1:
        parser.error("--count must be at least 1")
    log_path = Path(__file__).with_name("network.log")
    logging.basicConfig(
        filename=log_path,
        filemode="a",
        encoding="utf-8",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logging.info("start target=%s count=%d", args.target, args.count)
    samples = []
    rtts = []
    no_reply_statuses = {
        "TimedOut",
        "DestinationHostUnreachable",
        "DestinationNetworkUnreachable",
    }

    print(f"Target: {args.target}")
    for number in range(1, args.count + 1):
        try:
            sample = probe_once(args.target)
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            logging.exception("probe=%d execution failed", number)
            parser.exit(2, f"Probe #{number} failed: {error}\n")
        samples.append(sample)
        status = sample["status"]
        status = sample["status"]
        if status == "Success":
            rtt = sample["rtt_ms"]
            rtts.append(rtt)
            print(f"#{number}: {rtt} ms")
            logging.info("probe=%d status=%s rtt_ms=%d", number, status, rtt)
        elif status in no_reply_statuses:
            print(f"#{number}: {status}")
            logging.warning("probe=%d status=%s", number, status)
        else:
            logging.error("probe=%d unexpected status=%s", number, status)
            parser.exit(2, f"Probe #{number} failed: {status}\n")
    received = len(rtts)
    loss_rate = (args.count - received) / args.count * 100
    average_text = f"{sum(rtts) / received:.1f} ms" if rtts else "N/A"

    print(f"Replies: {received}/{args.count}")
    print(f"Loss: {loss_rate:.1f}%")
    print(f"Average RTT: {average_text}")

    logging.info(
        "summary received=%d/%d loss=%.1f%% avg_rtt=%s",
        received, args.count, loss_rate, average_text,
    )
    print(f"Log: {log_path}")
    report_path = Path(__file__).with_name("report.html")
    write_report(report_path, args.target, samples, loss_rate, average_text)
    print(f"Report: {report_path}")
if __name__ == "__main__":
    main()