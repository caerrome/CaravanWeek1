import os
import logging
import sys
from extract import extract_csv, TableFormatError
from transform import clean_data
from load import load_to_postgres, SimulatedConnectionError


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler("pipeline.log", mode="a", encoding="utf-8"),
            logging.StreamHandler(sys.stdout)
        ]
    )

def get_table_name_from_path(input_path):
    """Returns the filename (without extension) as the table name."""
    return os.path.splitext(os.path.basename(input_path))[0]


def main():
    setup_logging()
    input_dir = os.path.join(os.getcwd(), "input")
    if not os.path.isdir(input_dir):
        logging.error("Input directory does not exist: %s", input_dir)
        sys.exit(1)

    csv_files = [os.path.join(input_dir, f) for f in os.listdir(input_dir) if f.lower().endswith(".csv")]
    if not csv_files:
        logging.error("No CSV files found in input directory: %s", input_dir)
        sys.exit(1)

    db_name = os.environ.get("PG_DB_NAME", "postgres")
    db_user = os.environ.get("PG_USER", "postgres")
    db_password = os.environ.get("PG_PASSWORD", "sapient")
    db_host = os.environ.get("PG_HOST", "localhost")
    db_port = int(os.environ.get("PG_PORT", "5432"))

    for input_path in csv_files:
        table_name = get_table_name_from_path(input_path)
        try:
            # Extract
            data = extract_csv(input_path)
            # Transform
            cleaned = clean_data(data)
            # Load to PostgreSQL, with simulated connection error
            load_to_postgres(
                cleaned,
                db_name=db_name,
                user=db_user,
                password=db_password,
                host=db_host,
                port=db_port,
                table_name=table_name
            )
            logging.info("Pipeline completed successfully for file: %s (Table: %s)", input_path, table_name)
        except FileNotFoundError as e:
            logging.exception("Pipeline failed: Input file does not exist: %s", input_path)
        except TableFormatError as e:
            logging.exception("Pipeline failed: Incorrect format of the table in file: %s", input_path)
        except SimulatedConnectionError as e:
            logging.exception("Pipeline failed: Simulated connection error for file: %s", input_path)
        except Exception as e:
            logging.exception("Pipeline failed for file %s: %s", input_path, e)




if __name__ == "__main__":
    main()
