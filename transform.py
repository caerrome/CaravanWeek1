import logging

def clean_data(rows):
    """Basic data cleaning: trims whitespace and drops empty rows."""
    cleaned = []
    for row in rows:
        clean_row = {k: v.strip() if isinstance(v, str) else v for k, v in row.items()}
        if any(clean_row.values()):
            cleaned.append(clean_row)
    logging.info(f"Transformed {len(rows)} rows to {len(cleaned)} cleaned rows")
    return cleaned

if __name__ == "__main__":
    import json
    import sys
    logging.basicConfig(level=logging.INFO)
    if len(sys.argv) < 2:
        logging.error("Usage: python transform.py <input_json>")
        exit(1)
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        rows = json.load(f)
    cleaned = clean_data(rows)
    print(json.dumps(cleaned, ensure_ascii=False, indent=2))