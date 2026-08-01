# Business schema — sales.duckdb

## Date range covered
The `sales` table **only contains data from 2024-01-01 to 2026-06-30**.
There are NO records for 2023 or earlier years. If a question asks to
compare against 2023 (or any year outside this range), the query will
correctly return zero rows/zeros for that year — this does NOT mean sales
were zero, it means the year is outside the dataset's range. Do not report
this as an anomaly or inconsistency to investigate; report it explicitly
as "no data available for that period".

## Table: `sales` (grain: daily transaction by region/product)

| Column | Type | Description |
|---|---|---|
| date | DATE | Date of sale |
| year | INT | Year |
| quarter | VARCHAR | Fiscal quarter: "Q1".."Q4" |
| region | VARCHAR | One of: LATAM-North, LATAM-South, US-East, US-West, EMEA |
| product | VARCHAR | One of: Industrial-A, Industrial-B, Consumer-A, Consumer-B |
| units_sold | FLOAT | Units sold that day |
| revenue | FLOAT | Revenue in USD |

## View: `sales_quarterly` (aggregated by quarter)

| Column | Type | Description |
|---|---|---|
| year, quarter, region, product | — | Same as above |
| total_units | FLOAT | Sum of units for the quarter |
| total_revenue | FLOAT | Sum of revenue for the quarter |

## Business hierarchies
- **Region → product line**: "Industrial-*" are high-unit-value B2B products;
  "Consumer-*" are low-unit-value, high-volume B2C products.
- **Typical comparisons**: quarter vs. same quarter prior year (YoY, only
  if both years are within the 2024-2026 range), or vs. prior quarter (QoQ).

This document is injected into the Data Worker's prompt so it generates
valid SQL without hallucinating columns or tables that don't exist
(schema grounding).
