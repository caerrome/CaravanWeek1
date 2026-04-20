import os
import logging
import sys
import time
from extract_FIXED import extract_csv, TableFormatError
from transform import clean_data
from load_FIXED import load_to_postgres, SimulatedConnectionError, SchemaValidationError


def setup_logging(log_file="pipeline.log"):
    """Setup logging to both file and console."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(log_file, mode="a", encoding="utf-8"),
            logging.StreamHandler(sys.stdout)
        ]
    )


def get_table_name_from_path(input_path):
    """Returns the filename (without extension) as the table name."""
    return os.path.splitext(os.path.basename(input_path))[0]


def validate_input_path(input_path):
    """Validate that input file exists and is readable."""
    if not input_path:
        raise ValueError("Input path is None or empty")
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input file does not exist: {input_path}")
    if not os.path.isfile(input_path):
        raise ValueError(f"Input path is not a file: {input_path}")
    if not os.access(input_path, os.R_OK):
        raise PermissionError(f"Input file is not readable: {input_path}")
    return True


def retry_with_backoff(func, max_retries=3, initial_backoff=5, *args, **kwargs):
    """
    Retry a function with exponential backoff.
    
    Args:
        func: Function to retry
        max_retries: Maximum number of retry attempts
        initial_backoff: Initial backoff time in seconds
        *args, **kwargs: Arguments to pass to func
    
    Returns:
        Result of func if successful
    
    Raises:
        Last exception if all retries fail
    """
    last_exception = None
    
    for attempt in range(max_retries + 1):
        try:
            return func(*args, **kwargs)
        except SimulatedConnectionError as e:
            last_exception = e
            if attempt < max_retries:
                backoff_time = initial_backoff * (2 ** attempt)
                logging.warning(
                    "Connection error on attempt %d/%d: %s. Retrying in %d seconds...",
                    attempt + 1, max_retries + 1, e, backoff_time
                )
                time.sleep(backoff_time)
            else:
                logging.error("All retry attempts exhausted. Last error: %s", e)
        except Exception as e:
            # Don't retry on non-connection errors
            logging.error("Non-retryable error: %s", e)
            raise
    
    raise last_exception


def process_file(
    input_path, 
    db_name, 
    db_user, 
    db_password, 
    db_host, 
    db_port,
    enable_dev_mode=False,
    max_retries=3,
    retry_backoff=5
):
    """
    Process a single CSV file through the ETL pipeline.
    
    Returns:
        bool: True if successful, False otherwise
    """
    table_name = get_table_name_from_path(input_path)
    
    try:
        # Validate input
        validate_input_path(input_path)
        
        # Extract
        logging.info("Starting extraction for file: %s", input_path)
        data = extract_csv(input_path)
        
        if not data:
            logging.warning("No data extracted from file: %s. Skipping.", input_path)
            return False
        
        # Transform
        logging.info("Starting transformation for %d rows", len(data))
        cleaned = clean_data(data)
        
        if not cleaned:
            logging.warning("No data after transformation for file: %s. Skipping.", input_path)
            return False
        
        # Load to PostgreSQL with retry logic
        logging.info("Starting load to PostgreSQL (table: raw.%s)", table_name)
        
        def load_func():
            return load_to_postgres(
                cleaned,
                db_name=db_name,
                user=db_user,
                password=db_password,
                host=db_host,
                port=db_port,
                table_name=table_name,
                enable_dev_mode=enable_dev_mode,
                validate_schema=True
            )
        
        retry_with_backoff(load_func, max_retries=max_retries, initial_backoff=retry_backoff)
        
        logging.info(
            "✓ Pipeline completed successfully for file: %s (Table: raw.%s, Rows: %d)",
            input_path, table_name, len(cleaned)
        )
        return True
        
    except FileNotFoundError as e:
        logging.error("✗ Pipeline failed: Input file does not exist: %s", input_path)
        logging.exception(e)
        return False
    
    except ValueError as e:
        logging.error("✗ Pipeline failed: Invalid input: %s", e)
        logging.exception(e)
        return False
    
    except TableFormatError as e:
        logging.error("✗ Pipeline failed: Incorrect table format in file: %s", input_path)
        logging.exception(e)
        return False
    
    except SchemaValidationError as e:
        logging.error("✗ Pipeline failed: Schema validation error for file: %s", input_path)
        logging.exception(e)
        return False
    
    except SimulatedConnectionError as e:
        logging.error("✗ Pipeline failed: Connection error (all retries exhausted) for file: %s", input_path)
        logging.exception(e)
        return False
    
    except Exception as e:
        logging.error("✗ Pipeline failed for file %s: %s", input_path, e)
        logging.exception(e)
        return False


def main():
    """Main pipeline orchestration function."""
    setup_logging()
    
    logging.info("="*80)
    logging.info("Starting ETL Pipeline")
    logging.info("="*80)
    
    # Get configuration from environment variables
    input_dir = os.environ.get("INGEST_INPUT_DIR", os.path.join(os.getcwd(), "input"))
    db_name = os.environ.get("PG_DB_NAME", "postgres")
    db_user = os.environ.get("PG_USER", "postgres")
    db_password = os.environ.get("PG_PASSWORD", "sapient")
    db_host = os.environ.get("PG_HOST", "localhost")
    db_port = int(os.environ.get("PG_PORT", "5432"))
    enable_dev_mode = os.environ.get("ENABLE_AUTO_SCHEMA_FIX", "false").lower() == "true"
    max_retries = int(os.environ.get("MAX_RETRIES", "3"))
    retry_backoff = int(os.environ.get("RETRY_BACKOFF_SECONDS", "5"))
    
    logging.info("Configuration:")
    logging.info("  Input directory: %s", input_dir)
    logging.info("  Database: %s@%s:%s/%s", db_user, db_host, db_port, db_name)
    logging.info("  Dev mode (auto schema fix): %s", enable_dev_mode)
    logging.info("  Max retries: %d", max_retries)
    logging.info("  Retry backoff: %d seconds", retry_backoff)
    
    # Validate input directory
    if not os.path.isdir(input_dir):
        logging.error("Input directory does not exist: %s", input_dir)
        sys.exit(1)
    
    # Find CSV files
    csv_files = [
        os.path.join(input_dir, f) 
        for f in os.listdir(input_dir) 
        if f.lower().endswith(".csv")
    ]
    
    if not csv_files:
        logging.error("No CSV files found in input directory: %s", input_dir)
        sys.exit(1)
    
    logging.info("Found %d CSV file(s) to process: %s", len(csv_files), [os.path.basename(f) for f in csv_files])
    
    # Process each file
    results = {}
    for input_path in csv_files:
        logging.info("-" * 80)
        success = process_file(
            input_path,
            db_name=db_name,
            db_user=db_user,
            db_password=db_password,
            db_host=db_host,
            db_port=db_port,
            enable_dev_mode=enable_dev_mode,
            max_retries=max_retries,
            retry_backoff=retry_backoff
        )
        results[os.path.basename(input_path)] = success
    
    # Summary
    logging.info("="*80)
    logging.info("Pipeline Execution Summary")
    logging.info("="*80)
    
    successful = sum(1 for v in results.values() if v)
    failed = len(results) - successful
    
    for filename, success in results.items():
        status = "✓ SUCCESS" if success else "✗ FAILED"
        logging.info("  %s: %s", filename, status)
    
    logging.info("-" * 80)
    logging.info("Total files: %d | Successful: %d | Failed: %d", len(results), successful, failed)
    logging.info("="*80)
    
    # Exit with appropriate code
    if failed > 0:
        logging.warning("Pipeline completed with %d failure(s)", failed)
        sys.exit(1)
    else:
        logging.info("Pipeline completed successfully!")
        sys.exit(0)


if __name__ == "__main__":
    main()
