import re
import argparse
import logging
import subprocess
import os
from collections import defaultdict, Counter


# Define error patterns and their classification labels
ERROR_PATTERNS = [
    (re.compile(r"Input file does not exist", re.IGNORECASE), "MissingInputFile"),
    (re.compile(r"Incorrect format of the table", re.IGNORECASE), "TableFormatError"),
    (re.compile(r"Simulated connection error", re.IGNORECASE), "SimulatedConnectionError"),
    (re.compile(r"Failed to load data into PostgreSQL", re.IGNORECASE), "PostgresLoadError"),
    (re.compile(r"Failed to load data into SQLite", re.IGNORECASE), "SQLiteLoadError"),
    (re.compile(r"Extraction failed", re.IGNORECASE), "ExtractionError"),
    (re.compile(r"Pipeline failed", re.IGNORECASE), "PipelineError"),
    (re.compile(r"Exception", re.IGNORECASE), "GenericException"),
    # Add more patterns as needed
]

def classify_error_line(line):
    """Classify a log line based on known error patterns."""
    for pattern, label in ERROR_PATTERNS:
        if pattern.search(line):
            return label
    return "UnknownError"

def analyze_log_file(log_path):
    """Analyze the log file, detect error lines, and classify them."""
    error_summary = Counter()
    error_examples = defaultdict(list)
    with open(log_path, encoding="utf-8") as f:
        for line in f:
            if "error" in line.lower() or "exception" in line.lower() or "failed" in line.lower():
                error_type = classify_error_line(line)
                error_summary[error_type] += 1
                # Store up to 3 example lines per error type
                if len(error_examples[error_type]) < 3:
                    error_examples[error_type].append(line.strip())
    return error_summary, error_examples

def suggest_or_execute_fix(error_type, error_examples, log_path, dry_run=False):
    """
    Suggest or execute a fix for the given error type.
    Returns True if the error is resolved, False otherwise.
    """
    logging.info(f"Attempting to fix error type: {error_type}")
    resolved = False

    if error_type == "MissingInputFile":
        # Suggestion: Create a dummy input file if missing
        for example in error_examples:
            match = re.search(r"Input file does not exist: (.+)", example)
            if match:
                missing_file = match.group(1)
                if not dry_run:
                    try:
                        os.makedirs(os.path.dirname(missing_file), exist_ok=True)
                        with open(missing_file, "w", encoding="utf-8") as f:
                            f.write("col1,col2\nval1,val2\n")
                        logging.info(f"Created missing input file: {missing_file}")
                        resolved = True
                    except Exception as e:
                        logging.error(f"Failed to create missing input file: {e}")
                else:
                    logging.info(f"Would create missing input file: {missing_file}")
                    resolved = True
    elif error_type == "TableFormatError":
        # Suggestion: Fix CSV headers if possible
        for example in error_examples:
            match = re.search(r"Incorrect format of the table:.*in (.+)", example)
            if match:
                bad_file = match.group(1)
                if not dry_run:
                    try:
                        with open(bad_file, "r+", encoding="utf-8") as f:
                            lines = f.readlines()
                            if lines and (not lines[0].strip() or "," not in lines[0]):
                                f.seek(0)
                                f.write("col1,col2\n")
                                f.writelines(lines)
                                logging.info(f"Fixed table format in file: {bad_file}")
                                resolved = True
                    except Exception as e:
                        logging.error(f"Failed to fix table format: {e}")
                else:
                    logging.info(f"Would fix table format in file: {bad_file}")
                    resolved = True
    elif error_type == "SimulatedConnectionError":
        # Suggestion: Retry the pipeline (simulate by running the pipeline script again)
        if not dry_run:
            try:
                result = subprocess.run(
                    ["python", "pipeline.py"],
                    capture_output=True, text=True, check=False
                )
                if result.returncode == 0:
                    logging.info("Pipeline retried successfully after simulated connection error.")
                    resolved = True
                else:
                    logging.error(f"Pipeline retry failed: {result.stderr}")
            except Exception as e:
                logging.error(f"Failed to retry pipeline: {e}")
        else:
            logging.info("Would retry pipeline execution.")
            resolved = True
    else:
        logging.info(f"No automated fix implemented for error type: {error_type}")

    # Log the result of the fix attempt
    if resolved:
        logging.info(f"Error '{error_type}' resolved.")
    else:
        logging.info(f"Error '{error_type}' not resolved.")
    return resolved

def create_pull_request(branch_name, commit_message, pr_title, pr_body):
    """
    Automates git branch, commit, push, and PR creation (assumes GitHub CLI is installed and authenticated).
    """
    try:
        subprocess.run(["git", "checkout", "-b", branch_name], check=True)
        subprocess.run(["git", "add", "."], check=True)
        subprocess.run(["git", "commit", "-m", commit_message], check=True)
        subprocess.run(["git", "push", "--set-upstream", "origin", branch_name], check=True)
        # Create PR using GitHub CLI (gh)
        subprocess.run([
            "gh", "pr", "create",
            "--title", pr_title,
            "--body", pr_body,
            "--base", "main"
        ], check=True)
        logging.info(f"Pull request created for branch {branch_name}.")
    except Exception as e:
        logging.error(f"Failed to create pull request: {e}")


def main():
    parser = argparse.ArgumentParser(description="Analyze log error lines, classify, and auto-fix errors.")
    parser.add_argument("logfile", help="Path to the log file to analyze (e.g., pipeline.log)")
    parser.add_argument("--fix", action="store_true", help="Attempt to fix detected errors automatically")
    parser.add_argument("--dry-run", action="store_true", help="Simulate fixes without making changes")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler("agent_actions.log", mode="a", encoding="utf-8"),
            logging.StreamHandler()
        ]
    )

    error_summary, error_examples = analyze_log_file(args.logfile)
    if not error_summary:
        print("No error lines detected in the log file.")
        return

    print("=== Error Pattern Classification Report ===")
    for error_type, count in error_summary.most_common():
        print(f"\n[{error_type}] - {count} occurrence(s)")
        for example in error_examples[error_type]:
            print(f"  Example: {example}")

    if args.fix:
        for error_type in error_summary:
            resolved = suggest_or_execute_fix(
                error_type,
                error_examples[error_type],
                args.logfile,
                dry_run=args.dry_run
            )
            if resolved and not args.dry_run:
                # After resolving, create a PR
                branch_name = f"auto/fix-{error_type.lower()}"
                commit_message = f"Auto-fix for {error_type} detected in logs"
                pr_title = f"Auto-fix: {error_type} resolved"
                pr_body = f"This PR was automatically generated after resolving '{error_type}' errors detected in logs."
                create_pull_request(branch_name, commit_message, pr_title, pr_body)

if __name__ == "__main__":
    main()
