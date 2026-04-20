import os
import logging
import random
import psycopg2
from psycopg2 import sql


class SimulatedConnectionError(Exception):
    pass


class SchemaValidationError(Exception):
    pass


def validate_table_schema(cur, schema_name, table_name, expected_columns):
    """
    Validate that table exists and has the expected columns.
    
    Returns:
        tuple: (exists: bool, columns_match: bool, actual_columns: list)
    """
    # Check if table exists
    cur.execute(
        """
        SELECT EXISTS (
            SELECT FROM information_schema.tables 
            WHERE table_schema = %s AND table_name = %s
        )
        """,
        (schema_name, table_name)
    )
    table_exists = cur.fetchone()[0]
    
    if not table_exists:
        return False, False, []
    
    # Get actual columns
    cur.execute(
        """
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_schema = %s AND table_name = %s
        ORDER BY ordinal_position
        """,
        (schema_name, table_name)
    )
    actual_columns = [row[0] for row in cur.fetchall()]
    
    # Check if columns match
    columns_match = set(expected_columns) == set(actual_columns)
    
    return table_exists, columns_match, actual_columns


def load_to_postgres(
    rows, 
    db_name, 
    user, 
    password, 
    host, 
    port=5432, 
    table_name="ingested_data",
    enable_dev_mode=False,
    validate_schema=True
):
    """
    Loads data into a PostgreSQL table in the 'raw' schema.
    
    Args:
        rows: List of dictionaries to load
        db_name: Database name
        user: Database user
        password: Database password
        host: Database host
        port: Database port
        table_name: Target table name
        enable_dev_mode: If True, drop and recreate table on schema mismatch
        validate_schema: If True, validate schema before insert
    """
    if not rows:
        logging.warning("No data to load.")
        return
    
    # Simulated connection error (10% chance) - for testing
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
        
        # Extract columns from first row
        columns = list(rows[0].keys())
        logging.info("Data columns to load: %s", columns)
        
        # Ensure the 'raw' schema exists
        cur.execute('CREATE SCHEMA IF NOT EXISTS raw')
        
        # Validate existing schema if requested
        if validate_schema:
            table_exists, columns_match, actual_columns = validate_table_schema(
                cur, 'raw', table_name, columns
            )
            
            if table_exists and not columns_match:
                logging.warning(
                    "Schema mismatch detected for table raw.%s. Expected columns: %s, Actual columns: %s",
                    table_name, columns, actual_columns
                )
                
                if enable_dev_mode:
                    logging.info("Dev mode enabled. Dropping and recreating table raw.%s", table_name)
                    cur.execute(
                        sql.SQL('DROP TABLE IF EXISTS {}.{} CASCADE').format(
                            sql.Identifier('raw'),
                            sql.Identifier(table_name)
                        )
                    )
                    conn.commit()
                else:
                    error_msg = (
                        f"Schema mismatch for table raw.{table_name}. "
                        f"Expected: {columns}, Actual: {actual_columns}. "
                        f"Enable dev_mode to auto-fix or manually drop the table."
                    )
                    logging.error(error_msg)
                    raise SchemaValidationError(error_msg)
        
        # Create table if not exists (with proper comma-separated columns)
        col_defs = ", ".join([f"{col} TEXT" for col in columns])
        create_table_sql = sql.SQL('CREATE TABLE IF NOT EXISTS {}.{} ({})').format(
            sql.Identifier('raw'),
            sql.Identifier(table_name),
            sql.SQL(col_defs)
        )
        
        logging.info("Creating table if not exists: raw.%s", table_name)
        cur.execute(create_table_sql)
        conn.commit()
        
        # Insert data into raw."TableName"
        insert_query = sql.SQL('INSERT INTO {}.{} ({}) VALUES ({})').format(
            sql.Identifier('raw'),
            sql.Identifier(table_name),
            sql.SQL(', ').join(map(sql.Identifier, columns)),
            sql.SQL(', ').join(sql.Placeholder() * len(columns))
        )
        
        # Prepare data tuples
        data_tuples = [tuple(row[col] for col in columns) for row in rows]
        
        logging.info("Inserting %d rows into raw.%s", len(data_tuples), table_name)
        cur.executemany(insert_query, data_tuples)
        conn.commit()
        
        cur.close()
        conn.close()
        
        logging.info("Successfully loaded %d rows into PostgreSQL %s:raw.%s", len(rows), db_name, table_name)

    except SimulatedConnectionError:
        raise
    except SchemaValidationError:
        raise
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
    enable_dev = os.environ.get("ENABLE_AUTO_SCHEMA_FIX", "false").lower() == "true"
    
    if len(sys.argv) < 2:
        logging.error("Usage: python load.py <input_json> [table_name]")
        exit(1)
    
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        rows = json.load(f)
    
    table_name = sys.argv[2] if len(sys.argv) > 2 else "ingested_data"
    
    load_to_postgres(
        rows, db_name, db_user, db_password, db_host, db_port, 
        table_name=table_name,
        enable_dev_mode=enable_dev,
        validate_schema=True
    )
