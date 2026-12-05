from unittest.mock import MagicMock

import pandas as pd
import pytest

from etl.pipeline import clean, extract, load, load_database, run_pipeline, summarize


@pytest.fixture(autouse=True)
def no_real_database(monkeypatch):
    """Keep tests independent of any database settings."""
    monkeypatch.delenv("DB_HOST", raising=False)


COUNTRIES = pd.DataFrame({"code": ["US", "NA"], "name": ["United States", "Namibia"]})


def make_airports(rows):
    return pd.DataFrame(rows, columns=["id", "type", "iso_country"])


def test_extract_keeps_namibia_code(tmp_path):
    """One input row is read, and the code NA stays as text."""
    path = tmp_path / "a.csv"
    path.write_text("id,type,iso_country\n1,large_airport,NA\n")
    df = extract(path, ["id", "type", "iso_country"])
    assert df.to_dict("records") == [
        {"id": "1", "type": "large_airport", "iso_country": "NA"}
    ]


def test_extract_missing_column_raises(tmp_path):
    """A file without iso_country gives a clear error."""
    path = tmp_path / "a.csv"
    path.write_text("id,type\n1,large_airport\n")
    with pytest.raises(ValueError, match="iso_country"):
        extract(path, ["id", "type", "iso_country"])


def test_summarize_filters_joins_and_counts():
    """Two large US airports count as 2; the small one is excluded."""
    airports = make_airports(
        [["1", "large_airport", "US"], ["2", "large_airport", "US"], ["3", "small_airport", "US"]]
    )
    result = summarize(airports, COUNTRIES, "large_airport")
    assert result.to_dict("records") == [
        {"country_code": "US", "country_name": "United States", "airport_count": 2}
    ]


def test_clean_rejects_duplicate_blank_and_unknown():
    """Only the first copy of id 1 survives."""
    airports = make_airports(
        [["1", "large_airport", "US"], ["1", "large_airport", "US"],
         ["2", "large_airport", ""], ["3", "large_airport", "QQ"]]
    )
    assert clean(airports, COUNTRIES)["id"].tolist() == ["1"]


def test_load_saves_expected_fields_and_values(tmp_path):
    """The saved CSV has the exact header and row."""
    out = tmp_path / "new_folder" / "out.csv"
    load(pd.DataFrame({"country_code": ["US"], "airport_count": [2]}), out)
    assert out.read_text().splitlines() == ["country_code,airport_count", "US,2"]


def test_complete_pipeline(tmp_path):
    """Two files in, one summary row out, with one rejected record."""
    airports = tmp_path / "airports.csv"
    airports.write_text("id,type,iso_country\n1,large_airport,NA\n2,large_airport,\n")
    countries = tmp_path / "countries.csv"
    countries.write_text("code,name\nNA,Namibia\n")
    out = tmp_path / "out.csv"
    metrics = run_pipeline(airports, countries, out)
    assert out.read_text().splitlines() == [
        "country_code,country_name,airport_count",
        "NA,Namibia,1",
    ]
    assert metrics["records_read"] == 2
    assert metrics["records_rejected"] == 1
    assert metrics["rows_written"] == 1


def test_load_database_inserts_rows():
    """One summary row is inserted and committed (fake connection)."""
    connection = MagicMock()
    df = pd.DataFrame(
        {"country_code": ["US"], "country_name": ["United States"], "airport_count": [2]}
    )
    load_database(df, connection)
    cursor = connection.cursor.return_value.__enter__.return_value
    assert cursor.executemany.call_args.args[1] == [("US", "United States", 2)]
    connection.commit.assert_called_once()
