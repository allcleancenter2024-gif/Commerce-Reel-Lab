"""Reproducible synthetic CER benchmark; no provider or release-gate claims."""

import json
import platform
import statistics
import time

from commerce_core.quality import edit_distance


def baseline(reference, observed):
    previous = list(range(len(observed) + 1))
    for i, expected in enumerate(reference, 1):
        row = [i]
        for j, actual in enumerate(observed, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j - 1] + (expected != actual)))
        previous = row
    return previous[-1]


def measure(function, reference, observed):
    timings = []
    for _ in range(5):
        start = time.perf_counter()
        distance = function(reference, observed)
        timings.append((time.perf_counter() - start) * 1000)
    return distance, statistics.median(timings)


def main():
    cases = {
        "identical": ("가나다라" * 100, "가나다라" * 100),
        "single_middle_edit": ("가" * 200 + "나" + "다" * 199, "가" * 200 + "라" + "다" * 199),
        "unrelated": ("가" * 400, "나" * 400),
        "asymmetric": ("가" * 400, "나" * 10),
    }
    results = []
    for name, (reference, observed) in cases.items():
        expected, before = measure(baseline, reference, observed)
        actual, after = measure(edit_distance, reference, observed)
        assert actual == expected
        results.append(
            {
                "case": name,
                "distance": actual,
                "baseline_median_ms": round(before, 6),
                "optimized_median_ms": round(after, 6),
                "speedup": round(before / after, 2),
            }
        )
    print(
        json.dumps(
            {
                "kind": "synthetic_microbenchmark",
                "python": platform.python_version(),
                "repeats": 5,
                "results": results,
                "note": "Local wall-clock medians; not end-to-end render or provider performance.",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
