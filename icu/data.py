import argparse
from collections import defaultdict

from icu.config import BUILD, FIGURES, REPLAY_READMITS, RESULTS


def connect(memory="6GB", threads=4):
    import duckdb
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{memory}'")
    con.execute(f"SET threads={threads}")
    con.execute("SET preserve_insertion_order=false")
    return con


def load_patients():
    """Stays grouped by admission shift, with recorded readmission chains linked."""
    rows = connect().execute(f"""
      SELECT b.stay_id,
             list(b.n_chart ORDER BY b.k), list(b.n_orders ORDER BY b.k),
             list(b.n_labs ORDER BY b.k), list(b.vent ORDER BY b.k),
             list(b.line ORDER BY b.k), list(h.H ORDER BY b.k),
             any_value(c.died_icu), any_value(c.shift), any_value(c.is_readmission),
             any_value(CASE WHEN c.readmit_tsicu THEN c.next_stay_id END),
             any_value(c.gap_blocks)
      FROM '{BUILD}/blocks.parquet' b
      JOIN '{BUILD}/cohort_final.parquet' c USING (stay_id)
      LEFT JOIN '{BUILD}/health.parquet' h USING (stay_id, k)
      GROUP BY b.stay_id
      ORDER BY b.stay_id   -- a fixed order keeps seeded runs reproducible
    """).fetchall()

    stays = {r[0]: dict(chart=r[1], orders=r[2], labs=r[3], vent=r[4], line=r[5],
                        h=[100.0 if x is None else float(x) for x in r[6]],
                        died=bool(r[7]), n=len(r[1]), shift=r[8], is_readm=bool(r[9]),
                        next_id=r[10], gap=r[11], nxt=None) for r in rows}
    for rec in stays.values():
        rec["nxt"] = stays.get(rec["next_id"])
        if rec["nxt"] is not None:
            rec["gap"] = int(rec["gap"] or 0)

    # return visits enter only through their chain, so they are not counted twice
    returns = {r["next_id"] for r in stays.values() if r["nxt"] is not None}
    pool = defaultdict(list)
    for stay_id, rec in stays.items():
        if not (REPLAY_READMITS and stay_id in returns):
            pool[rec["shift"]].append(rec)
    return pool


def setup(description):
    """Parse the shared command line and return (args, patients, results dir, figures dir)."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--synthetic", action="store_true", help="run without MIMIC-IV")
    parser.add_argument("--seeds", type=int)
    parser.add_argument("extra", nargs="*")
    args = parser.parse_args()
    if args.synthetic:
        from icu.synthetic import synthetic_pool
        patients, results, figures = synthetic_pool(), RESULTS / "synthetic", FIGURES / "synthetic"
    else:
        patients, results, figures = load_patients(), RESULTS, FIGURES
    results.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)
    return args, patients, results, figures
