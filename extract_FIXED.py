import csv
import logging
import codecs


class TableFormatError(Exception):
    pass


def detect_delimiter(file_path, sample_size=4096):
    """
    Auto-detect CSV delimiter using csv.Sniffer.
    Falls back to semicolon if detection fails.
    """
    try:
        with open(file_path, 'r', encoding='utf-8-sig') as f:
            sample = f.read(sample_size)
            sniffer = csv.Sniffer()
            delimiter = sniffer.sniff(sample).delimiter
            logging.info("Detected delimiter: %r for file %s", delimiter, file_path)
            return delimiter
    except Exception as e:
        logging.warning("Could not auto-detect delimiter for %s: %s. Trying common delimiters.", file_path, e)
        # Try common delimiters
        for delim in [',', ';', '\t', '|']:
            try:
                with open(file_path, 'r', encoding='utf-8-sig') as f:
                    reader = csv.reader(f, delimiter=delim)
                    first_row = next(reader)
                    if len(first_row) > 1:  # Valid multi-column CSV
                        logging.info("Using delimiter: %r for file %s", delim, file_path)
                        return delim
            except:
                continue
        # Default fallback
        logging.warning("Using default delimiter ',' for file %s", file_path)
        return ','


def strip_bom(text):
    """
    Remove BOM (Byte Order Mark) characters from text.
    """
    if text.startswith('﻿'):
        return text[1:]
    return text


def extract_csv(input_path, delimiter=None):
    """
    Extracts data from a CSV file with auto-detection of delimiter and BOM handling.
    
    Args:
        input_path: Path to CSV file
        delimiter: Optional explicit delimiter. If None, auto-detect.
    
    Returns:
        List of dictionaries representing rows
    """
    if delimiter is None:
        delimiter = detect_delimiter(input_path)
    
    data = []
    
    # Use utf-8-sig encoding to automatically handle BOM
    with open(input_path, newline='', encoding='utf-8-sig') as csvfile:
        reader = csv.DictReader(csvfile, delimiter=delimiter)
        
        # Clean fieldnames (strip BOM and whitespace)
        if reader.fieldnames:
            reader.fieldnames = [strip_bom(f.strip()) if f else f for f in reader.fieldnames]
        
        # Validate headers
        if not reader.fieldnames or any(f is None or f.strip() == "" for f in reader.fieldnames):
            logging.error("Incorrect format of the table: missing or empty headers in %s", input_path)
            raise TableFormatError(f"Incorrect format of the table: missing or empty headers in {input_path}")
        
        # Check for single-column header (might indicate wrong delimiter)
        if len(reader.fieldnames) == 1 and delimiter == ',':
            logging.warning(
                "Only one column detected with comma delimiter. Header: %s. "
                "This might indicate wrong delimiter. Re-trying auto-detection.",
                reader.fieldnames[0]
            )
            # Retry with auto-detection
            return extract_csv(input_path, delimiter=detect_delimiter(input_path))
        
        logging.info("CSV columns detected: %s", reader.fieldnames)
        
        for row_num, row in enumerate(reader, start=2):  # start=2 because row 1 is header
            # Clean row data (strip whitespace from values)
            cleaned_row = {k: v.strip() if isinstance(v, str) else v for k, v in row.items()}
            data.append(cleaned_row)
        
    logging.info("Extracted %d rows from %s (delimiter: %r)", len(data), input_path, delimiter)
    return data


if __name__ == "__main__":
    import os
    import sys
    
    logging.basicConfig(level=logging.INFO)
    
    if len(sys.argv) > 1:
        input_path = sys.argv[1]
    else:
        input_path = os.environ.get("INGEST_INPUT_PATH")
    
    if not input_path or not os.path.exists(input_path):
        logging.error("Input path not provided or file does not exist: %s", input_path)
        exit(1)
    
    data = extract_csv(input_path)
    print(f"Extracted {len(data)} rows")
    if data:
        print(f"Sample row: {data[0]}")
