# Project Guidance: Data Ingestion Pipeline

## Overview
This project ingests all CSV files from the `input/` directory, cleans the data, and loads it into a PostgreSQL database (schema: `raw`, table name matches the CSV filename). Logging is enabled for traceability and troubleshooting.

## Project Structure

- `pipeline.py` — Orchestrates the end-to-end pipeline for all CSVs in `input/`.
- `extract.py` — Extracts and validates CSV data.
- `transform.py` — Cleans and transforms data.
- `load.py` — Loads data into PostgreSQL (`raw."TableName"`).
- `requirements.txt` — Lists required Python packages.
- `pipeline.log` — Log file for all pipeline runs.
- `input/` — Place your `.csv` files here for ingestion.

## Setup

1. **Install dependencies:**
    
    pip install -r requirements.txt

2. **Prepare PostgreSQL:**
   - Ensure a local PostgreSQL server is running.
   - Default credentials:
     - Database: `postgres`
     - User: `postgres`
     - Password: `sapient`
     - Host: `localhost`
     - Port: `5432`
   - The pipeline will auto-create the `raw` schema if it does not exist.

3. **Add input files:**
   - Place all `.csv` files to be ingested in the `input/` directory.

## Running the Pipeline

    
    python pipeline.py

- The script will process each `.csv` file in `input/`, creating a table in the `raw` schema named after the file (without extension).

## Configuration

- Override PostgreSQL connection settings via environment variables:
  - `PG_DB_NAME`, `PG_USER`, `PG_PASSWORD`, `PG_HOST`, `PG_PORT`
- Example (Windows CMD):

        set PG_PASSWORD=yourpassword
        python pipeline.py

## Error Handling & Logs

- All errors and progress are logged to `pipeline.log`.
- Common errors:
  - **Input file does not exist:** No `.csv` files in `input/`.
  - **Incorrect format of the table:** CSV headers missing or empty.
  - **Simulated connection error:** Randomly triggered to test error handling (retry if encountered).

## Troubleshooting

- Check `pipeline.log` for detailed error messages.
- Ensure PostgreSQL is running and accessible.
- Validate your CSV files have proper headers and data.

## Extending

- Add new extract/transform/load scripts for other formats or destinations.
- Adjust schema/table naming logic in `pipeline.py` and `load.py` as needed.

## Security

- Do not hard-code sensitive credentials; use environment variables.
- Review logs for sensitive data before sharing.

---

**For more details, see:**  
- [pipeline.py](CaravanW1/pipeline.py)
- [extract.py](CaravanW1/extract.py)
- [transform.py](CaravanW1/transform.py)
- [load.py](CaravanW1/load.py)