"""Gap of every policy to the best fixed roster: python -m experiments.compare [file.csv]"""
import sys

from icu.config import RESULTS
from icu.scoring import NAMES, OBJECTIVES, gaps, mean_and_worst3, read_csv

if __name__ == "__main__":
    rows = read_csv(sys.argv[1] if len(sys.argv) > 1 else RESULTS / "rl_comparison.csv")
    print("Gap to the best fixed roster, % (lower is better)\n")
    print(f"{'objective':12}" + "".join(f"{n:>11}" for n in NAMES.values()))
    for objective in OBJECTIVES:
        stats = [mean_and_worst3(gaps(rows, p, objective)) for p in NAMES]
        for i, label in enumerate(("mean", "worst 3")):
            print(f"{objective + ' ' + label:12}" + "".join(f"{s[i]:+11.1f}" for s in stats))
