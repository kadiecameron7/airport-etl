"""ETL pipeline: count airports of one type in each country."""

import argparse
import os
import time
from pathlib import Path
import pandas as pd

AIRPORT_COLUMNS = ["id", "type", "iso_country"]
COUNTRY_COLUMNS = ["code", "name"]

def extract(path, required_columns):
    """Read a CSV as text and confirm columns exist."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = [c for c in required_columns if c not in df.columns] # search for missing data
    if missing:
        raise ValueError(f"{path} is missing columns: {missing}")
    return df

def clean(airports, countries):
    """Drop repeated airport ids and rows without a known country code."""
    unique = airports.drop_duplicates(subset="id") # drop duplicates
    return unique[unique["iso_country"].isin(countries["code"])] # return unique airports

def summarize(airports, countries, airport_type):
    """Filter by type, join country names, and count airports per country."""
    selected = airports[airports["type"] == airport_type]
    names = countries[COUNTRY_COLUMNS].rename(columns={"name": "country_name"})
    joined = selected.merge(names, left_on="iso_country", right_on="code", validate="many_to_one")
    counts = joined.groupby(["code", "country_name"], as_index=False).size()
    counts = counts.rename(columns={"code": "country_code", "size": "airport_count"})
    return counts.sort_values(
        ["airport_count", "country_code"], ascending=[False, True]).reset_index(drop=True)

def load(df, output_path):
    """Save the summary as CSV, create folder if needed."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True) # create folder if it doesn't exist
    df.to_csv(output_path, index=False)

def load_database(df, connection):
    """Replace the airport_counts table with summary rows."""
    rows = [
        (r.country_code, r.country_name, int(r.airport_count))
        for r in df.itertuples()
        ]
    with connection.cursor() as cursor:
        cursor.execute("DROP TABLE IF EXISTS airport_counts")
        cursor.execute(
            "CREATE TABLE airport_counts ("
            "country_code VARCHAR(2) PRIMARY KEY, "
            "country_name VARCHAR(255), airport_count INT)"
            )
        cursor.executemany("INSERT INTO airport_counts VALUES (%s, %s, %s)", rows)
    connection.commit()

def connect_from_env():
    """Open a MySQL connection using credentials from environment variables."""
    import pymysql
    return pymysql.connect(
        host=os.environ["DB_HOST"],
        user=os.environ["DB_USER"],
        password=os.environ["MYSQL_ROOT_PASSWORD"],
        database=os.environ["MYSQL_DATABASE"],
        charset="utf8mb4",
        )

def run_pipeline(airports_path, countries_path, output_path, airport_type="large_airport"):
    """Run all stages and return run metrics."""
    start = time.perf_counter()
    airports = extract(airports_path, AIRPORT_COLUMNS)
    countries = extract(countries_path, COUNTRY_COLUMNS)
    cleaned = clean(airports, countries)
    summary = summarize(cleaned, countries, airport_type)
    load(summary, output_path)
    if os.environ.get("DB_HOST"):
        connection = connect_from_env()
        try:
            load_database(summary, connection)
        finally:
            connection.close()
        print("Loaded into MySQL table: airport_counts")
    return {
        "records_read": len(airports),
        "records_rejected": len(airports) - len(cleaned),
        "rows_written": len(summary),
        "elapsed_seconds": round(time.perf_counter() - start, 3),
    }

def main():
    """Parse command-line options, run pipeline, and print metrics."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--airports", default="data/airports.csv")
    parser.add_argument("--countries", default="data/countries.csv")
    parser.add_argument("--output", default="output/airport_counts.csv")
    parser.add_argument("--type", default="large_airport")
    args = parser.parse_args()
    metrics = run_pipeline(args.airports, args.countries, args.output, args.type)
    for name, value in metrics.items():
        print(f"{name}: {value}")
    print(f"saved: {args.output}")

if __name__ == "__main__":
    main()
