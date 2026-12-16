from html import escape


def write_report(path, target, samples, loss_rate, average_text, assessment=""):
    scale_ms = max(
        [1] + [s["rtt_ms"] for s in samples if s["status"] == "Success"]
    )
    rows = []

    for number, sample in enumerate(samples, start=1):
        status = escape(sample["status"])
        if sample["status"] == "Success":
            rtt = sample["rtt_ms"]
            chart = f'<meter min="0" max="{scale_ms}" value="{rtt}"></meter> {rtt} ms'
        else:
            chart = "—"

        rows.append(f"<tr><td>{number}</td><td>{status}</td><td>{chart}</td></tr>")

    assessment_html = f"<p>{escape(assessment)}</p>" if assessment else ""
    table_rows = "\n".join(rows)
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>网络测试报告</title>
<style>
  body {{ font: 16px system-ui, sans-serif; max-width: 720px; margin: 32px auto; padding: 0 16px; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ border-bottom: 1px solid #ddd; padding: 8px; text-align: left; }}
  meter {{ width: min(22vw, 180px); vertical-align: middle; }}
</style>
</head>
<body>
<h1>网络测试报告</h1>
<p>目标 {escape(str(target))} · 丢包率 {loss_rate:.1f}% · 平均延迟 {escape(average_text)}</p>
{assessment_html}
<table>
<thead><tr><th>序号</th><th>探测状态</th><th>往返延迟</th></tr></thead>
<tbody>{table_rows}</tbody>
</table>
</body>
</html>
"""
    path.write_text(html, encoding="utf-8")