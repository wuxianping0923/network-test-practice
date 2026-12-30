# 科研答辩版 V5.0

打开 research.html 演示，defense.pdf 为静态备份。演示无需联网。
在项目目录运行 python -B research.py 复建 research.json 和 research.html，再运行 python -B -m unittest discover -v 验证。
研究页绑定归档样本版本，防止替换数据后沿用旧结论。旧版 README.md 和 EXPERIMENT.md 描述前期实验。

## 数据与方法

wifi-samples.csv 为历史六轮。field300.csv 为这次三轮独立于历史数据的新采集，按 radio_trial.py --count 100 连续执行三次，未人为施加网络负载。offset_ms 为每轮首个无线快照起的相对毫秒数，ap 为轮内匿名编号。此前 radio-samples.csv 的 20 次预试不纳入分析。每轮是一次时间序列，不能将 300 次观测解释成 300 个独立实验。统计模块 compare 接受轮次到 RTT 列表的映射，要求无缺失回包，缺失会中止分析。

固定 n 个位置与 h 个超限，令 L 为最长连续超限长度。若超限位置等可能，未超限样本形成 g=n-h+1 个空隙。对至少一个空隙长度达到实测 l 的事件，按容斥计算 P(L≥l) = Σ (-1)^(j+1) C(g,j) C(n-jl,n-h) / C(n,h)，j 从 1 至 min(g, floor(h/l))。l=0 时概率为 1。test_research.py 穷举长度 1 至 9 的二元序列核对公式。同一阈值下九轮进行 Holm 校正。连续性分析为看到数据后提出的探索性问题，不能作为事先注册的验证性试验。

模型沿用 novelty.py 参数，以历史六轮为唯一参照，不用 R1–R3 重新拟合。研究页的阈值按钮只改变第 4 页，模型对照固定使用 20 ms。旧报告的留一轮复核与本次冻结历史参照为不同实验。

## 手工核验
用表格打开 field300.csv，筛选 R2，统计 rtt_ms 大于 20 的记录 共 46 个。恢复原始顺序后核对第 15 至 21 次连续超限。将本轮时延副本升序排列，第 95 项为 198 ms。保留原表顺序用于连续性分析。
