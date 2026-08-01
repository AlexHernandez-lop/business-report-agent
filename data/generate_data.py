"""
Generates a synthetic sales dataset with:
- Normal trend and seasonality
- A "hidden event": ~18% drop in the LATAM-North region in Q3
  (simulates a supply chain disruption) that the multi-agent system
  must discover by cross-referencing data + news.

Usage:
    python data/generate_data.py
Produces: data/sales.duckdb
"""

import duckdb
import numpy as np
import pandas as pd
from faker import Faker
from datetime import date, timedelta

fake = Faker()
np.random.seed(42)

REGIONS = ["LATAM-North", "LATAM-South", "US-East", "US-West", "EMEA"]
PRODUCTS = {
    "Industrial-A": 5200,
    "Industrial-B": 3100,
    "Consumer-A": 850,
    "Consumer-B": 420,
}

START = date(2024, 1, 1)
END = date(2026, 6, 30)

def daterange(start, end):
    days = (end - start).days
    for i in range(days + 1):
        yield start + timedelta(days=i)

rows = []
for d in daterange(START, END):
    quarter = (d.month - 1) // 3 + 1
    year = d.year
    seasonality = 1.0 + 0.15 * np.sin((d.timetuple().tm_yday / 365) * 2 * np.pi)

    for region in REGIONS:
        for product, base_price in PRODUCTS.items():
            base_units = np.random.poisson(lam=8) * seasonality

            # General growth trend ~12% annual
            years_elapsed = (d - START).days / 365
            growth = 1.0 + 0.12 * years_elapsed

            # --- HIDDEN EVENT ---
            # 18% drop in LATAM-North, Q3 2025, Industrial products only
            # (simulates a component supplier disruption)
            disruption = 1.0
            if (
                region == "LATAM-North"
                and year == 2025
                and quarter == 3
                and product.startswith("Industrial")
            ):
                disruption = 0.62  # sharp drop

            units = max(0, base_units * growth * disruption)
            noise = np.random.normal(1.0, 0.05)
            revenue = units * base_price * noise

            if units > 0:
                rows.append(
                    {
                        "date": d,
                        "year": year,
                        "quarter": f"Q{quarter}",
                        "region": region,
                        "product": product,
                        "units_sold": round(units, 1),
                        "revenue": round(revenue, 2),
                    }
                )

df = pd.DataFrame(rows)

con = duckdb.connect("data/sales.duckdb")
con.execute("DROP TABLE IF EXISTS sales")
con.execute("CREATE TABLE sales AS SELECT * FROM df")
con.execute("""
    CREATE OR REPLACE VIEW sales_quarterly AS
    SELECT year, quarter, region, product,
           SUM(units_sold) AS total_units,
           SUM(revenue) AS total_revenue
    FROM sales
    GROUP BY year, quarter, region, product
""")

print(f"Rows generated: {len(df)}")
print("Database created at data/sales.duckdb")
print("\nHidden event to test the system: try asking something like")
print('  "Why did industrial product sales drop in LATAM-North in Q3 2025?"')
con.close()
