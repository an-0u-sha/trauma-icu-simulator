"""The four objectives and the comparison against P0, the best fixed roster per scenario."""
import csv

RUPEES_PER_DEATH_AVERTED = 2.0e5
W_QUEUE_DEATH = 3.0
OBJECTIVES = {"A": (1.0, True), "B": (W_QUEUE_DEATH, True),
              "C": (1.0, False), "D": (W_QUEUE_DEATH, False)}
NAMES = {"P1-ratio": "P1 ratio", "P2-qtheta": "P2 queue", "P3-both": "P3 both",
         "P4-health": "P4 health", "P5-trend": "P5 trend", "P6-agent": "P6 agent"}


def score(row, objective="B", prefix=""):
    """Lower is better."""
    w_queue, with_cost = OBJECTIVES[objective]
    value = row[prefix + "deaths_bed"] + w_queue * row[prefix + "deaths_queue"]
    return value + (row[prefix + "cost_total"] / RUPEES_PER_DEATH_AVERTED if with_cost else 0)


def read_csv(path):
    """Rows of a results file with numbers parsed."""
    def parse(v):
        try:
            return float(v)
        except ValueError:
            return v or None
    with open(path) as f:
        return [{k: parse(v) for k, v in row.items()} for row in csv.DictReader(f)]


def write_csv(path, rows):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def scenarios(rows):
    return sorted({(r["beds"], r["lam"]) for r in rows})


def pick(rows, scenario, policy):
    return next(r for r in rows if (r["beds"], r["lam"]) == scenario and r["policy"] == policy)


def oracle(rows, scenario, objective="B"):
    """P0: chosen on the selection seeds, reported on the held-out scoring seeds."""
    rosters = [r for r in rows if (r["beds"], r["lam"]) == scenario
               and r["policy"].startswith("fix")]
    return min(rosters, key=lambda r: score(r, objective, "sel_"))


def gaps(rows, policy, objective="B"):
    """Percentage gap to P0 in every scenario."""
    out = []
    for s in scenarios(rows):
        best = score(oracle(rows, s, objective), objective)
        out.append(100 * (score(pick(rows, s, policy), objective) - best) / best)
    return out


def mean_and_worst3(values):
    worst = sorted(values, reverse=True)[:3]
    return sum(values) / len(values), sum(worst) / len(worst)
