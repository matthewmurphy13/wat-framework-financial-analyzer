"""
fetch_10k.py
Fetches a company's 10-K filing from SEC EDGAR and saves it to .tmp/
Usage: python tools/fetch_10k.py --cik 0001026214 --year 2024
"""

import argparse
import os
import re
import requests

# SEC requires a descriptive User-Agent
HEADERS = {"User-Agent": "10k-analyzer research@example.com"}
TMP_DIR = ".tmp"


def get_accession_number(cik, year):
    """Find the 10-K accession number for a given CIK and filing year."""
    url = f"https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json"
    print(f"Looking up filings for CIK {cik}...")
    response = requests.get(url, headers=HEADERS)

    if response.status_code != 200:
        print(f"Error: Could not reach SEC EDGAR. Status {response.status_code}")
        return None, None

    data = response.json()
    company_name = data.get("name", "Unknown")
    print(f"Found company: {company_name}")

    filings = data.get("filings", {}).get("recent", {})
    forms = filings.get("form", [])
    dates = filings.get("filingDate", [])
    accessions = filings.get("accessionNumber", [])

    for i, form in enumerate(forms):
        if form == "10-K" and dates[i].startswith(str(year)):
            print(f"Found 10-K filed on {dates[i]}  (accession: {accessions[i]})")
            return company_name, accessions[i]

    # If not found, show what years are available
    print(f"No 10-K found with filing date in {year}. Available 10-Ks:")
    for i, form in enumerate(forms):
        if form == "10-K":
            print(f"  Filed: {dates[i]}  ->  use --year {dates[i][:4]}")

    return company_name, None


def find_primary_document(cik, accession_raw):
    """Parse the filing index page to find the primary 10-K document filename."""
    accession_clean = accession_raw.replace("-", "")
    index_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession_clean}/{accession_raw}-index.htm"

    print(f"Fetching filing index...")
    response = requests.get(index_url, headers=HEADERS)

    if response.status_code != 200:
        print(f"Error fetching index page. Status {response.status_code}")
        return None, None

    content = response.text

    # Parse the document table — look for the row where type is 10-K
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', content, re.DOTALL | re.IGNORECASE)
    for row in rows:
        cells = re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL | re.IGNORECASE)
        if len(cells) >= 3:
            cell_text = [re.sub(r'<[^>]+>', '', c).strip() for c in cells]
            # The table columns are: sequence, description, document, type, size
            # Find the row where the type cell is "10-K"
            for j, cell in enumerate(cell_text):
                if cell.strip() == "10-K":
                    # The filename is in an href in this row
                    hrefs = re.findall(r'href="([^"]+\.(htm|pdf))"', row, re.IGNORECASE)
                    if hrefs:
                        filename = hrefs[0][0].split("/")[-1]
                        ext = hrefs[0][1].lower()
                        print(f"Primary document: {filename} ({ext.upper()})")
                        return filename, ext

    print("Could not identify primary document in index.")
    return None, None


def download_document(cik, accession_raw, filename, ext, company_name, year):
    """Download the primary 10-K document."""
    accession_clean = accession_raw.replace("-", "")
    file_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession_clean}/{filename}"

    print(f"Downloading from {file_url}...")
    response = requests.get(file_url, headers=HEADERS)

    if response.status_code != 200:
        print(f"Download failed. Status {response.status_code}")
        return None

    os.makedirs(TMP_DIR, exist_ok=True)
    safe_name = company_name.replace(" ", "_").replace("/", "_")
    output_path = os.path.join(TMP_DIR, f"{safe_name}_10K_{year}.{ext}")

    with open(output_path, "wb") as f:
        f.write(response.content)

    size_mb = len(response.content) / 1_000_000
    print(f"Saved {size_mb:.1f} MB to {output_path}")
    return output_path


def main():
    parser = argparse.ArgumentParser(description="Fetch a 10-K filing from SEC EDGAR")
    parser.add_argument("--cik", required=True, help="Company CIK (e.g. 0001026214)")
    parser.add_argument("--year", required=True, type=int, help="Year the 10-K was filed (e.g. 2024)")
    args = parser.parse_args()

    company_name, accession_raw = get_accession_number(args.cik, args.year)
    if not accession_raw:
        return

    filename, ext = find_primary_document(args.cik, accession_raw)
    if not filename:
        return

    output_path = download_document(args.cik, accession_raw, filename, ext, company_name, args.year)

    if output_path:
        print(f"\nSuccess! 10-K saved to: {output_path}")
    else:
        print("\nDownload failed.")


if __name__ == "__main__":
    main()
