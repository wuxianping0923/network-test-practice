"""Evaluate the most recent netcheck run. Exit 0=PASS, 1=FAIL, 2=ERROR."""
import argparse
import math
import re
import sys
from pathlib import Path


def evaluate(text, max_loss, max_p95):
    if not 0 <= max_loss <= 100 or not math.isfinite(max_p95) or max_p95 < 0:
        raise ValueError("invalid thresholds")
    starts = list(re.finditer(r"^.*? INFO start target=(\S+) count=(\d+)$", text, re.M))
    if not starts:
        raise ValueError("no run found")
    start = starts[-1]
    target, count = start.group(1), int(start.group(2))
    lines = text[start.end():].strip().splitlines()
    if not count or len(lines) != count + 1:
        raise ValueError("latest run incomplete or log format unexpected")
    rtts = []
    for index, line in enumerate(lines[:-1], 1):
        match = re.fullmatch(r".*? (INFO|WARNING) probe=(\d+) status=(\w+)(?: rtt_ms=(\d+))?", line)
        if not match or int(match[2]) != index:
            raise ValueError(f"invalid probe record at {index}")
        level, _, status, value = match.groups()
        if level == "INFO" and status == "Success" and value is not None:
            rtts.append(int(value))
        elif level != "WARNING" or value is not None or status not in {
            "TimedOut", "DestinationHostUnreachable", "DestinationNetworkUnreachable"
        }:
            raise ValueError(f"unexpected probe result at {index}")
    if f" INFO summary received={len(rtts)}/{count} " not in lines[-1]:
        raise ValueError("missing or inconsistent summary")
    loss = 100 * (count - len(rtts)) / count
    p95 = sorted(rtts)[math.ceil(0.95 * len(rtts)) - 1] if rtts else None
    passed = loss <= max_loss and p95 is not None and p95 <= max_p95
    return target, count, loss, p95, passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--max-loss", type=float, required=True, help="maximum loss in percent")
    parser.add_argument("--max-p95", type=float, required=True, help="maximum P95 RTT in ms")
    args = parser.parse_args()
    try:
        target, count, loss, p95, passed = evaluate(
            args.log.read_text(encoding="utf-8"), args.max_loss, args.max_p95
        )
    except (ValueError, OSError) as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    latency = "N/A" if p95 is None else f"{p95} ms"
    print("PASS" if passed else "FAIL", f"target={target} probes={count} "
          f"loss={loss:.2f}% (limit {args.max_loss:g}%) P95={latency} (limit {args.max_p95:g} ms)")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
