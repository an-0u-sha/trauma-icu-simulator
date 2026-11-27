"""Do beds still matter more than nurses if k_staff is wrong? python -m experiments.kappa"""
from statistics import mean

from icu.data import setup
from icu.engine import run, total_mortality
from icu.scoring import write_csv

K_STAFF = [0.5, 1.0, 2.0, 4.0, 8.0]
SWEEPS = {"beds": [8, 12, 16, 20, 24], "nurses": [2, 6, 12, 20]}


def point(patients, k_staff, sweep, value, seeds):
    cfg = {"beds": 16, "nurses": 12, sweep: value}
    runs = [run(patients, lam0=3.9, doctors=3, vents=max(4, cfg["beds"] // 2),
                monitors=max(4, cfg["beds"] // 2), k_staff=k_staff, seed=s, **cfg)
            for s in range(seeds)]
    return dict(k_staff=k_staff, sweep=sweep, value=value,
                mort_pct=round(mean(map(total_mortality, runs)), 2),
                deaths_bed=round(mean(M["deaths"] for M in runs)),
                deaths_queue=round(mean(M["q_deaths"] for M in runs)),
                held=round(mean(M["held"] for M in runs)))


if __name__ == "__main__":
    args, patients, results, _ = setup(__doc__)
    write_csv(results / "sens_kstaff.csv",
              [point(patients, k, sweep, v, args.seeds or 5)
               for k in K_STAFF for sweep, values in SWEEPS.items() for v in values])
