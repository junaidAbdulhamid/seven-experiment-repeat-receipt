# Experiment Repeat Receipt

An independent offline Python prototype. An ML experiment can look ready to promote after a good run even when a planned random-seed repeat is missing. This check holds review open until the requested seed cohort has coverage on matching evaluation conditions. It uses invented classifier receipts for a fictional bookstore. No models, financial data, or company systems are used.

## Run it

```sh
python3 receipt.py bookstore.json
python3 -m unittest -v
```

The baseline gets 14 of 20 labels right. The candidate at seed 7 gets 16 of 20 (+10 percentage points). The repeat at seed 8 counts for coverage but receives no score delta against the seed 7 baseline. A nominal seed 9 run used a different test split, so the repeat gate reports HOLD with observed seeds 7 and 8 and missing seed 9. The program never calculates aggregate uplift across seeds.

Each manifest has a baseline, candidates (all from the same variant, declared by the caller), and optionally the list of expected distinct repeat seeds. Dataset, split, evaluator and example count must match for a candidate seed to count. The same-run score comparison requires a matching seed too. Duplicate observations cannot fill another seed. COVERED confirms only that qualifying receipts exist; it does not prove matching artifacts, statistical significance, reproducibility, or readiness to ship. Exit codes: 0 if no review is required, 1 for a noncomparable score or missing repeat, 2 for invalid input.
