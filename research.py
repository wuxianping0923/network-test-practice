"""Exact conditional tail for the longest run of above-limit probes."""
from math import comb
from itertools import groupby
from review import ROOT, metrics, read_samples
from novelty import features, score_round
import csv
import json


def run_tail(n, hits, length):
    # A binary sequence has n-hits+1 gaps around its zeros. Inclusion-exclusion
    # counts assignments where at least one gap contains >= length ones.
    if not 0 <= hits <= n or length < 0:
        raise ValueError("invalid run parameters")
    if length == 0:
        return 1.0
    gaps = n - hits + 1
    total = sum((-1)**(i+1) * comb(gaps, i) * comb(n-i*length, n-hits)
                for i in range(1, min(gaps, hits//length)+1))
    return total / comb(n, hits)


def episodes(values, limit):
    result = []
    for high, items in groupby(enumerate(values, 1), key=lambda x: x[1] > limit):
        if high:
            block = list(items)
            result.append([block[0][0], block[-1][0]])
    return result


def holm(ps):
    order = sorted(range(len(ps)), key=ps.__getitem__)
    result = [0.] * len(ps)
    last = 0.
    for rank, index in enumerate(order):
        last = max(last, min(1., ps[index]*(len(ps)-rank)))
        result[index] = last
    return result


def compare(groups, limit=20):
    rows = []
    for label, values in groups.items():
        if not values or any(v is None or v < 0 for v in values):
            raise ValueError("需要连续完整的成功回包，缺失值不能填零")
        blocks = episodes(values, limit)
        hits = sum(v > limit for v in values)
        longest = max((b-a+1 for a,b in blocks), default=0)
        rows.append(dict(label=label, **metrics(values), hits=hits, longest=longest,
                         blocks=blocks, p=run_tail(len(values), hits, longest)))
    for row, adjusted in zip(rows, holm([r['p'] for r in rows])):
        row['adjusted'] = adjusted
    return rows

def load_data():
    groups = read_samples(ROOT/'wifi-samples.csv')
    radio = {label: [] for label in ('R1','R2','R3')}
    with (ROOT/'field300.csv').open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            batch = radio[row['round']]
            t = int(row['offset_ms'])
            if (int(row['probe']) != len(batch)+1 or row['status'] != 'Success'
                    or (t <= batch[-1][0] if batch else t != 0)):
                raise ValueError('现场数据序号、时间或状态错误')
            batch.append([t,int(float(row['rssi_dbm'])),int(row['rtt_ms'])])
    if any(len(batch)!=100 for batch in radio.values()):
        raise ValueError('现场数据不完整')
    groups.update({k:[v[2] for v in batch] for k,batch in radio.items()})
    return groups,radio


def study():
    groups,radio = load_data()
    ref = [v for k,values in groups.items() if k not in radio for v in features(values).values()]
    model = {k:score_round(groups[k],ref) for k in radio}
    return dict(groups=groups,radio=radio,model=model,
                results={limit:compare(groups,limit) for limit in [20,50,100,150]})

def main():
    import hashlib
    # The narrative contains specific observations. Don't mix it with other data.
    for name, expected in [
        ('wifi-samples.csv','7480592388edf68dc6b470b1bb3c67de95b7afef8971e0f66a6630a9b95408f7'),
        ('field300.csv','157e497e987c8ae57e7cfd2f92712e3f42e9131f1357e23e7c4589b404f4a2fd')]:
        if hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()!=expected:
            raise ValueError('答辩页与样本版本不匹配，请用 compare 单独分析新数据')
    data = study()
    text = json.dumps(data,allow_nan=False)
    (ROOT/'research.json').write_text(text,encoding='utf8')
    template = (ROOT/'research.tmpl').read_text(encoding='utf8')
    (ROOT/'research.html').write_text(template.replace('__DATA__',text),encoding='utf8')


if __name__ == '__main__':
    main()
