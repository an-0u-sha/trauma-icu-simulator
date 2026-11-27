"""Redraw every result figure from the CSVs in results/: python -m experiments.figures"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from icu.config import FIGURES, RESULTS
from icu.scoring import (NAMES, gaps, mean_and_worst3, oracle, pick, read_csv, scenarios, score)

COLOURS = dict(zip(["P0 oracle", *NAMES.values()],
                   ["#555555", "#1f77b4", "#2ca02c", "#ff7f0e", "#d62728", "#9467bd", "#17becf"]))
MARKERS = dict(zip(NAMES, "os^DvP"))
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#e4e2dd", "axes.axisbelow": True, "legend.frameon": False,
                     "font.size": 9, "savefig.dpi": 150, "savefig.bbox": "tight"})


def load(name):
    return read_csv(RESULTS / name)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIGURES / f"{name}.png")
    plt.close(fig)


def legend_below(ax, columns, offset=-0.13):
    ax.legend(ncol=columns, loc="upper center", bbox_to_anchor=(0.5, offset))


def scenario_ticks(ax, scen):
    ax.set_xticks(range(len(scen)), [f"{b:.0f} beds\nλ {l:.1f}" for b, l in scen])


def average(rows, param, value, column):
    return np.mean([r[column] for r in rows if r["param"] == param and r["value"] == value])


def sensitivity(rows):
    panels = [("beds", "Beds"), ("nurses", "Nurses"), ("lam0", "Arrivals per day"),
              ("theta", "Discharge threshold θ")]
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5))
    for ax, (param, label) in zip(axes.flat, panels):
        xs = sorted({r["value"] for r in rows if r["param"] == param})
        for column, name in (("deaths_bed", "died in a bed"), ("deaths_queue", "died waiting"),
                             ("deaths_total", "total")):
            ax.plot(xs, [average(rows, param, x, column) for x in xs], "o-", label=name)
        ax.set(xlabel=label, ylabel="deaths")
        ax.legend()
    save(fig, "sensitivity")


def triage(rows):
    order = {"sev": "sickest first", "wait": "longest wait first", "util": "most savable first"}
    values = {c: [average(rows, "triage", v, c) for v in order]
              for c in ("deaths_bed", "deaths_queue", "mort_pct")}
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.5, 4.2))
    left.bar(order.values(), values["deaths_bed"], 0.58, label="died in a bed", color="#9aa0a8")
    left.bar(order.values(), values["deaths_queue"], 0.58, bottom=values["deaths_bed"],
             label="died waiting", color="#c9342f")
    left.set(ylabel="deaths", title="Where patients die")
    left.legend()
    bars = right.bar(order.values(), values["mort_pct"], 0.58, color=["#c9342f", "#9aa0a8", "#2ca02c"])
    right.bar_label(bars, fmt="%.1f%%")
    right.set(ylabel="total mortality, %", title="Total mortality by admission order")
    save(fig, "triage")


def pareto(rows):
    front = [r for r in rows if not any(o["cost_per_day"] <= r["cost_per_day"]
                                        and o["mort_pct"] < r["mort_pct"] for o in rows)]
    return sorted(front, key=lambda r: r["cost_per_day"])


def xy(rows):
    return [r["cost_per_day"] for r in rows], [r["mort_pct"] for r in rows]


def frontier(rows):
    floor = min(r["mort_pct"] for r in rows)
    knee = min((r for r in rows if r["mort_pct"] <= floor + 0.5), key=lambda r: r["cost_per_day"])
    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    points = ax.scatter(*xy(rows), c=[r["nurses"] for r in rows], s=42, zorder=3)
    ax.plot(*xy(pareto(rows)), color="#444", label="Pareto frontier")
    ax.scatter(*xy([knee]), s=190, facecolor="none", edgecolor="#c0392b", linewidth=2, zorder=4,
               label=f"{knee['beds']:.0f} beds, {knee['nurses']:.0f} nurses, "
                     f"Rs {knee['cost_per_day']:,.0f}/day")
    ax.set(xlabel="provider cost, Rs per day", ylabel="total mortality, %",
           title=f"Cost against mortality, {len(rows)} configurations")
    fig.colorbar(points, label="nurses")
    ax.legend()
    save(fig, "frontier")


def policies_on_frontier(rows, grid):
    fig, ax = plt.subplots(figsize=(8.6, 5.6))
    ax.scatter(*xy(grid), s=26, color="#cdd2d8", label="fixed configurations")
    ax.plot(*xy(pareto(grid)), color="#777", label="frontier")
    for policy, name in NAMES.items():
        ax.scatter(*xy([r for r in rows if r["policy"] == policy and r["lam"] == 3.9]), s=95,
                   color=COLOURS[name], marker=MARKERS[policy], edgecolor="white", zorder=5, label=name)
    ax.set(xlabel="provider cost, Rs per day", ylabel="total mortality, %",
           title="Policies against the fixed-configuration frontier (λ 3.9)")
    legend_below(ax, 4)
    save(fig, "policies_on_frontier")


def policy_scores(rows):
    scen = scenarios(rows)
    series = {"P0 oracle": [score(oracle(rows, s)) for s in scen],
              **{n: [score(pick(rows, s, p)) for s in scen] for p, n in NAMES.items()}}
    fig, ax = plt.subplots(figsize=(11, 5.2))
    for i, (name, values) in enumerate(series.items()):
        ax.bar(np.arange(len(scen)) + (i - 3) * 0.114, values, 0.114, label=name, color=COLOURS[name])
    scenario_ticks(ax, scen)
    ax.set(ylabel="objective B (lower is better)", title="Seven ways of running the unit")
    legend_below(ax, 7)
    save(fig, "policy_scores")


def mean_vs_worst(rows):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    for ax, objective, title in zip(axes, "BD", ("B: queue-weighted, with cost",
                                                 "D: queue-weighted, lives only")):
        for policy, name in NAMES.items():
            point = mean_and_worst3(gaps(rows, policy, objective))
            ax.scatter(*point, s=100, color=COLOURS[name], marker=MARKERS[policy], label=name)
        ax.set(xlabel="mean gap to P0, %", ylabel="mean gap in the 3 worst scenarios, %", title=title)
    axes[0].legend()
    save(fig, "mean_vs_worst")


def agent_vs_best_rule(rows):
    scen = sorted(scenarios(rows), key=lambda s: (s[1], s[0]))
    gap = {p: dict(zip(scenarios(rows), gaps(rows, p))) for p in NAMES}
    best = [min(gap[p][s] for p in NAMES if p != "P6-agent") for s in scen]
    fig, ax = plt.subplots(figsize=(11, 4.6))
    x = np.arange(len(scen))
    ax.bar(x - 0.19, best, 0.38, label="best hand-written rule", color=COLOURS["P2 queue"])
    ax.bar(x + 0.19, [gap["P6-agent"][s] for s in scen], 0.38, label="PPO agent",
           color=COLOURS["P6 agent"])
    ax.axhline(0, color="#53585f", lw=1)
    scenario_ticks(ax, scen)
    ax.set(ylabel="gap to P0, % (lower is better)", title="PPO agent against the best rule, objective B")
    legend_below(ax, 2)
    save(fig, "agent_vs_best_rule")


def agent_vs_each_rule(rows):
    scen = scenarios(rows)
    rules = [p for p in NAMES if p != "P6-agent"]
    matrix = np.array([[100 * (score(pick(rows, s, "P6-agent")) / score(pick(rows, s, p)) - 1)
                        for s in scen] for p in rules])
    limit = np.abs(matrix).max()
    fig, ax = plt.subplots(figsize=(11, 3.4))
    ax.grid(False)
    image = ax.imshow(matrix, cmap="RdYlGn_r", vmin=-limit, vmax=limit, aspect="auto")
    scenario_ticks(ax, scen)
    ax.set_yticks(range(len(rules)),
                  [f"{NAMES[p]}  ({(row < 0).sum()}/{len(scen)})" for p, row in zip(rules, matrix)])
    for (i, j), v in np.ndenumerate(matrix):
        ax.text(j, i, f"{v:+.0f}", ha="center", va="center", fontsize=8)
    ax.set_title("Agent minus each rule, % (green = agent better; brackets = scenarios the agent wins)")
    fig.colorbar(image, ax=ax)
    save(fig, "agent_vs_each_rule")


def robustness():
    files = {1: "rl_comparison_half_life1.csv", 3: "rl_comparison.csv",
             7: "rl_comparison_half_life7.csv", 14: "rl_comparison_half_life14.csv"}
    tables = {h: load(f) for h, f in files.items()}
    fig, ax = plt.subplots(figsize=(8.5, 5))
    for policy, name in NAMES.items():
        ax.plot(range(len(files)), [mean_and_worst3(gaps(t, policy))[1] for t in tables.values()],
                marker=MARKERS[policy], color=COLOURS[name], label=name,
                lw=2.8 if policy == "P6-agent" else 1.6)
    ax.axvline(1, color="#b9b5ae", ls="--", lw=1)
    ax.set_xticks(range(len(files)), [f"{h} d" for h in files])
    ax.set(xlabel="harm half-life in the model (dashed line: value used for training)",
           ylabel="worst-3 gap to P0, % (lower is better)",
           title="Sensitivity of the policy ranking to the harm half-life")
    ax.legend()
    save(fig, "robustness_half_life")


if __name__ == "__main__":
    FIGURES.mkdir(exist_ok=True)
    sweep, grid, comparison = load("sweep_oat.csv"), load("frontier.csv"), load("rl_comparison.csv")
    sensitivity(sweep)
    triage(sweep)
    frontier(grid)
    policies_on_frontier(comparison, grid)
    policy_scores(comparison)
    mean_vs_worst(comparison)
    agent_vs_best_rule(comparison)
    agent_vs_each_rule(comparison)
    robustness()
