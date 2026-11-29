# Synthetic Data Dictionary

All rows in `data/aion_demo.sqlite3` are fictional and generated locally by `app/db.py`. They do not represent a real organization.

## Table: `daily_operations`

| Field | Type | Meaning |
|---|---|---|
| `id` | integer | Local row identifier |
| `operation_date` | ISO date | Synthetic operating date |
| `region` | text | One of North, Central, South |
| `product` | text | One of four fictional tea products |
| `units_sold` | integer | Synthetic units sold |
| `revenue_irr` | integer | Synthetic sales amount in Iranian rials |
| `production_units` | integer | Synthetic produced units |
| `scrap_units` | integer | Synthetic scrapped units |
| `inventory_units` | integer | Synthetic inventory snapshot for the product/region/date |

## Generation

- Fixed anchor date: 2026-01-30
- Coverage: 90 calendar days ending on the anchor date
- Dimensions: 4 products × 3 regions per day
- Total seeded rows: 1,080
- Seed operation is idempotent: records are inserted only when the table is empty.
- No network calls, real ERP exports, or external data are used.

## KPI definitions

- Revenue: sum of `revenue_irr` over the selected inclusive date range.
- Sales volume: sum of `units_sold` over the selected inclusive date range.
- Production: sum of `production_units` over the selected inclusive date range.
- Scrap rate: sum of `scrap_units` divided by sum of `production_units`, multiplied by 100.
- Latest inventory: sum of `inventory_units` on the selected range's end date.
- Top product: product with the largest sum of `units_sold` in the selected range.

The current data is demonstration-only. Do not use these values for operational decisions.
