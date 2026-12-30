"""Offline per-round novelty scoring with a leave-one-round-out reference."""
from math import ceil
from functools import lru_cache

K = 10
MIN_REFERENCE = 100


def features(values):
    # A timeout breaks adjacency. Never bridge two rounds or a missing reply.
    return {index: (current, max(0, current - previous))
            for index, (previous, current) in enumerate(zip(values, values[1:]), 2)
            if previous is not None and current is not None}


def score_round(values, reference):
    points = features(values)
    result = dict(reference=len(reference), eligible=len(points), cutoff=None, events=[])
    if len(reference) < MIN_REFERENCE:
        return result

    @lru_cache(maxsize=None)
    def distances(point):
        rtt, rise = point
        return sorted(abs(rtt - x) + abs(rise - y) for x, y in reference)

    # The extra zero-distance neighbor is the training point itself.
    calibration = sorted(distances(point)[K] for point in reference)
    cutoff = calibration[ceil(0.99 * len(calibration)) - 1]
    result["cutoff"] = cutoff
    for index, point in points.items():
        score = distances(point)[K - 1]
        if score > cutoff:
            result["events"].append(dict(probe=index, rtt=point[0], rise=point[1], score=score))
    return result


def analyze(groups):
    points = {label: list(features(values).values()) for label, values in groups.items()}
    results = {}
    for label, values in groups.items():
        reference = [p for other, items in points.items() if other != label for p in items]
        results[label] = score_round(values, reference)
    return results
