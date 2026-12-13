FRED CSVs for the PMMS-10Y kill test are NOT here: on 2026-12-13 ~11:29Z the shell proxy refused fred.stlouisfed.org
(CONNECT 403) and WebFetch permission for the FRED CSV URLs timed out unanswered. To run the test, place verbatim downloads of
  https://fred.stlouisfed.org/graph/fredgraph.csv?id=MORTGAGE30US  ->  MORTGAGE30US.csv
  https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10         ->  DGS10.csv
in this folder (prepend a '# source/fetched_at' comment line) and run: python3 pods/P5/research/pmms_fit.py
