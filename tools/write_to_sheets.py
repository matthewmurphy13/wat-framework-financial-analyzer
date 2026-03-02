"""
write_to_sheets.py
Writes 10-K analysis results to a Google Sheet with two tabs:
  - Financials: key metrics from .tmp/financial_metrics.json
  - Summary: written analysis from .tmp/analysis.json

Usage: python tools/write_to_sheets.py --sheet "Freddie Mac 10-K 2025"

Prerequisites:
  - credentials.json in the project root (Google OAuth Desktop App)
  - .tmp/financial_metrics.json (from extract_financials.py)
  - .tmp/analysis.json (created by agent before running this tool)
"""

import argparse
import json
import os

import gspread
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

# Google API scopes needed
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

CREDENTIALS_FILE = "credentials.json"
TOKEN_FILE = "token.json"
TMP_DIR = ".tmp"


# ── Authentication ──────────────────────────────────────────────────────────

def authenticate():
    """Authenticate with Google and return a gspread client."""
    creds = None

    # Reuse existing token if available
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    # If no valid token, run OAuth flow
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("Refreshing expired token...")
            creds.refresh(Request())
        else:
            print("Opening browser for Google authentication...")
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)

        # Save token for next run
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
        print("Token saved to token.json")

    return gspread.authorize(creds)


# ── Sheet helpers ───────────────────────────────────────────────────────────

def get_or_create_sheet(client, sheet_name):
    """Open an existing sheet by name, or create a new one."""
    try:
        spreadsheet = client.open(sheet_name)
        print(f"Opened existing sheet: '{sheet_name}'")
    except gspread.SpreadsheetNotFound:
        spreadsheet = client.create(sheet_name)
        print(f"Created new sheet: '{sheet_name}'")
        print(f"Sheet URL: {spreadsheet.url}")
    return spreadsheet


def get_or_create_tab(spreadsheet, tab_name):
    """Get an existing tab or create it."""
    try:
        worksheet = spreadsheet.worksheet(tab_name)
        worksheet.clear()
        print(f"  Cleared existing tab: '{tab_name}'")
    except gspread.WorksheetNotFound:
        worksheet = spreadsheet.add_worksheet(title=tab_name, rows=200, cols=10)
        print(f"  Created new tab: '{tab_name}'")
    return worksheet


def format_header_row(worksheet, row_index, num_cols):
    """Bold and shade the header row."""
    worksheet.format(
        f"A{row_index}:{chr(64 + num_cols)}{row_index}",
        {
            "textFormat": {"bold": True},
            "backgroundColor": {"red": 0.2, "green": 0.4, "blue": 0.7},
            "horizontalAlignment": "LEFT",
        }
    )


# ── Tab writers ─────────────────────────────────────────────────────────────

def write_financials_tab(spreadsheet, metrics):
    """Write key financial metrics to the Financials tab."""
    print("\nWriting Financials tab...")
    ws = get_or_create_tab(spreadsheet, "Financials")

    rows = [["Metric", "Value ($M)", "Notes"]]
    notes = {
        "Net Revenues ($M)": "Total revenues minus interest expense",
        "Net Income ($M)": "Bottom-line profit for the year",
        "Net Interest Income ($M)": "Interest earned minus interest paid",
        "Provision for Credit Losses ($M)": "Amount set aside for expected loan losses",
        "Total Assets ($M)": "Everything the company owns",
        "Total Liabilities ($M)": "Everything the company owes",
        "Total Equity ($M)": "Assets minus liabilities (net worth)",
        "Retained Earnings ($M)": "Cumulative profits kept in the business",
    }

    for metric, value in metrics.items():
        if value is not None:
            formatted_value = f"{value:,}"
        else:
            formatted_value = "Not found"
        note = notes.get(metric, "")
        rows.append([metric, formatted_value, note])

    ws.update("A1", rows)
    format_header_row(ws, 1, 3)

    # Auto-resize columns
    ws.columns_auto_resize(0, 2)
    print(f"  Wrote {len(rows) - 1} metrics")


def write_summary_tab(spreadsheet, analysis):
    """Write written analysis to the Summary tab."""
    print("\nWriting Summary tab...")
    ws = get_or_create_tab(spreadsheet, "Summary")

    section_labels = {
        "business_overview": "Business Overview",
        "mda": "Management Discussion & Analysis",
        "risk_factors": "Risk Factors",
    }

    rows = [["Section", "Analysis"]]
    for key, label in section_labels.items():
        text = analysis.get(key, "No analysis provided.")
        rows.append([label, text])
        rows.append(["", ""])  # blank spacer row

    ws.update("A1", rows)
    format_header_row(ws, 1, 2)

    # Wrap text in the analysis column
    ws.format("B2:B100", {"wrapStrategy": "WRAP"})
    ws.columns_auto_resize(0, 1)
    print(f"  Wrote {len(section_labels)} sections")


# ── Main ────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Write 10-K analysis to Google Sheets")
    parser.add_argument("--sheet", required=True, help="Name of the Google Sheet to write to")
    args = parser.parse_args()

    # Load financial metrics
    metrics_path = os.path.join(TMP_DIR, "financial_metrics.json")
    if not os.path.exists(metrics_path):
        print(f"Error: {metrics_path} not found. Run extract_financials.py first.")
        return

    with open(metrics_path) as f:
        metrics = json.load(f)
    print(f"Loaded {len(metrics)} metrics from {metrics_path}")

    # Load analysis
    analysis_path = os.path.join(TMP_DIR, "analysis.json")
    if not os.path.exists(analysis_path):
        print(f"Error: {analysis_path} not found.")
        print("The agent needs to create .tmp/analysis.json before running this tool.")
        print("Expected format:")
        print('  {"business_overview": "...", "mda": "...", "risk_factors": "..."}')
        return

    with open(analysis_path) as f:
        analysis = json.load(f)
    print(f"Loaded analysis for sections: {list(analysis.keys())}")

    # Authenticate
    print("\nAuthenticating with Google...")
    client = authenticate()

    # Get or create the spreadsheet
    spreadsheet = get_or_create_sheet(client, args.sheet)

    # Write both tabs
    write_financials_tab(spreadsheet, metrics)
    write_summary_tab(spreadsheet, analysis)

    # Remove default empty Sheet1 if it exists
    try:
        default_sheet = spreadsheet.worksheet("Sheet1")
        spreadsheet.del_worksheet(default_sheet)
    except gspread.WorksheetNotFound:
        pass

    print(f"\nDone! Open your sheet here:")
    print(f"  {spreadsheet.url}")


if __name__ == "__main__":
    main()
