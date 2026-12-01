"""Tests for the penguin ETL pipeline."""

import pandas as pd
import pytest

from src.etl import (
    EXPECTED_COLUMNS,
    add_body_mass_kg,
    extract,
    load,
    reject_invalid_rows,
    run_pipeline,
    transform,
)

SAMPLE_CSV = """species,island,bill_length_mm,bill_depth_mm,flipper_length_mm,body_mass_g,sex,year
Adelie,Torgersen,39.1,18.7,181,3750,male,2007
Adelie,Torgersen,39.5,17.4,186,3250,female,2007
Gentoo,Biscoe,46.1,13.2,211,4500,female,2007
Gentoo,Biscoe,NA,NA,NA,NA,NA,2007
Chinstrap,Dream,46.5,17.9,192,3500,female,2007
"""

EXPECTED_SUMMARY_LINES = [
    "species,island,penguin_count,avg_body_mass_kg",
    "Adelie,Torgersen,2,3.5",
    "Chinstrap,Dream,1,3.5",
    "Gentoo,Biscoe,1,4.5",
]


@pytest.fixture
def sample_csv(tmp_path):
    """Write the fixed sample to a temp file and return its path."""
    path = tmp_path / "sample_penguins.csv"
    path.write_text(SAMPLE_CSV)
    return path


# --- 1. Extraction ---------------------------------------------------------

def test_extract_returns_expected_rows_and_fields(sample_csv):
    """5 data rows and the 8 expected columns; first penguin weighs 3750 g."""
    df = extract(sample_csv)
    assert len(df) == 5
    assert list(df.columns) == EXPECTED_COLUMNS
    assert df.loc[0, "body_mass_g"] == 3750
    assert pd.isna(df.loc[3, "body_mass_g"])  # "NA" text became a real missing value


# --- 2. Transformation -----------------------------------------------------

def test_add_body_mass_kg_converts_grams_to_kilograms(sample_csv):
    """3750 g -> 3.75 kg."""
    df = add_body_mass_kg(extract(sample_csv))
    assert df.loc[0, "body_mass_kg"] == pytest.approx(3.75)


def test_transform_summarizes_count_and_average_mass(sample_csv):
    """Two Adelie (3.75 kg, 3.25 kg) average 3.5; Gentoo 4.5; Chinstrap 3.5."""
    summary, rejected = transform(extract(sample_csv))
    assert rejected == 1
    assert summary["species"].tolist() == ["Adelie", "Chinstrap", "Gentoo"]
    assert summary["penguin_count"].tolist() == [2, 1, 1]
    assert summary["avg_body_mass_kg"].tolist() == [3.5, 3.5, 4.5]


# --- 3. Invalid or missing data -------------------------------------------

def test_row_with_missing_body_mass_is_rejected(sample_csv):
    """The all-NA Gentoo row is dropped and counted; 4 valid rows remain."""
    valid, rejected = reject_invalid_rows(extract(sample_csv))
    assert rejected == 1
    assert len(valid) == 4
    assert valid["body_mass_g"].notna().all()


def test_non_positive_body_mass_is_rejected():
    """A body mass of 0 or below is invalid and rejected."""
    df = pd.DataFrame(
        {
            "species": ["Adelie", "Adelie"],
            "island": ["Dream", "Dream"],
            "body_mass_g": [3000.0, -5.0],
        }
    )
    valid, rejected = reject_invalid_rows(df)
    assert rejected == 1
    assert valid["body_mass_g"].tolist() == [3000.0]


def test_extract_raises_clear_error_when_columns_missing(tmp_path):
    """A file without the expected columns fails with a ValueError."""
    bad = tmp_path / "bad.csv"
    bad.write_text("species,island\nAdelie,Dream\n")
    with pytest.raises(ValueError, match="missing columns"):
        extract(bad)


# --- 4. Loading ------------------------------------------------------------

def test_load_saves_expected_fields_and_values(tmp_path):
    """The saved CSV has the summary columns and values, in a new folder."""
    summary = pd.DataFrame(
        {
            "species": ["Adelie"],
            "island": ["Dream"],
            "penguin_count": [2],
            "avg_body_mass_kg": [3.5],
        }
    )
    path = load(summary, tmp_path / "new_output_dir")

    saved = pd.read_csv(path)
    assert list(saved.columns) == [
        "species", "island", "penguin_count", "avg_body_mass_kg",
    ]
    assert saved.loc[0, "penguin_count"] == 2
    assert saved.loc[0, "avg_body_mass_kg"] == 3.5


# --- 5. Complete pipeline --------------------------------------------------

def test_full_pipeline_produces_expected_output_file(sample_csv, tmp_path):
    """Extract  transform load on the sample gives the exact 3-row summary."""
    out_dir = tmp_path / "out"
    metrics = run_pipeline(sample_csv, out_dir)

    lines = (out_dir / "penguin_summary.csv").read_text().splitlines()
    assert lines == EXPECTED_SUMMARY_LINES
    assert metrics["records_read"] == 5
    assert metrics["records_rejected"] == 1
    assert metrics["records_written"] == 3
