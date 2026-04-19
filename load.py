import os
import logging
import random
import psycopg2
from psycopg2 import sql



class SimulatedConnectionError(Exception):
    pass


def load_to_postgres(rows, db_name, user, password, host, port=5432, table_name="ingested_data"):
    """Loads data into a PostgreSQL table in the 'raw' schema. Simulates connection error for demonstration."""

    if not rows:
        logging.warning("No data to load.")
        return
    # Simulated connection error (10% chance)
    if random.random() < 0.1:
        logging.error("Simulated connection error to PostgreSQL at %s", host)
        raise SimulatedConnectionError(f"Simulated connection error to PostgreSQL at {host}")
    try:
        conn = psycopg2.connect(
            dbname=db_name,
            user=user,
            password=password,
            host=host,
            port=port
        )
        cur = conn.cursor()
        columns = list(rows[0].keys())
        col_defs = ", ".join([f"{col} TEXT" for col in columns])
        # Ensure the 'raw' schema exists
        cur.execute('CREATE SCHEMA IF NOT EXISTS raw')
        # Create table in the 'raw' schema if not exists
        cur.execute(
            sql.SQL('CREATE TABLE IF NOT EXISTS {}.{} ({})').format(
                sql.Identifier('raw'),
                sql.Identifier(table_name),
                sql.SQL(col_defs)
            )
        )

        # Insert data into raw."TableName"
        insert_query = sql.SQL('INSERT INTO {}.{} ({}) VALUES ({})').format(
            sql.Identifier('raw'),
            sql.Identifier(table_name),
            sql.SQL(', ').join(map(sql.Identifier, columns)),
            sql.SQL(', ').join(sql.Placeholder() * len(columns))
        )

        cur.executemany(insert_query, [tuple(row[col] for col in columns) for row in rows])
        conn.commit()
        cur.close()
        conn.close()
        logging.info("Loaded %d rows into PostgreSQL %s:raw.%s", len(rows), db_name, table_name)

    except Exception as e:
        logging.exception("Failed to load data into PostgreSQL: %s", e)
        raise



if __name__ == "__main__":
    import json
    import sys
    logging.basicConfig(level=logging.INFO)
    # Use environment variables for credentials
    db_name = os.environ.get("PG_DB_NAME", "postgres")
    db_user = os.environ.get("PG_USER", "postgres")
    db_password = os.environ.get("PG_PASSWORD", "sapient")
    db_host = os.environ.get("PG_HOST", "localhost")
    db_port = int(os.environ.get("PG_PORT", "5432"))
    if len(sys.argv) < 2:
        logging.error("Usage: python load.py <input_json>")
        exit(1)
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        rows = json.load(f)
    load_to_postgres(rows, db_name, db_user, db_password, db_host, db_port)
