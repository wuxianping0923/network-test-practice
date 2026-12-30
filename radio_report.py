"""Generate an offline radio link report from paired observations."""
import csv
from html import escape
from pathlib import Path
from statistics import mean

from review import metrics


def render_radio(rows):
    def texts(key):
        return " / ".join(sorted({escape(str(row[key] or "未知")) for row in rows}))

    levels = [float(row["rssi_dbm"]) for row in rows]
    latencies = [int(row["rtt_ms"]) if row["status"] == "Success" else None for row in rows]
    stats = metrics(latencies)
    mean_text = "无回包" if stats["avg"] is None else f'{stats["avg"]:.2f} ms'
    p95 = "缺失" if stats["p95"] is None else f'{stats["p95"]} ms'
    scale = max(10, stats["peak"] or 0)
    signal = f"{min(levels):g} 至 {max(levels):g} dBm"
    if min(levels) == max(levels):
        conclusion = "所有 RSSI 读数相同，信号强度没有可供比较的变化。需在不同位置重复采样，再分析时延与信号的关系。"
    else:
        conclusion = "RSSI 出现变化。比较时需同时核对信道、接入点和负载，避免将时延变化直接归因于信号。"
    cells = []
    for i, (row, level, rtt) in enumerate(zip(rows, levels, latencies), 1):
        delay = escape(row["status"]) if rtt is None else f'<meter max="{scale}" value="{rtt}"></meter> {rtt} ms'
        cells.append(f'<tr><td>{i}</td><td>{level:g}</td><td>{float(row["channel"]):g}</td>'
                     f'<td>{int(row["ap"])}</td><td>{delay}</td></tr>')
    elapsed = mean(float(row["pair_elapsed_ms"]) for row in rows)
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1"><title>无线链路配对实测</title>
    <style>body{{font:16px/1.65 'Microsoft YaHei',sans-serif;color:#153249;max-width:890px;margin:30px auto;padding:0 16px}}
    h1{{font-size:clamp(23px,4vw,34px)}} aside{{padding:18px;background:#10324a;color:white;border-radius:10px}}
    table{{width:100%;border-collapse:collapse;text-align:left}}th,td{{padding:5px;border-bottom:1px solid #dbe5eb}}
    meter{{width:min(28vw,240px)}}strong{{color:#006e68}}small{{display:block;margin:14px 0}}</style>
    <strong>无线通信工程实践　/　链路与网关联合观测</strong><h1>信号强度与往返时延如何变化？</h1>
    <aside>{texts("radio")}　·　{texts("band")}　·　{len(rows)} 组配对记录　·　RSSI {signal}<br>
    平均 RTT {mean_text}　·　P95 {p95}　·　未回包 {stats["loss"]:.1f}%</aside>
    <p>{conclusion}</p><small>接收 / 发送协商速率（Mbps）分别为 {texts("rx_mbps")} 和 {texts("tx_mbps")}。
    协商速率描述无线链路的连接参数，实际吞吐量需要独立传输测试。</small>
    <table><thead><tr><th>序号</th><th>RSSI (dBm)</th><th>信道</th><th>AP 编号</th><th>网关 RTT</th></tr></thead>
    <tbody>{''.join(cells)}</tbody></table><small>每组先读系统无线快照，再启动网关探测，平均等待 {elapsed:.0f} ms 获得结果，含进程启动开销。
    两项读数存在时间差，系统无线指标也可能有刷新延迟。AP 编号仅在本轮内有效。</small></html>"""


if __name__ == "__main__":
    path = Path(__file__).with_name("radio-samples.csv")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        path.with_suffix(".html").write_text(render_radio(list(csv.DictReader(stream))), encoding="utf-8")
