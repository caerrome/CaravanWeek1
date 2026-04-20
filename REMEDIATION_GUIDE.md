# Pipeline Error Remediation Guide

## Quick Fix Summary

The pipeline has **3 critical issues** that need to be fixed:

1. **CSV Delimiter Mismatch** - CSV files use semicolon (`;`) but code expects comma (`,`)
2. **BOM Character in CSV** - UTF-8 BOM (`﻿`) causing SQL syntax errors
3. **Malformed Database Table** - Previous failed runs created table with wrong schema

---

## Immediate Actions Required

### Step 1: Clean Up Database (CRITICAL)

**Problem:** The `raw.Customer` table has incorrect schema from previous failed runs.

**Solution:** Drop the malformed table

```sql
-- Connect to PostgreSQL
psql -U postgres -d postgres

-- Drop the malformed table
DROP TABLE IF EXISTS raw."Customer" CASCADE;

-- Verify it's gone
SELECT table_name, column_name 
FROM information_schema.columns 
WHERE table_schema = 'raw' AND table_name = 'Customer';
-- Should return 0 rows
```

**Alternative (if you want to inspect first):**
```sql
-- See the malformed schema
\d raw."Customer"

-- You'll likely see a single column like: "Name;Country;Value"
```

---

### Step 2: Replace Pipeline Code

**Option A: Use Fixed Files (Recommended)**

Replace the existing files with the fixed versions:

```bash
cd /path/to/your/pipeline

# Backup originals
mv extract.py extract.py.backup
mv load.py load.py.backup
mv pipeline.py pipeline.py.backup

# Copy fixed versions
cp extract_FIXED.py extract.py
cp load_FIXED.py load.py
cp pipeline_FIXED.py pipeline.py
```

**Option B: Apply Patches Manually**

See detailed changes in the "Code Changes" section below.

---

### Step 3: Set Environment Variables

Create a `.env` file or export these variables:

```bash
# Database connection
export PG_DB_NAME="postgres"
export PG_USER="postgres"
export PG_PASSWORD="your_password"
export PG_HOST="localhost"
export PG_PORT="5432"

# Pipeline configuration
export INGEST_INPUT_DIR="./input"
export ENABLE_AUTO_SCHEMA_FIX="true"  # Auto-fix schema mismatches in dev
export MAX_RETRIES="3"
export RETRY_BACKOFF_SECONDS="5"
export LOG_LEVEL="INFO"
```

---

### Step 4: Test the Fix

```bash
# Run the fixed pipeline
python pipeline.py

# Expected output:
# ================================================================================
# Starting ETL Pipeline
# ================================================================================
# Configuration:
#   Input directory: ./input
#   Database: postgres@localhost:5432/postgres
#   Dev mode (auto schema fix): True
#   Max retries: 3
#   Retry backoff: 5 seconds
# Found 1 CSV file(s) to process: ['Customer.csv']
# --------------------------------------------------------------------------------
# Starting extraction for file: ./input/Customer.csv
# Detected delimiter: ';' for file ./input/Customer.csv
# CSV columns detected: ['Name', 'Country', 'Value']
# Extracted 1 rows from ./input/Customer.csv (delimiter: ';')
# Starting transformation for 1 rows
# Transformed 1 rows to 1 cleaned rows
# Starting load to PostgreSQL (table: raw.Customer)
# Data columns to load: ['Name', 'Country', 'Value']
# Creating table if not exists: raw.Customer
# Inserting 1 rows into raw.Customer
# Successfully loaded 1 rows into PostgreSQL postgres:raw.Customer
# ✓ Pipeline completed successfully for file: ./input/Customer.csv (Table: raw.Customer, Rows: 1)
# ================================================================================
# Pipeline Execution Summary
# ================================================================================
#   Customer.csv: ✓ SUCCESS
# --------------------------------------------------------------------------------
# Total files: 1 | Successful: 1 | Failed: 0
# ================================================================================
# Pipeline completed successfully!
```

---

## Detailed Code Changes

### extract.py → extract_FIXED.py

**Key Changes:**

1. **Auto-detect CSV delimiter**
   ```python
   def detect_delimiter(file_path, sample_size=4096):
       """Auto-detect CSV delimiter using csv.Sniffer."""
       with open(file_path, 'r', encoding='utf-8-sig') as f:
           sample = f.read(sample_size)
           sniffer = csv.Sniffer()
           delimiter = sniffer.sniff(sample).delimiter
       return delimiter
   ```

2. **Handle BOM characters**
   ```python
   # Use utf-8-sig encoding to automatically strip BOM
   with open(input_path, newline='', encoding='utf-8-sig') as csvfile:
       reader = csv.DictReader(csvfile, delimiter=delimiter)
       # Clean fieldnames
       reader.fieldnames = [strip_bom(f.strip()) for f in reader.fieldnames]
   ```

3. **Validate single-column detection**
   ```python
   # If only one column detected, might be wrong delimiter
   if len(reader.fieldnames) == 1 and delimiter == ',':
       logging.warning("Only one column detected. Re-trying auto-detection.")
       return extract_csv(input_path, delimiter=detect_delimiter(input_path))
   ```

---

### load.py → load_FIXED.py

**Key Changes:**

1. **Schema validation before insert**
   ```python
   def validate_table_schema(cur, schema_name, table_name, expected_columns):
       """Validate that table exists and has the expected columns."""
       # Check if table exists
       # Get actual columns
       # Compare with expected columns
       return table_exists, columns_match, actual_columns
   ```

2. **Auto-fix schema mismatches in dev mode**
   ```python
   if table_exists and not columns_match:
       if enable_dev_mode:
           logging.info("Dev mode enabled. Dropping and recreating table")
           cur.execute(f'DROP TABLE IF EXISTS raw."{table_name}" CASCADE')
       else:
           raise SchemaValidationError("Schema mismatch detected")
   ```

3. **Proper SQL generation with commas**
   ```python
   # OLD (BROKEN):
   col_defs = "; ".join([f"{col} TEXT" for col in columns])  # WRONG!
   
   # NEW (FIXED):
   col_defs = ", ".join([f"{col} TEXT" for col in columns])  # Correct
   ```

---

### pipeline.py → pipeline_FIXED.py

**Key Changes:**

1. **Input validation**
   ```python
   def validate_input_path(input_path):
       """Validate that input file exists and is readable."""
       if not input_path:
           raise ValueError("Input path is None or empty")
       if not os.path.exists(input_path):
           raise FileNotFoundError(f"Input file does not exist: {input_path}")
       return True
   ```

2. **Retry logic with exponential backoff**
   ```python
   def retry_with_backoff(func, max_retries=3, initial_backoff=5):
       """Retry a function with exponential backoff."""
       for attempt in range(max_retries + 1):
           try:
               return func()
           except SimulatedConnectionError as e:
               if attempt < max_retries:
                   backoff_time = initial_backoff * (2 ** attempt)
                   time.sleep(backoff_time)
               else:
                   raise
   ```

3. **Better error handling and reporting**
   ```python
   # Specific exception handling for each error type
   except FileNotFoundError:
       logging.error("✗ Pipeline failed: Input file does not exist")
   except TableFormatError:
       logging.error("✗ Pipeline failed: Incorrect table format")
   except SchemaValidationError:
       logging.error("✗ Pipeline failed: Schema validation error")
   except SimulatedConnectionError:
       logging.error("✗ Pipeline failed: Connection error (all retries exhausted)")
   ```

4. **Execution summary**
   ```python
   # Summary report at end
   logging.info("Pipeline Execution Summary")
   for filename, success in results.items():
       status = "✓ SUCCESS" if success else "✗ FAILED"
       logging.info(f"  {filename}: {status}")
   logging.info(f"Total: {len(results)} | Successful: {successful} | Failed: {failed}")
   ```

---

## Verification Steps

### 1. Verify Database Table Schema

```sql
-- After successful run, check the table schema
\d raw."Customer"

-- Should show:
--  Column  | Type | Collation | Nullable | Default 
-- ---------+------+-----------+----------+---------
--  Name    | text |           |          | 
--  Country | text |           |          | 
--  Value   | text |           |          | 
```

### 2. Verify Data Loaded

```sql
-- Check data
SELECT * FROM raw."Customer";

-- Should show your actual data with proper columns separated
```

### 3. Check Logs

```bash
# Check for errors
grep ERROR pipeline.log

# Should show no new errors after fix

# Check for successful completion
grep "Pipeline completed successfully" pipeline.log
```

---

## Testing Different CSV Formats

The fixed code now supports multiple delimiters:

### Test 1: Semicolon-delimited CSV
```csv
Name;Country;Value
John;USA;100
```

### Test 2: Comma-delimited CSV
```csv
Name,Country,Value
John,USA,100
```

### Test 3: Tab-delimited CSV
```csv
Name	Country	Value
John	USA	100
```

### Test 4: Pipe-delimited CSV
```csv
Name|Country|Value
John|USA|100
```

All should work automatically with the fixed code.

---

## Rollback Plan

If the fix causes issues:

```bash
# Restore original files
mv extract.py.backup extract.py
mv load.py.backup load.py
mv pipeline.py.backup pipeline.py

# Drop the table if needed
psql -U postgres -d postgres -c 'DROP TABLE IF EXISTS raw."Customer" CASCADE;'
```

---

## Production Deployment Checklist

Before deploying to production:

- [ ] Test with all CSV formats (comma, semicolon, tab, pipe)
- [ ] Test with BOM and without BOM
- [ ] Test with empty files
- [ ] Test with malformed CSV (missing headers)
- [ ] Test connection retry logic (simulate connection failures)
- [ ] Test schema validation (create table with wrong schema manually)
- [ ] Set `ENABLE_AUTO_SCHEMA_FIX="false"` in production (safety)
- [ ] Add monitoring alerts for error patterns
- [ ] Document CSV format requirements for data providers
- [ ] Create runbook for common errors
- [ ] Set up automated testing in CI/CD

---

## Monitoring Recommendations

Add these alerts:

1. **SQL Syntax Error Alert**
   - Trigger: 2+ SQL syntax errors in 10 minutes
   - Action: Page on-call engineer

2. **Schema Mismatch Alert**
   - Trigger: Any schema mismatch error
   - Action: Send Slack notification

3. **Connection Failure Alert**
   - Trigger: 3+ connection failures in 5 minutes
   - Action: Check database health

4. **Pipeline Success Rate Alert**
   - Trigger: Success rate < 95% over 1 hour
   - Action: Review error logs

---

## Support

If issues persist:

1. Check `pipeline.log` for detailed error messages
2. Verify database connectivity: `psql -U postgres -h localhost -d postgres`
3. Verify CSV file format: `head -n 5 input/Customer.csv`
4. Check file encoding: `file -i input/Customer.csv`
5. Review environment variables: `env | grep PG_`

---

## FAQ

**Q: Why did the original code fail?**  
A: The CSV file used semicolons (`;`) as delimiters, but the code assumed commas. This caused all columns to be read as a single column name like `"Name;Country;Value"`, which then generated invalid SQL: `CREATE TABLE (Name;Country;Value TEXT)` instead of `CREATE TABLE (Name TEXT, Country TEXT, Value TEXT)`.

**Q: What is a BOM character?**  
A: BOM (Byte Order Mark) is a special character (`﻿`) that some text editors add to the beginning of UTF-8 files. It can cause parsing issues if not handled properly.

**Q: Should I enable `ENABLE_AUTO_SCHEMA_FIX` in production?**  
A: No. Set it to `false` in production. Auto-dropping tables is dangerous. In production, schema changes should be managed through proper migration processes.

**Q: How do I know which delimiter my CSV uses?**  
A: Open the file in a text editor and look at the first line. The character separating column names is your delimiter. Common ones: `,` (comma), `;` (semicolon), `\t` (tab), `|` (pipe).

**Q: Can I force a specific delimiter instead of auto-detection?**  
A: Yes, modify `extract_csv()` call in `pipeline_FIXED.py` to pass `delimiter` parameter:
```python
data = extract_csv(input_path, delimiter=';')  # Force semicolon
```

---

*Last Updated: 2026-04-19*  
*Version: 1.0*
