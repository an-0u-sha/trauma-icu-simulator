"""One-parameter-at-a-time sensitivity: python -m experiments.sweep"""
from icu.data import setup
from icu.engine import completed, run, total_mortality
from icu.scoring import write_csv

BASE = dict(lam0=3.9, beds=16, nurses=12, doctors=3, vents=8, monitors=8, theta=60.0,
            triage="wait")
GRID = dict(beds=[8, 10, 12, 14, 16, 20, 24],
            nurses=[2, 4, 6, 8, 10, 12, 14, 16, 18, 20],
            lam0=[2.0, 3.0, 3.9, 5.0, 6.0, 7.0],
            theta=[40.0, 50.0, 60.0, 70.0, 80.0],
            triage=["wait", "sev", "util"],
            k_queue=[1.0, 2.0, 4.0, 6.0, 8.0],
            k_staff=[0.5, 1.0, 2.0, 4.0],
            half_life=[1.0, 3.0, 7.0],
            d_readm=[10.0, 20.0, 40.0])
# a second, staffing-limited base, where nurses and k_staff have an effect
TIGHT = {**BASE, "beds": 24, "lam0": 6.0, "nurses": 6}
TIGHT_GRID = dict(nurses=[2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 24], k_staff=[0.5, 1.0, 2.0, 4.0])


def row(param, value, seed, M):
    return dict(param=param, value=value, seed=seed, deaths_bed=M["deaths"],
                deaths_queue=M["q_deaths"], deaths_total=M["deaths"] + M["q_deaths"],
                mort_pct=round(total_mortality(M), 2), los_d=round(M["los"] / completed(M) / 3, 2),
                adm=M["adm"], disch=M["disch"], readm=M["readm"], held=M["held"],
                qhours=M["qhours"], occ=round(M["bedblocks"] / 1080, 1),
                deficit=round(M["deficit"] / max(M["bedblocks"], 1), 2),
                cost_pp=round(M["cost"] / completed(M)))


if __name__ == "__main__":
    args, patients, results, _ = setup(__doc__)
    rows = [row(name + tag, v, s, run(patients, seed=s, **{**base, name: v}))
            for base, grid, tag in ((BASE, GRID, ""), (TIGHT, TIGHT_GRID, "_tight"))
            for name, values in grid.items() for v in values for s in range(args.seeds or 5)]
    write_csv(results / "sweep_oat.csv", rows)
