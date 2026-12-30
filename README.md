# Purchase Order and Supplier Review Analytics

Cleans real purchase order records, finds the ones that need a follow-up, and reviews suppliers on spend, delivery, freight and price. The data is 10,324 order lines from USAID's Supply Chain Management System.

## Findings

On the 4,920 lines bought straight from 72 vendors ($542.2M):

- 7 vendors hold 80% of spend.
- Ocean shipments are late 3.5 times as often as air (17.8% against 5.1%), but freight costs 3.1% of goods value by ocean and 7.8% by air.
- Freight sits on one line per shipment. Copying it onto every line that points to it would overstate freight by 57%.
- Where the same item came from two or more vendors in a year, $25.4M was paid above that year's lowest price. This is an upper bound on savings.

Across all records, 982 need a high or medium priority follow-up under 13 rules, and 5 vendor name pairs may be duplicates.

## What is here

- `src/posr/load.py`: turns text placeholders and cross-references into clean fields without dropping a row
- `src/posr/review.py`, `checks.py`: follow-up rules and data checks
- `src/posr/analysis.py`, `stats.py`: supplier scorecard, lifecycle times, freight and price spread
- `src/posr/dashboard.py`, `excel.py`: the HTML dashboard and the Excel workbook
- `sql/`: DuckDB schema and views
- `results/`: dashboard, workbook, charts and tables

## Run

    pip install -r requirements.txt
    python run.py
    pytest

## Data

"Supply Chain Shipment Pricing Data", USAID Supply Chain Management System (dataset a3rc-nmf6, 2015 release). The file's checksum is in `data/MANIFEST.json` and is checked on every run.
