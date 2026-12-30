"""在 netcheck.py 旁运行。按位置提示采样，支持中断后继续。"""
import json
import subprocess
import sys
from ipaddress import IPv4Address
from pathlib import Path
from statistics import median
from review import build, from_archive

ROOT = Path(__file__).resolve().parent
LABELS = ["A1", "B1", "A2", "B2", "A3", "B3"]


def summarize(rows):
    lines = ["# Wi-Fi 网关对照实验", "",
             "每轮 100 次，丢包率上限 1%，P95 上限 20 ms。", "",
             "|轮次|回包数|丢包率|P95 (ms)|判定|", "|---|---:|---:|---:|---|"]
    for row in rows:
        p95 = row["p95_ms"] if row["p95_ms"] is not None else "缺失"
        lines.append(f'|{row["label"]}|{row["received"]}|{row["loss_percent"]:.1f}%|{p95}|{row["verdict"]}|')
    for location in "AB":
        group = [r for r in rows if r["label"].startswith(location)]
        if len(group) == 3:
            losses = [r["loss_percent"] for r in group]
            latency = [r["p95_ms"] for r in group]
            value = "有轮次无回包，暂不汇总" if None in latency else f"{median(latency)} ms"
            lines.extend(["", f"{location} 点三轮丢包率中位数 {median(losses):.1f}%，各轮 P95 中位数 {value}。"])
    return "\n".join(lines) + "\n"


def main():
    if not (ROOT / "netcheck.py").is_file():
        sys.exit("请把此脚本放在 netcheck.py 旁边。")
    gateway = str(IPv4Address(input("输入当前 Wi-Fi 的 IPv4 默认网关：").strip()))
    session = input("输入实验编号（首次填 1，续测填相同编号，新实验换编号）：").strip()
    if not session.isdecimal() or len(session) > 8:
        sys.exit("实验编号请填 1 至 8 位数字。")
    runs = ROOT / "runs"
    folder = runs / f"experiment-{session}-{gateway}"
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for label in LABELS:
        record = folder / f"{label}.json"
        if not record.exists():
            place = "近距位置 A" if label[0] == "A" else "隔墙位置 B"
            input(f"{label}：请到{place}，确认 Wi-Fi 连接稳定后按回车。")
            pattern = f"*-{label}-*/result.json"
            before = set(runs.glob(pattern))
            run = subprocess.run([sys.executable, str(ROOT / "netcheck.py"), "--target", gateway,
                                  "--count", "100", "--label", label, "--max-loss", "1", "--max-p95", "20"])
            new = set(runs.glob(pattern)) - before
            if run.returncode not in (0, 1) or len(new) != 1:
                sys.exit("本轮没有唯一完整结果，请检查日志后用相同编号续测。")
            path = new.pop()
            row = json.loads(path.read_text(encoding="utf-8"))
            if row["target"] != gateway or row["probes"] != 100 or row["label"] != label:
                sys.exit("本轮参数不符，请检查是否同时启动了其他实验。")
            row["source"] = path.parent.name
            temp = record.with_suffix(".tmp")
            temp.write_text(json.dumps(row, indent=2), encoding="utf-8")
            temp.replace(record)
        rows.append(json.loads(record.read_text(encoding="utf-8")))
        report = folder / "EXPERIMENT.md"
        report.write_text(summarize(rows), encoding="utf-8")
        print(f"已汇总 {len(rows)}/6 轮，报告保存在 {report}")
        if rows[-1]["received"] == 0 and len(rows) < 6:
            print("本轮零回包，请先确认网关地址及 ICMP 响应情况。可按 Ctrl+C 暂停。")


    review = folder / "review.html"
    build(from_archive(folder), review)
    print(f"交互复盘已生成 {review}")


if __name__ == "__main__":
    main()
