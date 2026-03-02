"""
parse_10k.py
Parses a 10-K HTM file and extracts key sections into separate text files in .tmp/
Usage: python tools/parse_10k.py --file .tmp/FEDERAL_HOME_LOAN_MORTGAGE_CORP_10K_2026.htm

Supports two filing formats:
  - Standard: sections labeled "Item 1. Business", "Item 1A. Risk Factors", etc.
  - iXBRL page-header format: sections labeled by repetition (e.g. "Risk Factors\nRisk Factors\n...")
"""

import argparse
import os
import re
from bs4 import BeautifulSoup

TMP_DIR = ".tmp"

# --- Section definitions ---
# Each entry defines how to find the start of a section.
# We try patterns in order and use the first match found in the main body.
SECTION_PATTERNS = {
    "business_overview.txt": [
        # iXBRL: content header followed immediately by real prose
        r"ABOUT FREDDIE MAC\nFreddie Mac is",
        r"ABOUT FREDDIE MAC\n",
        # Standard Item format
        r"(?:^|\n)Item\s*1[\.\s]+Business\b(?!\s*Segment)",
    ],
    "mda.txt": [
        # iXBRL: MD&A body starts with consolidated results
        r"CONSOLIDATED RESULTS OF OPERATIONS\nThis discussion",
        r"CONSOLIDATED RESULTS OF OPERATIONS\n",
        r"Management.s Discussion and Analysis of Financial Condition",
        r"(?:^|\n)Item\s*7[\.\s]+Management",
    ],
    "risk_factors.txt": [
        r"Risk Factors\nRisk Factors\nInvesting",
        r"Risk Factors\nRisk Factors\n",
        r"RISK FACTORS\nRISK FACTORS\n",
        r"(?:^|\n)Item\s*1A[\.\s]+Risk Factors",
    ],
    "financials.txt": [
        r"Financial Statements\nFinancial Statements and Supplementary",
        r"Financial Statements\nConsolidated Statements of Income",
        r"(?:^|\n)Item\s*8[\.\s]+Financial Statements",
    ],
}

# Order determines which section ends where
SECTION_ORDER = [
    "business_overview.txt",
    "mda.txt",
    "risk_factors.txt",
    "financials.txt",
]

# Max characters to save per section (sections can be huge)
MAX_CHARS_PER_SECTION = 80_000


def clean_text(raw_text):
    """Remove excessive whitespace and normalize blank lines."""
    lines = raw_text.splitlines()
    cleaned = []
    prev_blank = False
    for line in lines:
        stripped = line.strip()
        if stripped == "":
            if not prev_blank:
                cleaned.append("")
            prev_blank = True
        else:
            cleaned.append(stripped)
            prev_blank = False
    return "\n".join(cleaned)


def extract_text_from_htm(filepath):
    """Load HTM file and strip all HTML/iXBRL tags to return plain text."""
    print(f"Loading {filepath}...")
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    print("Parsing HTML (this may take a moment)...")
    soup = BeautifulSoup(content, "html.parser")

    # Remove non-content tags
    for tag in soup(["script", "style"]):
        tag.decompose()

    # Remove hidden iXBRL elements (XBRL metadata embedded in HTML)
    for tag in soup.find_all(style=re.compile(r'display:\s*none', re.I)):
        tag.decompose()

    text = soup.get_text(separator="\n")
    print(f"Extracted {len(text):,} characters of text")
    return text


def find_section_start(text, patterns, search_from=0):
    """Find the start position of a section using the first matching pattern."""
    search_area = text[search_from:]
    for pattern in patterns:
        matches = list(re.finditer(pattern, search_area, re.MULTILINE))
        if matches:
            pos = search_from + matches[0].start()
            return pos
    return None


def extract_sections(text):
    """Find and extract all sections from the text."""
    # Skip only the very first XBRL metadata block (typically a few thousand chars)
    # Real content begins much earlier than a naive 90k skip would assume
    body_start = 5_000

    # Find each section's start position
    positions = {}
    for section_name in SECTION_ORDER:
        patterns = SECTION_PATTERNS[section_name]
        pos = find_section_start(text, patterns, search_from=body_start)
        if pos is not None:
            positions[section_name] = pos
            print(f"  Found {section_name} at position {pos:,}")
        else:
            print(f"  NOT FOUND: {section_name}")

    # Sort found sections by position to determine boundaries
    found = sorted(positions.items(), key=lambda x: x[1])

    results = {}
    for i, (section_name, start_pos) in enumerate(found):
        # End is the start of the next found section (or 300k chars later, whichever is smaller)
        if i + 1 < len(found):
            end_pos = found[i + 1][1]
        else:
            end_pos = start_pos + MAX_CHARS_PER_SECTION

        raw = text[start_pos:end_pos]
        trimmed = raw[:MAX_CHARS_PER_SECTION]
        results[section_name] = clean_text(trimmed)

    return results


def main():
    parser = argparse.ArgumentParser(description="Parse a 10-K HTM file into sections")
    parser.add_argument("--file", required=True, help="Path to the 10-K HTM file")
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"Error: File not found: {args.file}")
        return

    os.makedirs(TMP_DIR, exist_ok=True)

    # Extract plain text from HTM
    full_text = extract_text_from_htm(args.file)

    # Save full text for reference / debugging
    full_text_path = os.path.join(TMP_DIR, "full_text.txt")
    with open(full_text_path, "w", encoding="utf-8") as f:
        f.write(full_text)
    print(f"Full text saved to {full_text_path}\n")

    # Extract sections
    print("Locating sections...")
    sections = extract_sections(full_text)

    print("\nSaving sections...")
    for section_name, content in sections.items():
        output_path = os.path.join(TMP_DIR, section_name)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  {section_name}: {len(content):,} chars -> {output_path}")

    print(f"\nDone. {len(sections)}/4 sections extracted.")
    if len(sections) < 4:
        print("Tip: Check .tmp/full_text.txt to manually inspect missing sections.")


if __name__ == "__main__":
    main()
