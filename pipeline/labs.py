"""Platelets, bilirubin and creatinine per block, carried forward and scored as SOFA components."""
from icu.config import BUILD, MIMIC, TSICU
from icu.data import connect

PLT, BILI, CREAT = 51265, 50885, 50912
RANGE = {PLT: (1, 2000), BILI: (0.1, 60), CREAT: (0.1, 20)}

def main():
    con = connect()
    con.execute(f"""
COPY (
WITH v AS (
  SELECT s.stay_id,
         CAST(floor(date_diff('second', s.intime, l.charttime)/28800.0) AS INT) AS k,
         l.itemid, l.valuenum
  FROM read_csv_auto('{MIMIC}/hosp/labevents.csv.gz') l
  JOIN '{BUILD}/cohort_final.parquet' s
    ON  l.hadm_id   = s.hadm_id
    AND l.charttime >= s.intime
    AND l.charttime <  s.tsicu_end
  WHERE l.valuenum IS NOT NULL
    AND ( (l.itemid = {PLT}   AND l.valuenum BETWEEN {RANGE[PLT][0]}   AND {RANGE[PLT][1]})
       OR (l.itemid = {BILI}  AND l.valuenum BETWEEN {RANGE[BILI][0]}  AND {RANGE[BILI][1]})
       OR (l.itemid = {CREAT} AND l.valuenum BETWEEN {RANGE[CREAT][0]} AND {RANGE[CREAT][1]}) )
),
agg AS (
  SELECT stay_id, k,
         min(valuenum) FILTER (WHERE itemid = {PLT})   AS plt,
         max(valuenum) FILTER (WHERE itemid = {BILI})  AS bili,
         max(valuenum) FILTER (WHERE itemid = {CREAT}) AS creat
  FROM v WHERE k >= 0 GROUP BY 1, 2
),
grid AS (
  SELECT b.stay_id, b.k, a.plt, a.bili, a.creat
  FROM '{BUILD}/blocks.parquet' b
  LEFT JOIN agg a USING (stay_id, k)
),
ff AS (
  SELECT stay_id, k,
         last_value(plt   IGNORE NULLS) OVER w AS plt,
         last_value(bili  IGNORE NULLS) OVER w AS bili,
         last_value(creat IGNORE NULLS) OVER w AS creat
  FROM grid
  WINDOW w AS (PARTITION BY stay_id ORDER BY k
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
)
SELECT stay_id, k, plt, bili, creat,
  CASE WHEN plt   IS NULL  THEN 0 WHEN plt   <  20 THEN 4 WHEN plt   <  50 THEN 3
       WHEN plt   < 100     THEN 2 WHEN plt   < 150 THEN 1 ELSE 0 END AS s_coag,
  CASE WHEN bili  IS NULL  THEN 0 WHEN bili  >= 12 THEN 4 WHEN bili  >=  6 THEN 3
       WHEN bili  >=  2     THEN 2 WHEN bili  >= 1.2 THEN 1 ELSE 0 END AS s_liver,
  CASE WHEN creat IS NULL  THEN 0 WHEN creat >=  5 THEN 4 WHEN creat >= 3.5 THEN 3
       WHEN creat >=  2     THEN 2 WHEN creat >= 1.2 THEN 1 ELSE 0 END AS s_renal
FROM ff
) TO '{BUILD}/sofa_labs.parquet' (FORMAT parquet)
""")


if __name__ == "__main__":
    main()
