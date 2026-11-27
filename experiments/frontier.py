"""Cost against mortality over beds x nurses: python -m experiments.frontier"""
from statistics import mean

from icu.data import setup
from icu.engine import completed, run, total_mortality
from icu.scoring import write_csv

BEDS = [8, 10, 12, 14, 16, 18, 20, 24, 28]
NURSES = [2, 4, 6, 8, 10, 12, 16, 20]


def configuration(patients, beds, nurses, seeds):
    runs = [run(patients, lam0=3.9, beds=beds, nurses=nurses, doctors=3,
                vents=max(4, beds // 2), monitors=max(4, beds // 2), seed=s)
            for s in range(seeds)]
    return dict(beds=beds, nurses=nurses,
                mort_pct=round(mean(total_mortality(M) for M in runs), 2),
                cost_per_day=round(mean(M["cost"] / 1080 * 3 for M in runs)),
                los_d=round(mean(M["los"] / completed(M) / 3 for M in runs), 2),
                held=round(mean(M["held"] for M in runs)),
                q_deaths=round(mean(M["q_deaths"] for M in runs)))


if __name__ == "__main__":
    args, patients, results, _ = setup(__doc__)
    write_csv(results / "frontier.csv",
              [configuration(patients, b, n, args.seeds or 5) for b in BEDS for n in NURSES])
