from icu import config, engine

DEFAULTS = dict(lam0=3.9, beds=16, nurses=10, doctors=3, vents=8, monitors=8, theta=60.0,
                triage="wait", establishment=10, seed=0, k_staff=config.KAPPA_STAFF,
                k_queue=config.KAPPA_QUEUE, k_vent=config.KAPPA_VENT,
                half_life=config.HALF_LIFE)
NUMERIC = ("lam0", "theta", "k_staff", "k_queue", "k_vent", "half_life")
INTEGER = ("beds", "nurses", "doctors", "vents", "monitors", "establishment", "seed")
SHOWN = ("adm", "deaths", "q_deaths", "disch", "readm", "readm_x", "held", "qhours", "los",
         "bedblocks", "cost", "c_staff", "c_bed", "c_dev", "c_lab", "n_labs", "ot_heads",
         "bd_waited")
TRIAGE = ("wait", "util", "sev")
EVENTS = dict(adm="admitted", disch="discharged", readm="recorded return",
              readm_x="excess return", deaths="died in a bed", q_deaths="died waiting")


def parse(cfg):
    """Keep only known settings, converted to the right type."""
    out = {}
    for k, v in (cfg or {}).items():
        if k in INTEGER:
            out[k] = int(float(v))
        elif k in NUMERIC:
            out[k] = float(v)
        elif k == "triage" and v in TRIAGE:
            out[k] = v
    return out


class Session:
    """Holds one running simulation and turns it into the state the web page draws."""

    def __init__(self, patients, synthetic):
        self.patients, self.synthetic = patients, synthetic
        self.pool = sum(len(v) for v in patients.values())
        self.reset()

    def handle(self, action, body=None):
        body = body or {}
        if action == "reset":
            return self.reset(body.get("cfg"))
        if action == "set":
            return self.set_live(body.get("cfg"))
        if action == "step":
            return self.step(body.get("n", 1))
        return self.state()

    def reset(self, cfg=None):
        self.cfg = {**DEFAULTS, **parse(cfg)}
        self.sim = engine.Sim(self.patients, warmup=0, **self.cfg)
        self.ids, self.next_id = {}, 0
        self.hist, self.log = [], []
        self.prev = dict(self.sim.M)
        self._say("Ready. " + self.cohort_line())
        return self.state()

    def cohort_line(self):
        if self.synthetic:
            return f"Synthetic demonstration cohort \u00b7 {self.pool:,} stays \u00b7 not thesis results"
        return f"MIMIC-IV v3.1 Trauma SICU \u00b7 {self.pool:,} stays"

    def pid(self, p):
        """Stable display number. The stored reference stops id() being reused."""
        hit = self.ids.get(id(p))
        if hit is None or hit[1] is not p:
            self.next_id += 1
            hit = self.ids[id(p)] = (self.next_id, p)
        return hit[0]

    def _prune(self):
        live = {id(p) for p in self.sim.ward + self.sim.queue + [x[1] for x in self.sim.pending]}
        for key in [k for k in self.ids if k not in live]:
            del self.ids[key]

    def set_live(self, cfg):
        """Change settings mid-run, as a unit would at a shift handover."""
        for k, v in parse(cfg).items():
            if k == "seed":
                continue
            self.cfg[k] = v
            setattr(self.sim, k, v)
            if k == "half_life":
                self.sim.dk = engine.decay_factor(v)
        return self.state()

    def _say(self, text, bad=False):
        self.log.insert(0, dict(d=round(self.sim.t / 3, 1), s=text, bad=bad))
        del self.log[150:]

    def step(self, n=1):
        for _ in range(max(1, min(int(n), 3000))):
            M = self.sim.step()
            delta = {k: M[k] - self.prev[k] for k in EVENTS}
            self.prev = dict(M)
            text = ", ".join(f"{delta[k]} {label}" for k, label in EVENTS.items() if delta[k])
            if text:
                self._say(text, bool(delta["deaths"] or delta["q_deaths"]))
            for p in self.sim.ward + self.sim.queue:
                self.pid(p)
            self._prune()
            ward = self.sim.ward
            hs = [p.h_sim() for p in ward]
            self.hist.append(dict(
                occ=len(ward), q=len(self.sim.queue),
                rN=round(self.sim.rN, 3), rD=round(self.sim.rD, 3),
                db=M["deaths"], dq=M["q_deaths"],
                h=round(sum(hs) / len(hs), 1) if hs else 100.0,
                D=round(sum(p.D for p in ward) / len(ward), 2) if ward else 0.0))
            del self.hist[:-900]
        return self.state()

    def state(self):
        s, M = self.sim, self.sim.M
        hs = [p.h_sim() for p in s.ward]
        return dict(
            t=s.t, day=round(s.t / 3, 1), shift=config.SHIFT_NAME[s.t % 3],
            cfg=self.cfg, pool=self.pool, synthetic=self.synthetic, cohort=self.cohort_line(),
            metrics={k: M[k] for k in SHOWN},
            rN=round(s.rN, 4), rD=round(s.rD, 4),
            need_n=round(s.need_nurses(), 2), need_d=round(s.need_doctors(), 2),
            n_ot=s.n_ot, eff_nurses=round(s.nurses - s.n_ot * (1.0 - s.ot_eff), 2),
            v_use=sum(p.vent for p in s.ward), m_use=sum(p.mon for p in s.ward),
            mean_h=round(sum(hs) / len(hs), 1) if hs else None,
            ward=[dict(id=self.pid(p), k=p.k, blocks=p.blocks, hrec=round(p.h_rec(), 1),
                       hsim=round(p.h_sim(), 1), D=round(p.D, 1), vent=p.vent, mon=p.mon,
                       unmet=p.unmet_v, held=p.held,
                       need=round(p.now("chart") / config.P["c_bar"], 2)) for p in s.ward],
            queue=[dict(id=self.pid(p), wait=p.wait, hsim=round(p.h_sim(), 1),
                        vent=bool(p.rec["vent"][0])) for p in s.queue[:60]],
            qlen=len(s.queue), hist=self.hist[-600:], log=self.log[:120],
            constants=dict(ot_mult=s.ot_mult, ot_eff=s.ot_eff, theta_death=s.theta_death,
                           dtol=s.dtol, max_hold=s.max_hold, cost=config.COST))
