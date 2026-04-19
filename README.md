# Data Ingestion Pipeline (Scripts Only)

## Overview
- Extracts data from a CSV file, cleans/transforms it, and loads it into a SQLite database.
- All configuration via environment variables.
- No frameworks; pure Python scripts for portability and clarity.

## Usage

### 1. Set environment variables:
- `INGEST_INPUT_PATH`: Path to input CSV file.
- `INGEST_DB_PATH`: Path to SQLite DB (default: `ingest.db`).

### 2. Run the pipeline:
    
    python pipeline.py

### 3. Validate output:
- Check logs for success.
- Inspect the SQLite DB for the ingested table.

## Sample Input

    input.csv:
    
        name,age,city
        Alice,30,London
        Bob, ,Paris

## Sample Output

- Table `ingested_data` in the SQLite DB with cleaned rows.

## Security & Best Practices

- All paths/config via env vars.
- No hard-coded secrets.
- Input is validated for existence.
- Logging is used for observability.

## Extending

- Add new extract/transform/load scripts for other formats or targets.