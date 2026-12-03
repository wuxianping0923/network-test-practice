# Python 网络自动化测试

在 Windows 上向指定 IPv4 地址发送 ICMP 探测，统计丢包率和平均往返延迟。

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