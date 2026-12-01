"""ETL PIPELINE"""

import argparse
import json
import logging
import time
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

EXPECTED_COLUMNS = ["species", "island", "bill_length_mm", "bill_depth_mm",
    "flipper_length_mm", "body_mass_g", "sex", "year",]

OUTPUT_FILENAME = "penguin_summary.csv"
METRICS_FILENAME = "run_metrics.json"


def extract(input_path):
    """Read the CSV and return it as a DataFrame"""

    input_path = Path(input_path)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    # The file writes missing cells as the text "NA"; read those as real missing values
    df = pd.read_csv(input_path, na_values=["NA"])

    missing = set(EXPECTED_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"Input is missing columns: {sorted(missing)}")

    logger.info("Extracted %d rows from %s", len(df), input_path)
    return df


def reject_invalid_rows(df):
    """Drop rows we cannot use and report how many were rejected"""
    invalid = (
        df["body_mass_g"].isna()
        | (df["body_mass_g"] <= 0)
        | df["species"].isna()
        | df["island"].isna()
    )
    rejected_count = int(invalid.sum())
    logger.info("Rejected %d invalid rows", rejected_count)
    return df[~invalid].copy(), rejected_count


def add_body_mass_kg(df):
    """Add a body_mass_kg column converted from body_mass_g."""
    result = df.copy()
    result["body_mass_kg"] = result["body_mass_g"] / 1000
    return result


def summarize_by_species_island(df):
    """Return penguin count and average body mass per species and island."""
    summary = (
        df.groupby(["species", "island"], as_index=False)
        .agg(
            penguin_count=("body_mass_kg", "size"),
            avg_body_mass_kg=("body_mass_kg", "mean"),
        )
        .round({"avg_body_mass_kg": 3})
        .sort_values(["species", "island"])
        .reset_index(drop=True)
    )
    return summary


def transform(df):
    """Run all transformations. Returns (summary, rejected_count)."""
    valid, rejected_count = reject_invalid_rows(df)
    with_kg = add_body_mass_kg(valid)
    summary = summarize_by_species_island(with_kg)
    return summary, rejected_count


def load(summary, output_dir):
    """Save the summary as a CSV and returns the file path"""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / OUTPUT_FILENAME
    summary.to_csv(output_path, index=False)
    logger.info("Wrote %d rows to %s", len(summary), output_path)
    return output_path


def run_pipeline(input_path, output_dir):
    """Runs extract transform load and return run metrics"""
    start = time.perf_counter()

    df = extract(input_path)
    summary, rejected_count = transform(df)
    load(summary, output_dir)

    metrics = {
        "records_read": len(df),
        "records_rejected": rejected_count,
        "records_written": len(summary),
        "elapsed_seconds": round(time.perf_counter() - start, 3),
    }
    metrics_path = Path(output_dir) / METRICS_FILENAME
    metrics_path.write_text(json.dumps(metrics, indent=2) + "\n")
    return metrics


def main():
    """Command-line entry point"""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    parser = argparse.ArgumentParser(description="Penguin ETL pipeline")
    parser.add_argument("--input", default="data/penguins.csv")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()

    metrics = run_pipeline(args.input, args.output_dir)
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
