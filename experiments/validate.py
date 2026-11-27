"""Unconstrained runs must reproduce the cohort: python -m experiments.validate"""
import statistics as st

from icu.data import setup
from icu.engine import completed, run

UNLIMITED = 10**6

if __name__ == "__main__":
    args, patients, _, _ = setup(__doc__)
    runs = [run(patients, beds=UNLIMITED, nurses=UNLIMITED, doctors=UNLIMITED,
                vents=UNLIMITED, monitors=UNLIMITED, seed=s) for s in range(args.seeds or 10)]
    checks = [
        ("In-ICU mortality %", [100 * M["deaths"] / completed(M) for M in runs], 7.4),
        ("Mean length of stay d", [M["los"] / completed(M) / 3 for M in runs], 3.8),
        ("Readmission %", [100 * (M["readm"] + M["readm_x"]) / max(M["disch"], 1) for M in runs], 6.7),
        ("Excess readmissions", [M["readm_x"] for M in runs], 0.0)]
    print(f"{'quantity':24}{'simulated':>10}{'95% CI':>18}{'measured':>10}")
    for name, values, target in checks:
        mean = st.mean(values)
        half = 1.96 * st.stdev(values) / len(values) ** 0.5 if len(values) > 1 else 0.0
        print(f"{name:24}{mean:10.2f}{f'{mean - half:.2f} to {mean + half:.2f}':>18}{target:10.2f}")
