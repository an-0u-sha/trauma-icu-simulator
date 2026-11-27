"""Score rules, fixed rosters and agents across scenarios.

python -m experiments.evaluate                 headline grid
python -m experiments.evaluate stress          capacity and load outside the training range
python -m experiments.evaluate half_life=7     perturb a model constant
"""
from icu import agent, policies
from icu.config import MODELS
from icu.data import setup
from icu.env import evaluate, seed_split
from icu.scoring import write_csv

GRID = ((12, 16, 20, 24), (3.9, 5.0, 6.5))
STRESS = ((8, 16, 28), (2.0, 8.0))


def merge_agents(rows, beds, lam):
    """Report the independently trained agents as their mean."""
    runs = [r for r in rows if (r["beds"], r["lam"]) == (beds, lam) and r["policy"].startswith("seed-")]
    mean = {k: sum(r[k] for r in runs) / len(runs) if isinstance(v, (int, float)) else v
            for k, v in runs[0].items()}
    return {**mean, "beds": beds, "lam": lam, "policy": "P6-agent"}


if __name__ == "__main__":
    args, patients, results, _ = setup(__doc__)
    stress = "stress" in args.extra
    overrides = {k: float(v) for k, v in (a.split("=") for a in args.extra if "=" in a)}
    select, held_out = seed_split(args.seeds or 20)
    agents = agent.load(MODELS / "synthetic" if args.synthetic else MODELS)
    if not agents:
        raise SystemExit("No trained agents found. Run: python -m experiments.train")
    candidates = {**policies.RULES, **{f"seed-{t}": p for t, p in agents.items()},
                  **policies.FIXED_GRID}
    rows = []
    for beds in (STRESS if stress else GRID)[0]:
        for lam in (STRESS if stress else GRID)[1]:
            for name, policy in candidates.items():
                r = evaluate(policy, patients, beds, lam, held_out, overrides)
                chosen = (evaluate(policy, patients, beds, lam, select, overrides)
                          if name.startswith("fix") else {})
                for k in ("deaths_bed", "deaths_queue", "cost_total"):
                    r[f"sel_{k}"] = chosen.get(k, "")
                rows.append({**r, "beds": beds, "lam": lam, "policy": name})
            rows.append(merge_agents(rows, beds, lam))
    tag = ("_stress" if stress else "") + "".join(f"_{k}{v:g}" for k, v in sorted(overrides.items()))
    write_csv(results / f"rl_comparison{tag}.csv", rows)
