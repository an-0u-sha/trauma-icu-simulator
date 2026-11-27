"""Aggregate charting, procedures, orders and labs into 8-hour blocks."""
from icu.config import BUILD, MIMIC, TSICU
from icu.data import connect

def main():
    con = connect()
    stays = f"'{BUILD}/cohort_final.parquet'"
    con.execute(f"""COPY (
  SELECT c.stay_id,
         CAST(floor(date_diff('second', s.intime, c.charttime)/28800.0) AS INT) AS k,
         count(*) AS n_chart, count(DISTINCT c.caregiver_id) AS n_caregivers
  FROM read_csv_auto('{MIMIC}/icu/chartevents.csv.gz') c
  JOIN {stays} s ON c.stay_id = s.stay_id
  WHERE c.charttime >= s.intime AND c.charttime < s.tsicu_end
  GROUP BY 1,2) TO '{BUILD}/b_chart.parquet' (FORMAT parquet)""")
    con.execute(f"""COPY (
  SELECT p.stay_id, p.itemid, p.starttime, p.endtime
  FROM read_csv_auto('{MIMIC}/icu/procedureevents.csv.gz') p
  JOIN {stays} s ON p.stay_id = s.stay_id
  WHERE p.itemid IN (225792, 225794, 225752)
  ) TO '{BUILD}/b_proc.parquet' (FORMAT parquet)""")
    con.execute(f"""COPY (
  SELECT s.stay_id,
         CAST(floor(date_diff('second', s.intime, p.ordertime)/28800.0) AS INT) AS k,
         count(*) AS n_orders
  FROM read_csv_auto('{MIMIC}/hosp/poe.csv.gz') p
  JOIN {stays} s ON p.hadm_id = s.hadm_id
  WHERE p.ordertime >= s.intime AND p.ordertime < s.tsicu_end
    AND p.transaction_type = 'New' AND p.order_type <> 'ADT orders'
  GROUP BY 1,2) TO '{BUILD}/b_poe.parquet' (FORMAT parquet)""")
    con.execute(f"""COPY (
  SELECT s.stay_id,
         CAST(floor(date_diff('second', s.intime, l.charttime)/28800.0) AS INT) AS k,
         count(*) AS n_labs, count(DISTINCT l.specimen_id) AS n_draws
  FROM read_csv_auto('{MIMIC}/hosp/labevents.csv.gz') l
  JOIN {stays} s ON l.hadm_id = s.hadm_id
  WHERE l.charttime >= s.intime AND l.charttime < s.tsicu_end
  GROUP BY 1,2) TO '{BUILD}/b_labs.parquet' (FORMAT parquet)""")


if __name__ == "__main__":
    main()
