"""Build the per-block table and the measured parameters."""
import json

from icu.config import BUILD, RESULTS
from icu.data import connect

def main():
    con = connect()
    stays = f"'{BUILD}/cohort_final.parquet'"
    con.execute(f"""
COPY (
  WITH grid AS (
    SELECT s.stay_id, s.intime, s.shift, s.died_icu, s.partial_block, s.L_s,
           UNNEST(range(0, greatest(CAST(ceil(s.L_s*3) AS INT), 1))) AS k
    FROM {stays} s
  ),
  dev AS (
    SELECT g.stay_id, g.k,
           max(CASE WHEN p.itemid IN (225792,225794) THEN 1 ELSE 0 END) AS vent,
           max(CASE WHEN p.itemid = 225752            THEN 1 ELSE 0 END) AS line
    FROM grid g
    JOIN '{BUILD}/b_proc.parquet' p ON p.stay_id = g.stay_id
     AND p.starttime <  g.intime + to_hours(8*(g.k+1))
     AND p.endtime   >  g.intime + to_hours(8*g.k)
    GROUP BY 1,2
  )
  SELECT g.stay_id, g.k, g.shift, g.partial_block,
         coalesce(ch.n_chart, 0)  AS n_chart,
         coalesce(ch.n_caregivers,0) AS n_caregivers,
         coalesce(po.n_orders, 0) AS n_orders,
         coalesce(lb.n_labs,   0) AS n_labs,
         coalesce(d.vent, 0)      AS vent,
         coalesce(d.line, 0)      AS line,
         (g.k = CAST(ceil(g.L_s*3) AS INT) - 1) AS last_block,
         g.died_icu
  FROM grid g
  LEFT JOIN '{BUILD}/b_chart.parquet' ch USING (stay_id, k)
  LEFT JOIN '{BUILD}/b_poe.parquet'   po USING (stay_id, k)
  LEFT JOIN '{BUILD}/b_labs.parquet'  lb USING (stay_id, k)
  LEFT JOIN dev d                        USING (stay_id, k)
) TO '{BUILD}/blocks.parquet' (FORMAT parquet)
""")
    cbar, obar, lbar, pv, pl, nurses = con.execute(f"""
      SELECT avg(n_chart) FILTER (WHERE NOT partial_block),
             avg(n_orders) FILTER (WHERE NOT partial_block),
             avg(n_labs) FILTER (WHERE NOT partial_block),
             avg(vent), avg(line), avg(n_caregivers) FILTER (WHERE NOT partial_block)
      FROM '{BUILD}/blocks.parquet'
    """).fetchone()
    los = con.execute(f"SELECT avg(L_s), count(*) FILTER (WHERE died_icu)*1.0/count(*) FROM {stays}").fetchone()
    params = {
      "block_hours": 8,
      "w_h": [1.068,1.109,.994,.797,.935,.841,.852,.614,.669,.619,.733,.738,
              .859,.788,1.011,1.088,1.288,1.450,1.437,1.171,1.361,1.308,1.141,1.127],
      "mean_los_days": round(los[0], 3),
      "icu_mortality":  round(los[1], 4),
      "c_bar": round(cbar, 2), "o_bar": round(obar, 2), "l_bar": round(lbar, 2),
      "p_vent": round(pv, 3), "p_line": round(pl, 3),
      "caregivers_per_block": round(nurses, 2),
      "readmit_rate": round(701/10474, 4), "readmit_gap_blocks": 6,
      "nurse_ratio": 1.39, "doctor_ratio": 8.0,
    }
    (RESULTS / "params.json").write_text(json.dumps(params, indent=2))


if __name__ == "__main__":
    main()
