# Penguin ETL Pipeline

A containerized ETL pipeline that reads the Palmer Penguins dataset, cleans it, and saves the average body mass (kg) for each species and island.

## What it does

| Stage | What happens |
|---|---|
| **Extract** | Reads `data/penguins.csv` (344 rows). The text `NA` becomes a real missing value, and the pipeline fails with a clear error if expected columns are missing. |
| **Transform** | (1) Rejects rows with missing or non-positive `body_mass_g`, or a missing species or island. (2) Converts grams to kilograms (`body_mass_kg`). (3) Summarizes penguin count and average body mass by species and island. |
| **Load** | Writes `penguin_summary.csv` and `run_metrics.json` to the output folder. |

Duplicates are deliberately not removed: the dataset has no ID column, so identical rows can be different penguins.

## Architecture

![Architecture diagram](assets/architecture.png)

The input sample is baked into the image at `/app/data`. The `output/` folder is mounted from the host, so results remain after the container exits.

## Data source

Palmer Penguins, `penguins.csv` from the [palmerpenguins](https://github.com/allisonhorst/palmerpenguins) project, stored unchanged in `data/penguins.csv` (344 rows, 8 columns).

## Requirements

Docker. Nothing else is needed on the host to run the pipeline or the tests.

## Build

```bash
git clone https://github.com/ate9ra/penguin-etl.git
cd penguin-etl
docker build -t penguin-etl .
```

## Run the pipeline

```bash
docker run --rm -v "$(pwd)/output:/app/output" penguin-etl
```

Results are saved in `output/` on your machine:

- `output/penguin_summary.csv`: the result (an example is committed in this repo)
- `output/run_metrics.json`: run metrics (changes every run)

Expected `output/penguin_summary.csv`:

```csv
species,island,penguin_count,avg_body_mass_kg
Adelie,Biscoe,44,3.71
Adelie,Dream,56,3.688
Adelie,Torgersen,51,3.706
Chinstrap,Dream,68,3.733
Gentoo,Biscoe,123,5.076
```

## Run the tests

```bash
docker run --rm penguin-etl python -m pytest -v
```

8 tests cover extraction, transformation, invalid or missing data, loading, and the complete pipeline. The command exits with a nonzero status if any test fails.

## Configuration

No environment variables are required. Optional command-line arguments (defaults shown):

```bash
docker run --rm -v "$(pwd)/output:/app/output" penguin-etl \
  python -m src.etl --input data/penguins.csv --output-dir output
```

## Extra credit

### Run metrics

Each run writes `output/run_metrics.json` and prints it:

```json
{
  "records_read": 344,
  "records_rejected": 2,
  "records_written": 5,
  "elapsed_seconds": 0.018
}
```

`records_written` is the number of rows in the summary file, not the number of penguins.

### Published image on GitHub Container Registry

The image is public and runs without building (tag `v1.0.0`):

```bash
docker run --rm ghcr.io/ate9ra/penguin-etl:v1.0.0
```

The image is built for `linux/amd64`. On an Apple-silicon Mac, add `--platform linux/amd64`. To keep the results, add `-v "$(pwd)/output:/app/output"`.

### Cloud run on AWS EC2

The published image was run on an Amazon Linux 2023 EC2 instance (`t3.micro`, us-east-1) with this command, writing output to a mounted folder:

```bash
sudo docker run --rm -v ~/output:/app/output ghcr.io/ate9ra/penguin-etl:v1.0.0
```

Evidence:

1. [Instance running, 3/3 status checks passed](assets/ec2/01-instance-running.png)
2. [Image pulled and pipeline run, with metrics](assets/ec2/02-docker-run.png)
3. [Saved output files on the instance](assets/ec2/03-saved-output.png)

The instance was terminated after the run.

## Project structure

```
data/penguins.csv        sample input
src/etl.py               extract, transform, load, run_pipeline, main
tests/test_etl.py        automated tests
assets/                  architecture diagram and EC2 evidence
output/                  results (mounted from the host)
Dockerfile               container definition
requirements.txt         Python dependencies
```
