"""Train one agent per scenario, to separate capability from generalisation.

python -m experiments.oracle
"""
from icu import agent, policies
from icu.config import MODELS
from icu.data import setup
from icu.env import evaluate, seed_split
from icu.scoring import score, write_csv

SCENARIOS = [(12, 5.0), (16, 3.9), (20, 6.5), (24, 5.0)]

if __name__ == "__main__":
    args, patients, results, _ = setup(__doc__)
    models = MODELS / "synthetic" if args.synthetic else MODELS
    models.mkdir(parents=True, exist_ok=True)
    select, held_out = seed_split(args.seeds or 20)
    generalists = list(agent.load(models).values())
    rows = []
    for beds, lam in SCENARIOS:
        specialist = agent.train(patients, randomise=False, beds=beds, lam0=lam)
        specialist.save(models / f"ppo_oracle_{beds}b_{lam}")
        candidates = {**policies.RULES, "ORACLE-agent": agent.as_policy(specialist),
                      **{f"gen-{i}": p for i, p in enumerate(generalists)}}
        best = min(policies.FIXED_GRID,
                   key=lambda n: score(evaluate(policies.FIXED_GRID[n], patients, beds, lam, select)))
        candidates[best.replace("fix", "P0", 1)] = policies.FIXED_GRID[best]
        rows += [{**evaluate(p, patients, beds, lam, held_out), "beds": beds, "lam": lam, "policy": n}
                 for n, p in candidates.items()]
    write_csv(results / "oracle_rl.csv", rows)
