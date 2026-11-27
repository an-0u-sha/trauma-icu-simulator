import random

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from icu import policies as pol
from icu.engine import Sim, completed, total_mortality
from icu.scoring import RUPEES_PER_DEATH_AVERTED, W_QUEUE_DEATH, score

BEDS_TRAIN, LAM_TRAIN = (10, 26), (2.5, 6.0)
EP_BLOCKS, WARMUP = 360, 60
ESTABLISHMENT = 10      # funded nurses; any above this are on overtime


def make_sim(patients, beds, lam, nurses, doctors, seed, **overrides):
    return Sim(patients, lam0=lam, beds=beds, nurses=nurses, doctors=doctors,
               vents=max(4, beds // 2), monitors=max(4, beds // 2), theta=pol.THETA_FIXED,
               warmup=WARMUP, establishment=ESTABLISHMENT, seed=seed, **overrides)


class ICUEnv(gym.Env):
    """Every 8 hours the agent sets nurses, doctors and the discharge threshold."""

    metadata = {"render_modes": []}

    def __init__(self, patients, randomise=True, beds=16, lam0=3.9, seed=0,
                 w_q=W_QUEUE_DEATH, overrides=None):
        super().__init__()
        self.patients = patients
        self.randomise, self.fixed_beds, self.fixed_lam = randomise, beds, lam0
        self.w_q, self.overrides = w_q, overrides or {}
        self.rng = random.Random(seed)
        self.action_space = spaces.Box(-1.0, 1.0, (3,), dtype=np.float32)
        self.observation_space = spaces.Box(-10.0, 10.0, (pol.OBS_DIM,), dtype=np.float32)

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        if seed is not None:
            self.rng.seed(seed)
        beds = self.rng.randint(*BEDS_TRAIN) if self.randomise else self.fixed_beds
        lam = self.rng.uniform(*LAM_TRAIN) if self.randomise else self.fixed_lam
        self.sim = make_sim(self.patients, beds, lam, 8, 3, self.rng.randint(0, 10**6),
                            **self.overrides)
        self.n, self.prev, self.history = 0, dict(self.sim.M), []
        return self._obs(), {}

    def _obs(self):
        raw = np.array(self.sim.obs(), dtype=np.float32)
        shift = np.zeros(3, dtype=np.float32)
        shift[int(raw[11]) % 3] = 1.0
        self.history = (self.history + [raw])[-(max(pol.TREND_LAGS) + 1):]
        deltas = []
        for lag in pol.TREND_LAGS:
            past = self.history[-(lag + 1)] if len(self.history) > lag else self.history[0]
            deltas.append((raw[pol.TREND_IDX] - past[pol.TREND_IDX]) / pol.OBS_SCALE[pol.TREND_IDX])
        return np.clip(np.concatenate([raw / pol.OBS_SCALE, shift] + deltas), -10, 10)

    def step(self, action):
        self.sim.nurses, self.sim.doctors, self.sim.theta = pol.decode(action)
        M = self.sim.step()
        self.n += 1
        new = {k: M[k] - self.prev[k] for k in ("deaths", "q_deaths", "cost")}
        self.prev = dict(M)
        loss = new["deaths"] + self.w_q * new["q_deaths"] + new["cost"] / RUPEES_PER_DEATH_AVERTED
        return self._obs(), float(-loss), self.n >= EP_BLOCKS, False, {}


def rollout(policy, patients, beds, lam, seed, overrides=None):
    """Run one episode and record the outcome components."""
    env = ICUEnv(patients, randomise=False, beds=beds, lam0=lam, seed=seed, overrides=overrides)
    obs, _ = env.reset(seed=seed)
    actions, by_shift = [], {0: [], 1: [], 2: []}
    for _ in range(EP_BLOCKS):
        action = policy(obs)
        n, d, th = pol.decode(action)
        by_shift[env.sim.t % 3].append(n)
        actions.append((n, d, th))
        obs = env.step(action)[0]
    M, scored = env.sim.M, EP_BLOCKS - WARMUP
    mean = lambda xs: sum(xs) / max(len(xs), 1)
    nurses, doctors, thetas = zip(*actions)
    out = dict(
        deaths=M["deaths"] + M["q_deaths"], deaths_bed=M["deaths"],
        deaths_queue=M["q_deaths"], mort_pct=total_mortality(M), cost_total=M["cost"],
        cost_per_day=M["cost"] / scored * 3, qhours=M["qhours"],
        los_d=M["los"] / completed(M) / 3, held=M["held"], mean_nurses=mean(nurses),
        mean_doctors=mean(doctors), mean_theta=mean(thetas), nur_day=mean(by_shift[0]),
        nur_eve=mean(by_shift[1]), nur_night=mean(by_shift[2]), establishment=ESTABLISHMENT,
        ot_heads=M["ot_heads"] / scored, adm=M["adm"],
        bed_mort_pct=100 * M["deaths"] / max(M["adm"], 1), bd_waited=M["bd_waited"],
        bd_waited_pct=100 * M["bd_waited"] / max(M["deaths"], 1),
        bd_dadm=M["bd_dadm"] / max(M["bd_waited"], 1))
    out["objective"] = score(out)
    return out


def evaluate(policy, patients, beds, lam, seeds, overrides=None):
    """Mean outcomes over an explicit list of seeds."""
    runs = [rollout(policy, patients, beds, lam, s, overrides) for s in seeds]
    return {k: sum(r[k] for r in runs) / len(runs) for k in runs[0]}


def seed_split(n):
    """Disjoint seeds for choosing P0 and for scoring every policy."""
    half = max(1, n // 2)
    return list(range(half)), list(range(half, max(half + 1, n)))
