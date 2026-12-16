import argparse
import os
import subprocess
import json
import logging
import math
import re
import tempfile
from datetime import datetime
from analyze_run import evaluate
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
    parser.add_argument("--label", help="experiment location or round, e.g. A1")
    parser.add_argument("--max-loss", type=float, help="maximum loss percentage for a labeled run")
    parser.add_argument("--max-p95", type=float, help="maximum P95 RTT in ms for a labeled run")
    args = parser.parse_args()
    if args.label is None and (args.max_loss is not None or args.max_p95 is not None):
        parser.error("supply --label to enable experiment mode")
    if args.label is not None and not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", args.label):
        parser.error("--label accepts 1 to 40 letters, digits, underscores or hyphens")
    max_loss = 1.0 if args.max_loss is None else args.max_loss
    max_p95 = 20.0 if args.max_p95 is None else args.max_p95
    if not 0 <= max_loss <= 100 or not math.isfinite(max_p95) or max_p95 < 0:
        parser.error("invalid experiment thresholds")

    if args.count < 1:
        parser.error("--count must be at least 1")
    output = Path(__file__).resolve().parent
    if args.label:
        runs = output / "runs"
        runs.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        output = Path(tempfile.mkdtemp(prefix=f"{stamp}-{args.label}-", dir=runs))
        print(f"Experiment directory: {output}")
    log_path = output / "network.log"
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
    report_path = output / "report.html"
    assessment = ""
    exit_code = 0
    if args.label:
        _, count, loss, p95, passed = evaluate(log_path.read_text(encoding="utf-8"), max_loss, max_p95)
        verdict = "PASS" if passed else "FAIL"
        result = dict(label=args.label, target=str(args.target), probes=count, received=received,
                      loss_percent=loss, p95_ms=p95, max_loss_percent=max_loss,
                      max_p95_ms=max_p95, verdict=verdict)
        latency = "N/A" if p95 is None else f"{p95} ms"
        assessment = f"{args.label} | {verdict} | loss {loss:.2f}% (limit {max_loss}%) | P95 {latency} (limit {max_p95} ms)"
        print(assessment)
        exit_code = 0 if passed else 1
    write_report(report_path, args.target, samples, loss_rate, average_text, assessment)
    if args.label:
        (output / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Report: {report_path}")
    return exit_code

if __name__ == "__main__":
    raise SystemExit(main())