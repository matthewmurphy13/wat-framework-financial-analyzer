# Workflow: 10-K Analyzer

## Objective
Fetch a company's annual 10-K filing from SEC EDGAR, extract and analyze the key sections, and write a structured report to Google Sheets.

## Required Inputs
- Company name (e.g. "Freddie Mac")
- Company CIK number (SEC identifier — look up at https://efts.sec.gov/LATEST/search-index)
- Filing year — this is the YEAR THE 10-K WAS FILED, not the fiscal year it covers
  - Example: Freddie Mac's fiscal year 2025 report was filed in February 2026, so use --year 2026
- Google Sheet name to write results to

## Output
A Google Sheet with two tabs:
- **Summary** — written analysis of Business Overview, MD&A, and Risk Factors
- **Financials** — key metrics extracted from the financial statements

---

## Steps

### Step 1 — Fetch the 10-K
Run `tools/fetch_10k.py` with the company CIK and filing year.

```
python tools/fetch_10k.py --cik 0001026214 --year 2026
```

- Calls the SEC EDGAR submissions API (free, no key required)
- Parses the filing index page to find the primary document
- Downloads the file to `.tmp/<company>_10K_<year>.<ext>`

**Edge cases:**
- Most large company 10-Ks are `.htm` (iXBRL format), not PDF — the tool handles both
- If no 10-K is found for the year, the tool lists all available filing years
- Year refers to when the 10-K was FILED, not the fiscal year it covers
- SEC EDGAR rate limits: if you get connection errors, wait 30 seconds and retry

**Known CIKs:**
- Freddie Mac: 0001026214

---

### Step 2 — Parse the 10-K
Run `tools/parse_10k.py` with the downloaded file path.

```
python tools/parse_10k.py --file .tmp/FEDERAL_HOME_LOAN_MORTGAGE_CORP_10K_2026.htm
```

- Strips all HTML/iXBRL tags using BeautifulSoup
- Locates four sections using pattern matching and saves each to `.tmp/`
  - `business_overview.txt`
  - `mda.txt`
  - `risk_factors.txt`
  - `financials.txt`
- Also saves full extracted text to `.tmp/full_text.txt` for debugging

**Edge cases:**
- iXBRL filings (most large companies) do NOT use "Item 1 / Item 1A" labels in the body
- Freddie Mac uses descriptive headers: "ABOUT FREDDIE MAC", "CONSOLIDATED RESULTS OF OPERATIONS", etc.
- The TOC appears at the very END of iXBRL files — patterns must find the first real content match
- Real content starts around position 5,000 in the cleaned text (after XBRL metadata strip)
- If a section shows <1,000 chars, it matched the TOC — check `.tmp/full_text.txt` to debug

**Debugging tip:** If section detection fails for a new company, open `.tmp/full_text.txt`,
search for the section names, and check what exact text surrounds them. Add new patterns to
`SECTION_PATTERNS` in the tool.

---

### Step 3 — Extract Financial Metrics
Run `tools/extract_financials.py` with the financials text file.

```
python tools/extract_financials.py --file .tmp/financials.txt
```

- Extracts 8 key metrics using regex: Net Revenues, Net Income, Net Interest Income,
  Provision for Credit Losses, Total Assets, Total Liabilities, Total Equity, Retained Earnings
- Saves to `.tmp/financial_metrics.json`

**Edge cases:**
- Financial companies (Freddie Mac, banks) use "Net Interest Income" as the primary revenue driver
- Negative values shown in brackets (e.g. Retained Earnings) are handled automatically
- If a metric shows NOT FOUND, search `.tmp/financials.txt` for the line item and add a regex pattern

**Freddie Mac FY2025 baseline for reference:**
- Net Revenues: $23,271M | Net Income: $10,731M | Total Assets: $3,497,598M
- Retained Earnings: -$12,539M (negative due to conservatorship since 2008)

---

### Step 4 — Analyze the Text Sections (Agent Step — No Script)
Read the three text files from `.tmp/` and produce written analysis.

Create `.tmp/analysis.json` with this structure:
```json
{
  "business_overview": "...",
  "mda": "...",
  "risk_factors": "..."
}
```

Focus for each section:
- **Business Overview**: What does the company do? How does it make money? Key structural facts?
- **MD&A**: How did performance change YoY? What is management saying about the future?
- **Risk Factors**: Top 5 most material risks and why they matter.

Ask the user to review the analysis before writing to Sheets.

---

### Step 5 — Write to Google Sheets
Run `tools/write_to_sheets.py` with the target sheet name.

```
python tools/write_to_sheets.py --sheet "Freddie Mac 10-K 2025"
```

- First run: opens a browser for Google OAuth login (one-time per machine)
- Subsequent runs: uses saved `token.json` automatically — no browser needed
- Creates or overwrites the named Google Sheet
- Writes Financials tab and Summary tab
- Prints the Sheet URL on completion

**Edge cases / setup issues:**
- Error 403 "access_denied": Go to Google Cloud Console → OAuth consent screen → Test Users
  and add your own Google email address, then rerun
- Error 403 "Drive API not enabled": Enable the Google Drive API at
  console.developers.google.com/apis/api/drive.googleapis.com/overview
- Terminal appears stuck during auth: the browser window opened — complete login there,
  or press Ctrl+C and rerun if the browser didn't open

---

## Google Sheets One-Time Setup (do this once per machine)
1. Create a Google Cloud project at console.cloud.google.com
2. Enable **Google Sheets API** and **Google Drive API** (both required)
3. Create OAuth 2.0 credentials → Application type: Desktop app
4. Download the JSON file, rename to `credentials.json`, place in project root
5. Add your Google email as a Test User under APIs & Services → OAuth consent screen
6. Run `write_to_sheets.py` once — it will open a browser, you approve, token.json is saved

---

## Self-Improvement Notes
_Lessons learned while building and running this workflow._

- iXBRL filings have a TOC at the END — always match the first occurrence of a section pattern
- The `body_start` skip should be small (~5,000) not large — real content starts early after HTML strip
- Filing year = year filed with SEC, not fiscal year end (these often differ by ~6 weeks)
- Freddie Mac CIK: 0001026214
- Google Drive API must be enabled separately from Google Sheets API — easy to miss
- gspread.authorize() requires both spreadsheets and drive scopes to create new sheets
