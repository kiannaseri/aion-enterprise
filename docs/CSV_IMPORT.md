# Read-only CSV Import Preview

## Purpose

This endpoint is a safe first step for evaluating an ERP export against the AION data contract. It validates and summarizes a CSV in memory only. It does not insert, update, or save uploaded rows.

## API

- Method: `POST /api/import/preview`
- Content-Type: `text/csv`
- Maximum body: 5 MB
- Maximum data rows: 10,000
- Encoding: UTF-8 (UTF-8 BOM is accepted)
- Preview: first 10 valid rows only

## Exact column order

```csv
operation_date,region,product,units_sold,revenue_irr,production_units,scrap_units,inventory_units
2026-01-01,North,Black Tea 500g,10,1000,12,1,20
2026-01-02,South,Green Tea 200g,20,2000,25,2,30
```

All numeric values must be non-negative integers. Dates must use ISO `YYYY-MM-DD`. The combination of date, region, and product must be unique. Scrap units cannot exceed production units. Formula-like cells, oversized values, extra columns, missing cells, invalid UTF-8, and duplicate records are rejected.

## Example PowerShell request

```powershell
$csv = Get-Content .\export.csv -Raw
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/import/preview -Method Post -ContentType "text/csv" -Body $csv
```

## Important limitations

- The endpoint is a validator and preview only, not an ERP integration.
- The API returns `persisted: false`; uploaded data is not saved or merged into the SQLite database.
- The current REST API is intended for local synthetic-data testing. Do not expose it publicly with real data before authentication, rate limiting, and privacy review.
- The exact schema is a provisional AION contract. Confirm the real ERP export columns and business definitions before adapting or importing production data.
