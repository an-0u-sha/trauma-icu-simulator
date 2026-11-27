import math
import random

from icu.config import P, SHIFT_W


def synthetic_pool(n=2500, seed=0):
    """A made-up cohort shaped like data.load_patients(). Not a source of results."""
    rng = random.Random(seed)
    pool = {"day": [], "eve": [], "night": []}
    share = [x / 24.0 for x in SHIFT_W]
    for i in range(n):
        r = rng.random()
        shift = "day" if r < share[0] else ("eve" if r < share[0] + share[1] else "night")
        los = min(90.0, 1.90 * pow(math.e, 1.17 * rng.gauss(0, 1)))
        blocks = max(1, int(los * 3) + 1)
        died = i < round(n * P["icu_mortality"])
        start = min(99.0, max(30.0 if died else 48.0, 86 + 7 * rng.gauss(0, 1)))
        end = 14.0 if died else min(99.0, max(50.0, start + 6 + 4 * rng.random()))
        rec = dict(chart=[], orders=[], labs=[], vent=[], line=[], h=[], died=died,
                   n=blocks, shift=shift, is_readm=False, next_id=None,
                   gap=P["readmit_gap_blocks"], nxt=None)
        sick = rng.random()
        for k in range(blocks):
            f = k / (blocks - 1) if blocks > 1 else 1.0
            h = start + (end - start) * pow(f, 1.7 if died else 0.8) + 1.6 * rng.gauss(0, 1)
            rec["h"].append(round(min(100.0, max(12.0 if died else 42.0, h)), 1))
            rec["chart"].append(max(0, round(468 + 150 * rng.gauss(0, 1))))
            rec["orders"].append(max(0, round(rng.expovariate(1 / 7.49))))
            rec["labs"].append(0 if rng.random() < 0.36
                               else max(0, round(26 + 12 * rng.gauss(0, 1))))
            rec["vent"].append(int(sick < 0.34 + 0.26 * min(1, k / 20)))
            line = 0.34 + 0.19 * k / 22 if k < 22 else max(.25, 0.53 - 0.28 * (k - 22) / 70)
            rec["line"].append(int(rng.random() < line))
        pool[shift].append(rec)
    for stays in pool.values():
        for rec in stays:
            if not rec["died"] and rng.random() < P["readmit_rate"]:
                rec["nxt"] = rng.choice(stays)
    return pool
