"""Aggregate plots of the cohort: python -m pipeline.figures"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from icu.config import BUILD, FIGURES
from icu.data import connect

BLOCKS, STAYS = f"'{BUILD}/blocks.parquet'", f"'{BUILD}/cohort_final.parquet'"
OUT = FIGURES / "cohort"


def save(name):
    plt.tight_layout()
    plt.savefig(OUT / f"{name}.png", dpi=150)
    plt.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    query = lambda sql: connect().execute(sql).df()

    d = query(f"SELECT L_s FROM {STAYS}")
    plt.hist(d.L_s, bins=80, range=(0, 30))
    plt.gca().set(xlabel="length of stay (days)", ylabel="stays",
                  title=f"Trauma ICU length of stay (n={len(d)}, mean {d.L_s.mean():.2f} d)")
    save("length_of_stay")

    d = query(f"SELECT shift, count(*) n FROM {STAYS} GROUP BY 1").set_index("shift").loc[["day", "eve", "night"]]
    plt.bar(d.index, d.n)
    plt.gca().set(ylabel="admissions", title="Admissions by shift")
    save("admissions_by_shift")

    d = query(f"SELECT n_chart, n_orders, n_labs FROM {BLOCKS} WHERE NOT partial_block")
    _, axes = plt.subplots(1, 3, figsize=(12, 3.4))
    for ax, column, label in zip(axes, d.columns, ("chart entries", "new orders", "lab results")):
        ax.hist(d[column], bins=60, range=(0, d[column].quantile(.98)))
        ax.set(xlabel=f"{label} per 8-h block", ylabel="blocks")
    save("workload")

    d = query(f"SELECT k, avg(vent) vent, avg(line) line FROM {BLOCKS} GROUP BY 1 HAVING count(*) > 50 ORDER BY 1")
    plt.plot(d.k, d.vent, label="ventilated")
    plt.plot(d.k, d.line, label="arterial line")
    plt.gca().set(xlabel="block since admission", ylabel="fraction of patients", title="Device use through the stay")
    plt.legend()
    save("device_use")

    d = query(f"SELECT k, count(*) FILTER (WHERE died_icu AND last_block) deaths FROM {BLOCKS} GROUP BY 1 ORDER BY 1")
    plt.bar(d.k[:45], d.deaths[:45], color="#c9342f")
    plt.gca().set(xlabel="block since admission", ylabel="deaths", title="Timing of ICU deaths")
    save("death_timing")

    d = query(f"SELECT gap_blocks FROM {STAYS} WHERE readmit_tsicu")
    plt.hist(d.gap_blocks, bins=40, range=(0, 40))
    plt.gca().set(xlabel="8-h blocks until return", ylabel="patients",
                  title=f"Readmission delay (n={len(d)}, median {d.gap_blocks.median():.0f} blocks)")
    save("readmission_delay")


if __name__ == "__main__":
    main()
