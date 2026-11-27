import math
import random

from icu.config import (BLOCKS_PER_DAY, COST, D_READM, DTOL, HALF_LIFE, KAPPA_QUEUE,
                        KAPPA_STAFF, KAPPA_VENT, MAX_HOLD, OT_EFF, OT_MULT, P,
                        REPLAY_READMITS, SHIFT_NAME, SHIFT_W, THETA_DEATH)

METRICS = ("adm", "deaths", "q_deaths", "disch", "readm", "readm_x", "held", "deficit_q",
           "qhours", "cost", "bedblocks", "los", "deficit", "c_staff", "c_bed", "c_dev",
           "c_lab", "n_labs", "ot_heads", "bd_waited", "bd_dadm")


def decay_factor(half_life_days):
    return 0.5 ** (1.0 / (BLOCKS_PER_DAY * max(half_life_days, 0.05)))


def poisson(rng, lam):
    if lam <= 0:
        return 0
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        k += 1
        p *= rng.random()
        if p <= limit:
            return k - 1


class Pt:
    """A patient replaying one recorded stay, plus the harm D added by this unit."""

    __slots__ = ("rec", "k", "wait", "blocks", "hold_blocks", "bed", "vent",
                 "mon", "unmet_v", "D", "held", "D_adm")

    def __init__(self, rec):
        self.rec = rec
        self.k = self.wait = self.blocks = self.hold_blocks = 0
        self.D = self.D_adm = 0.0
        self.bed = self.vent = self.mon = self.unmet_v = self.held = False

    def now(self, field):
        return self.rec[field][min(max(self.k, 0), self.rec["n"] - 1)]

    def h_rec(self):
        return self.now("h")

    def h_sim(self):
        return max(0.0, min(100.0, self.h_rec() - self.D))


class Sim:
    """One trauma ICU. Call reset(), then step() once per 8-hour block."""

    def __init__(self, patients, lam0=3.9, beds=16, nurses=12, doctors=3, vents=8,
                 monitors=8, theta=60.0, triage="wait", warmup=120, seed=0,
                 k_staff=KAPPA_STAFF, k_queue=KAPPA_QUEUE, k_vent=KAPPA_VENT,
                 half_life=HALF_LIFE, theta_death=THETA_DEATH, dtol=DTOL,
                 max_hold=MAX_HOLD, d_readm=D_READM, establishment=None,
                 ot_mult=OT_MULT, ot_eff=OT_EFF):
        self.patients = patients
        self.lam0, self.beds, self.nurses, self.doctors = lam0, beds, nurses, doctors
        self.vents, self.monitors = vents, monitors
        self.theta, self.triage, self.warmup = theta, triage, warmup
        self.k_staff, self.k_queue, self.k_vent = k_staff, k_queue, k_vent
        self.theta_death, self.dtol, self.max_hold = theta_death, dtol, max_hold
        self.d_readm = d_readm
        self.establishment, self.ot_mult, self.ot_eff = establishment, ot_mult, ot_eff
        self.half_life = half_life
        self.dk = decay_factor(half_life)
        self.reset(seed)

    def reset(self, seed=0):
        self.rng = random.Random(seed)
        self.t = self.n_ot = 0
        self.ward, self.queue, self.pending = [], [], []
        self.short = 0.0
        self.rN = self.rD = 1.0
        self.M = dict.fromkeys(METRICS, 0)
        return self.M

    def obs(self):
        hs = [p.h_sim() for p in self.ward]
        return [len(self.ward), self.beds - len(self.ward), len(self.queue),
                max((p.wait for p in self.queue), default=0),
                sum(hs) / len(hs) if hs else 100.0,
                sum(h < 60 for h in hs), sum(p.D for p in self.ward),
                self.nurses, self.doctors, self.short,
                sum(p.vent for p in self.ward), self.t % 3, self.beds, self.theta]

    def step(self):
        """Advance one block. The order of the stages is part of the model."""
        warm = self.t < self.warmup
        self._arrivals()
        self._admit(warm)
        v_used, m_used = self._assign_devices()
        self._staffing()
        self._harm_ward()
        self._outcomes(warm)
        self._harm_queue(warm)
        if not warm:
            self._account(v_used, m_used)
        self.t += 1
        return self.M

    def _arrivals(self):
        for item in [x for x in self.pending if x[0] == self.t]:
            self.queue.append(item[1])
            self.pending.remove(item)
        shift = self.t % 3
        for _ in range(poisson(self.rng, self.lam0 * SHIFT_W[shift] / 24.0)):
            self.queue.append(Pt(self.rng.choice(self.patients[SHIFT_NAME[shift]])))

    def _admit(self, warm):
        order = {"sev": lambda p: p.h_sim(),       # sickest first
                 "util": lambda p: -p.h_sim()}     # most savable first
        self.queue.sort(key=order.get(self.triage, lambda p: -p.wait))
        for p in list(self.queue):
            if len(self.ward) >= self.beds:
                break
            self.queue.remove(p)
            p.bed, p.k, p.D_adm = True, 0, p.D
            self.ward.append(p)
            if not warm:
                self.M["adm"] += 1

    def _assign_devices(self):
        v_used = m_used = 0
        for p in self.ward:
            need_v, need_m = bool(p.now("vent")), bool(p.now("line"))
            p.vent = need_v and v_used < self.vents
            p.mon = need_m and m_used < self.monitors
            p.unmet_v = need_v and not p.vent
            v_used += p.vent
            m_used += p.mon
        return v_used, m_used

    def need_nurses(self):
        return sum(p.now("chart") for p in self.ward) / P["c_bar"] / P["nurse_ratio"]

    def need_doctors(self):
        return sum(p.now("orders") for p in self.ward) / P["o_bar"] / P["doctor_ratio"]

    def _staffing(self):
        need_n, need_d = self.need_nurses(), self.need_doctors()
        self.n_ot = (max(0, self.nurses - self.establishment)
                     if self.establishment is not None else 0)
        effective = self.nurses - self.n_ot * (1.0 - self.ot_eff)
        self.rN = min(1.0, effective / need_n) if need_n > 0 else 1.0
        self.rD = min(1.0, self.doctors / need_d) if need_d > 0 else 1.0
        self.short = (1 - self.rN) + (1 - self.rD)

    def _harm_ward(self):
        for p in self.ward:
            harm = self.k_staff * self.short + (self.k_vent if p.unmet_v else 0.0)
            p.D = p.D * self.dk + harm

    def _outcomes(self, warm):
        """Death, discharge, or holding a patient who is not yet well enough to leave."""
        M = self.M
        for p in list(self.ward):
            p.blocks += 1
            last = p.k >= p.rec["n"] - 1
            if p.h_sim() < self.theta_death or (last and p.rec["died"]):
                self.ward.remove(p)
                if not warm:
                    M["deaths"] += 1
                    M["los"] += p.blocks
                    if p.D_adm > 0:
                        M["bd_waited"] += 1
                        M["bd_dadm"] += p.D_adm
            elif last and (p.h_sim() >= self.theta or p.D <= self.dtol
                           or p.hold_blocks >= self.max_hold):
                self.ward.remove(p)
                if not warm:
                    M["disch"] += 1
                    M["los"] += p.blocks
                    self._readmit(p)
            elif last:
                p.held = True
                p.hold_blocks += 1
                if not warm:
                    M["held"] += 1
            else:
                p.k += 1
                p.held = False

    def _readmit(self, p):
        """Recorded returns always happen; accumulated harm can cause extra ones."""
        gap = P["readmit_gap_blocks"]
        if not REPLAY_READMITS:
            if self.rng.random() < P["readmit_rate"]:
                self.M["readm"] += 1
                self.pending.append((self.t + gap, Pt(p.rec)))
        elif p.rec["nxt"] is not None:
            self.M["readm"] += 1
            self.pending.append((self.t + max(1, p.rec["gap"]), Pt(p.rec["nxt"])))
        elif self.rng.random() < min(0.9, P["readmit_rate"] * p.D / self.d_readm):
            self.M["readm_x"] += 1
            self.pending.append((self.t + gap, Pt(p.rec)))

    def _harm_queue(self, warm):
        """Waiting patients receive no care, so their harm does not decay."""
        for p in list(self.queue):
            p.wait += 1
            p.D += self.k_queue
            if not warm:
                self.M["qhours"] += 8
            if p.h_sim() < self.theta_death:
                self.queue.remove(p)
                if not warm:
                    self.M["q_deaths"] += 1

    def _account(self, v_used, m_used):
        """Provider cost. Beds are charged on capacity as well as occupancy."""
        M = self.M
        M["bedblocks"] += len(self.ward)
        M["deficit"] += sum(p.D for p in self.ward)
        M["deficit_q"] += sum(p.D for p in self.queue)
        labs = sum(p.now("labs") for p in self.ward)
        staff = ((self.nurses - self.n_ot) * COST["nurse"]
                 + self.n_ot * COST["nurse"] * self.ot_mult
                 + self.doctors * COST["doctor"])
        bed = self.beds * COST["bed_open"] + len(self.ward) * COST["bed_used"]
        device = v_used * COST["vent"] + m_used * COST["line"]
        lab = labs * COST["lab"]
        M["ot_heads"] += self.n_ot
        M["n_labs"] += labs
        M["c_staff"] += staff
        M["c_bed"] += bed
        M["c_dev"] += device
        M["c_lab"] += lab
        M["cost"] += staff + bed + device + lab


def run(patients, n_blocks=1200, warmup=120, seed=0, **config):
    sim = Sim(patients, warmup=warmup, seed=seed, **config)
    for _ in range(n_blocks):
        sim.step()
    return sim.M


def total_mortality(M):
    """Deaths in a bed or in the queue, as a percentage of everyone who entered."""
    return 100 * (M["deaths"] + M["q_deaths"]) / max(M["adm"] + M["q_deaths"], 1)


def completed(M):
    return max(M["deaths"] + M["disch"], 1)
