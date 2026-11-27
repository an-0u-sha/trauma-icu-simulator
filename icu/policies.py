"""Action and observation encoding, and the hand-written policies P1 to P5."""
import numpy as np

NUR, DOC, THE = (2, 24), (1, 6), (40.0, 85.0)
THETA_FIXED = 60.0
OBS_SCALE = np.array([25, 25, 25, 20, 100, 10, 400, 20, 6, 2, 20, 3, 30, 100], dtype=np.float32)
NRAW = len(OBS_SCALE)
TREND_IDX = [0, 2, 4, 6]      # census, queue length, mean health, ward harm
TREND_NAMES = ["census", "queue", "meanH", "deficit"]
TREND_LAGS = [1, 3]           # 8 hours and one day back
OBS_DIM = NRAW + 3 + len(TREND_IDX) * len(TREND_LAGS)


def encode(nurses, doctors, theta):
    return np.array([2 * (x - lo) / (hi - lo) - 1 for x, (lo, hi)
                     in zip((nurses, doctors, theta), (NUR, DOC, THE))], dtype=np.float32)


def decode(action):
    n, d, th = (lo + (float(np.clip(x, -1, 1)) + 1) * 0.5 * (hi - lo)
                for x, (lo, hi) in zip(action, (NUR, DOC, THE)))
    return int(round(n)), int(round(d)), th


def read(obs):
    """Observation back in original units, so a rule sees everything the agent sees."""
    a = np.asarray(obs)
    v = a[:NRAW] * OBS_SCALE
    out = dict(census=v[0], free=v[1], queue=v[2], wait=v[3], meanH=v[4], crit=v[5],
               deficit=v[6], shift=int(round(v[11])), beds=v[12])
    for i, lag in enumerate(TREND_LAGS):
        start = NRAW + 3 + i * len(TREND_IDX)
        delta = a[start:start + len(TREND_IDX)] * OBS_SCALE[TREND_IDX]
        out.update({f"d{lag}_{name}": float(x) for name, x in zip(TREND_NAMES, delta)})
    return out


def _nurses(n):
    return int(np.clip(n, *NUR))


def _ratio(s):
    return np.ceil(s["census"] / 1.39) + 1


def _evening(s):
    return 2 if s["shift"] == 1 else 0


def _sick(s):
    return s["deficit"] > 10.0 * max(s["census"], 1.0)


def ratio(obs):
    """P1: staff to the measured nurse ratio, plus one."""
    return encode(_nurses(_ratio(read(obs))), 3, 50.0)


def queue_theta(obs):
    """P2: discharge sooner while a queue is building."""
    return encode(12, 3, 40.0 if read(obs)["queue"] >= 2 else 65.0)


def combined(obs):
    """P3: P1 and P2, plus two nurses for the evening arrival peak."""
    s = read(obs)
    return encode(_nurses(_ratio(s) + _evening(s)), 3, 40.0 if s["queue"] >= 2 else 65.0)


def health(obs):
    """P4: P3 plus ward health and accumulated harm."""
    s = read(obs)
    sick = _sick(s)
    n = _ratio(s) + _evening(s) + 2 * sick + 2 * bool(s["meanH"] < 60)
    busy = s["queue"] >= 2 or s["crit"] >= 3
    return encode(_nurses(n), 4 if sick else 3, 40.0 if busy else 65.0)


def trend(obs):
    """P5: P4 plus the direction of the queue and of ward health."""
    s = read(obs)
    sick = _sick(s)
    rising, sinking = s["d3_queue"] >= 2.0, s["d3_meanH"] <= -5.0
    n = (_ratio(s) + _evening(s) + 2 * sick + 2 * bool(s["meanH"] < 60)
         + 2 * (rising or sinking))
    busy = s["queue"] >= 2 or s["crit"] >= 3 or rising
    return encode(_nurses(n), 4 if (sick or sinking) else 3, 40.0 if busy else 65.0)


def fixed(nurses, doctors, theta=THETA_FIXED):
    action = encode(nurses, doctors, theta)
    return lambda obs: action


RULES = {"P1-ratio": ratio, "P2-qtheta": queue_theta, "P3-both": combined,
         "P4-health": health, "P5-trend": trend}

# the rosters P0 is chosen from
FIXED_GRID = {f"fix-{n}n-{d}d-t{t:.0f}": fixed(n, d, t)
              for n in (4, 8, 12, 16, 20) for d in (3, 4) for t in (40.0, 50.0, 60.0)}
