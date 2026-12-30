"""Build a portable interactive report from a six-round Wi-Fi experiment."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean, median
from tempfile import NamedTemporaryFile

from analyze_run import evaluate
from novelty import analyze

ROOT = Path(__file__).resolve().parent
LABELS = ("A1", "B1", "A2", "B2", "A3", "B3")
MISSING = {"TimedOut", "DestinationHostUnreachable", "DestinationNetworkUnreachable"}


def read_samples(path):
    groups = {label: [] for label in LABELS}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["round", "probe", "status", "rtt_ms"]:
            raise ValueError("需要 round,probe,status,rtt_ms 四列")
        for row in reader:
            label = row["round"]
            if label not in groups or row["probe"] != str(len(groups[label]) + 1):
                raise ValueError(f"第 {reader.line_num} 行轮次或序号异常")
            status, value = row["status"], row["rtt_ms"]
            if status == "Success" and value and value.isdecimal():
                groups[label].append(int(value))
            elif status in MISSING and value == "":
                groups[label].append(None)
            else:
                raise ValueError(f"第 {reader.line_num} 行状态与时延不一致")
    if any(len(group) != 100 for group in groups.values()):
        raise ValueError("每轮需要 100 个连续样本，共 6 轮")
    return groups


def from_archive(folder):
    groups = {}
    targets = set()
    for label in LABELS:
        row = json.loads((folder / f"{label}.json").read_text(encoding="utf-8"))
        source = (folder.parent / row["source"]).resolve()
        if source.parent != folder.parent.resolve():
            raise ValueError("实验来源目录无效")
        log = (source / "network.log").read_text(encoding="utf-8")
        target, count, loss, p95, _ = evaluate(log, 1, 20)
        targets.add(target)
        if (row["label"], row["target"], row["probes"], row["loss_percent"], row["p95_ms"]) != (
            label, target, 100, loss, p95
        ) or count != 100:
            raise ValueError(f"{label} 的日志与归档不一致")
        lines = log.splitlines()[-101:-1]
        groups[label] = [int(line.split("rtt_ms=")[1]) if "rtt_ms=" in line else None for line in lines]
    if len(targets) != 1:
        raise ValueError("六轮目标地址不一致")
    return groups


def metrics(values):
    valid = sorted(x for x in values if x is not None)
    return {
        "loss": 100 * (len(values) - len(valid)) / len(values),
        "avg": mean(valid) if valid else None,
        "median": median(valid) if valid else None,
        "p95": valid[math.ceil(len(valid) * .95) - 1] if valid else None,
        "peak": max(valid, default=None),
    }


def build(groups, output):
    data = {label: dict(metrics(values), values=values) for label, values in groups.items()}
    data["novelty"] = analyze(groups)
    data["total"] = metrics([v for values in groups.values() for v in values])
    template = (ROOT / "review.html.tmpl").read_text(encoding="utf-8")
    page = template.replace("__DATA__", json.dumps(data, allow_nan=False))
    with NamedTemporaryFile("w", dir=output.parent, encoding="utf-8", delete=False) as stream:
        stream.write(page)
    Path(stream.name).replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=ROOT / "wifi-samples.csv")
    args = parser.parse_args()
    try:
        if args.source.is_dir():
            groups = from_archive(args.source)
            output = args.source / "review.html"
        else:
            groups = read_samples(args.source)
            output = args.source.with_suffix(".review.html")
        build(groups, output)
        print(output)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"ERROR {error}\\n")
