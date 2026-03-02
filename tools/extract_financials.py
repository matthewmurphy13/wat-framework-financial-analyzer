"""
extract_financials.py
Extracts key financial metrics from the parsed financials text file.
Saves results to .tmp/financial_metrics.json
Usage: python tools/extract_financials.py --file .tmp/financials.txt
"""

import argparse
import json
import os
import re

TMP_DIR = ".tmp"

# Metrics to extract: label -> list of regex patterns to try in order
# Each pattern should capture the first number after the label
METRICS = {
    "Net Revenues ($M)": [
        r"Net revenues\s*\n?\s*\$?\s*([\d,]+)",
        r"Net revenues\s+([\d,]+)",
    ],
    "Net Income ($M)": [
        r"Net income\s*\n\s*([\d,]+)",
        r"^Net income\s+([\d,]+)",
    ],
    "Total Assets ($M)": [
        r"Total assets\s*\n?\s*\$?\s*([\d,]+)",
        r"Total assets\s+([\d,]+)",
    ],
    "Total Liabilities ($M)": [
        r"Total liabilities\s*\n?\s*([\d,]+)",
        r"Total liabilities\s+([\d,]+)",
    ],
    "Retained Earnings ($M)": [
        r"Retained earnings\s*\n?\s*\(?\s*([\d,]+)",
        r"Retained earnings\s+\(?([\d,]+)",
    ],
    "Net Interest Income ($M)": [
        r"Net interest income\s*\n?\s*\$?\s*([\d,]+)",
        r"Net interest income\s+([\d,]+)",
    ],
    "Provision for Credit Losses ($M)": [
        r"\(Provision\) benefit for credit losses\s*\n?\s*\(?([\d,]+)",
        r"Provision.*?credit losses\s+\(?([\d,]+)",
    ],
    "Total Equity ($M)": [
        r"Total equity\s*\n?\s*\$?\s*([\d,]+)",
        r"Total equity\s+([\d,]+)",
    ],
}

# Known negative values (brackets in financial statements mean negative)
POTENTIALLY_NEGATIVE = ["Retained Earnings ($M)", "Provision for Credit Losses ($M)"]


def extract_metric(text, patterns, label):
    """Try each pattern in order, return the first match as a cleaned number."""
    for pattern in patterns:
        matches = list(re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE))
        if matches:
            raw = matches[0].group(1).replace(",", "").strip()
            try:
                value = int(raw)
                return value
            except ValueError:
                continue
    return None


def check_if_negative(text, label, value):
    """
    Check if the value appears in parentheses in the source (indicating negative).
    Looks for '( number )' pattern near the label.
    """
    if label not in POTENTIALLY_NEGATIVE:
        return value

    # Look for the label followed by a parenthesized number
    safe_label = re.escape(label.replace(" ($M)", ""))
    pattern = rf"{safe_label}\s*\n?\s*\(\s*{value:,}"
    if re.search(pattern, text, re.IGNORECASE):
        return -value
    return value


def main():
    parser = argparse.ArgumentParser(description="Extract key financial metrics from 10-K text")
    parser.add_argument("--file", required=True, help="Path to financials.txt")
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"Error: File not found: {args.file}")
        return

    with open(args.file, "r", encoding="utf-8") as f:
        text = f.read()

    print(f"Extracting metrics from {args.file}...\n")

    results = {}
    for label, patterns in METRICS.items():
        value = extract_metric(text, patterns, label)
        if value is not None:
            value = check_if_negative(text, label, value)
            results[label] = value
            formatted = f"{value:,}"
            print(f"  {label}: {formatted}")
        else:
            results[label] = None
            print(f"  {label}: NOT FOUND")

    # Save to JSON
    os.makedirs(TMP_DIR, exist_ok=True)
    output_path = os.path.join(TMP_DIR, "financial_metrics.json")
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    found = sum(1 for v in results.values() if v is not None)
    print(f"\nExtracted {found}/{len(METRICS)} metrics -> {output_path}")


if __name__ == "__main__":
    main()
