# Python 网络自动化测试

在 Windows 上向指定 IPv4 地址发送 ICMP 探测，统计丢包率和平均往返延迟。

## 2026-12-14 双位置 Wi-Fi 实测

在 A、B 两处交替测试 6 轮，600 次探测全部收到网关回复。平均往返时延为 **6.125 ms**，合并 P95 为 **14 ms**。按每轮丢包率不高于 1%、P95 不高于 20 ms 判定，6 轮中有 5 轮通过。

A1 的 P95 达到 26 ms。回到 A 点复测时，A2 和 A3 分别为 7 ms 和 8 ms。三组对照中两处的延迟高低顺序发生变化，尚不能判定哪个位置更稳定。

[查看六轮实验报告](EXPERIMENT.md) · [查看 600 条脱敏样本](wifi-samples.csv)

## 运行环境

Windows、Python 3.10 或以上版本、Windows PowerShell。无需安装第三方 Python 包。

## 如何运行

```powershell
python netcheck.py
python netcheck.py --target 127.0.0.1 --count 6
```

默认测试本机地址 `127.0.0.1`，共探测 4 次。

## 文件说明

- `netcheck.py` 负责探测和统计。
- `report.py` 负责生成 HTML 报告。
- `network.log` 追加保存历次探测记录。
- `report.html` 用浏览器打开，显示最近一次的测试结果。

## Wi-Fi 对照实验

运行 `python wifi_experiment.py`，输入网关与实验编号，按提示移动后按回车。使用相同网关和编号可续测，使用新编号可重新开始。汇总结果在 `runs/` 下对应实验目录的 `EXPERIMENT.md` 中。

### 单轮测试

在 PowerShell 中运行 `ipconfig`，从正在使用的 Wi-Fi 适配器读取 IPv4 默认网关，把下面的示例地址替换成该网关。

```powershell
python netcheck.py --target 192.168.1.1 --count 100 --label A1 --max-loss 1 --max-p95 20
```

每次带标签的运行都会在 `runs/` 下创建独立目录，保存逐次日志、HTML 报告和机器可读的 `result.json`。同一标签可重复使用。判定通过返回 0，超限或全部丢包返回 1，采集异常返回 2。完整实验结果包含样本数、回包数、阈值、实测值和判定。

丢包率以总探测次数为分母。P95 使用成功回包的 RTT 排序后取第 ⌈0.95 × 回包数⌉ 项。阈值相等时通过，全部超时时 P95 为空。1% 与 20 ms 是可调整的实验阈值。

固定同一台电脑、网关和频段，在近距位置 A 与隔墙位置 B 交替执行 A1、B1、A2、B2、A3、B3，每轮 100 次。记录距离、遮挡和后台负载，再比较每轮丢包率与 P95。回环地址适合验证工具，网关探测用于观测局域网路径。

```powershell
python -m unittest discover -v
python analyze_run.py network.log --max-loss 1 --max-p95 20
```
