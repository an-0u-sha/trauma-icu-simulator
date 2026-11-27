"""Train the three PPO agents: python -m experiments.train"""
from icu import agent
from icu.config import MODELS
from icu.data import setup

if __name__ == "__main__":
    args, patients, _, _ = setup(__doc__)
    models = MODELS / "synthetic" if args.synthetic else MODELS
    models.mkdir(parents=True, exist_ok=True)
    for i in range(agent.N_AGENTS):
        agent.train(patients, seed=i).save(models / f"ppo_icu_W3s{i}")
