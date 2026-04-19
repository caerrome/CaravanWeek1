import csv
import logging


class TableFormatError(Exception):
    pass

def extract_csv(input_path):
    """Extracts data from a CSV file and checks for table format."""
    data = []
    with open(input_path, newline='', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        # Error: Incorrect format of the table (missing/empty headers)
        if not reader.fieldnames or any(f is None or f.strip() == "" for f in reader.fieldnames):
            logging.error("Incorrect format of the table: missing or empty headers in %s", input_path)
            raise TableFormatError(f"Incorrect format of the table: missing or empty headers in {input_path}")
        for row in reader:
            data.append(row)
    logging.info("Extracted %d rows from %s", len(data), input_path)
    return data


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    input_path = os.environ.get("INGEST_INPUT_PATH")
    if not input_path or not os.path.exists(input_path):
        logging.error("INGEST_INPUT_PATH env var not set or file does not exist.")
        exit(1)
    data = extract_csv(input_path)
    print(data)