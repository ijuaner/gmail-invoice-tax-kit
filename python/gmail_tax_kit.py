#!/usr/bin/env python3
"""Zero-dependency Gmail tax query builder, CPA PDF filename planner, and accounting CSV exporter.

Companion open-source CLI for MailLedger (https://mailledger.newideas.cc/).
Runs 100% locally with Python 3 stdlib only.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

QUARTER_RANGES = {
    "Q1": ("01/01", "04/01"),
    "Q2": ("04/01", "07/01"),
    "Q3": ("07/01", "10/01"),
    "Q4": ("10/01", None),
}

DANGEROUS_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    if re.fullmatch(r"-?\d+(?:\.\d+)?", text):
        return text
    if text and text[0] in DANGEROUS_FORMULA_PREFIXES:
        return "'" + text
    return text


def slugify_segment(text: str, max_len: int = 36) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", text.strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return (cleaned[:max_len] or "Unknown")


def build_gmail_query(
    year: int,
    quarter: Optional[str] = None,
    pdf_only: bool = False,
    vendor: Optional[str] = None,
) -> str:
    terms = ['(invoice OR receipt OR "tax invoice" OR billing OR "payment confirmation" OR statement)']
    if vendor:
        terms.append(f'("{vendor.strip()}")')
    if pdf_only:
        terms.append("has:attachment filename:pdf")

    if quarter:
        q = quarter.upper()
        if q not in QUARTER_RANGES:
            raise ValueError(f"Unsupported quarter: {quarter} (expected Q1..Q4)")
        start_md, end_md = QUARTER_RANGES[q]
        after = f"{year}/{start_md}"
        before = f"{year + 1}/01/01" if end_md is None else f"{year}/{end_md}"
    else:
        after = f"{year}/01/01"
        before = f"{year + 1}/01/01"

    terms.append(f"after:{after} before:{before}")
    return " ".join(terms)


def build_cpa_filenames(records: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    seen: Dict[str, int] = defaultdict(int)
    plan: List[Dict[str, str]] = []
    for rec in records:
        date_str = slugify_segment(str(rec.get("date") or "0000-00-00"), 16)
        vendor = slugify_segment(str(rec.get("vendor") or "Vendor"), 28)
        ccy = slugify_segment(str(rec.get("currency") or "USD").upper(), 6)
        amt = f"{float(rec.get('total') or 0.0):.2f}"
        inv = slugify_segment(str(rec.get("invoiceNumber") or ""), 24) if rec.get("invoiceNumber") else ""
        base = f"{date_str}_{vendor}_{ccy}{amt}" + (f"_{inv}" if inv else "")
        seen[base] += 1
        suffix = f"_{seen[base]}" if seen[base] > 1 else ""
        plan.append({"vendor": str(rec.get("vendor") or ""), "filename": f"{base}{suffix}.pdf"})
    return plan


def _write_csv(path: Path, headers: List[str], rows: List[List[Any]]) -> None:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow([sanitize_csv_cell(v) for v in row])
    path.write_bytes(b"\xef\xbb\xbf" + buf.getvalue().encode("utf-8"))


def export_accounting_csvs(records: List[Dict[str, Any]], out_dir: Path) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    filenames = build_cpa_filenames(records)

    master_rows = []
    qbo_rows = []
    xero_rows = []
    summary_totals: Dict[tuple, Dict[str, float]] = defaultdict(lambda: {"count": 0.0, "total": 0.0, "tax": 0.0})

    for rec, fn in zip(records, filenames):
        date_str = str(rec.get("date") or "")
        vendor = str(rec.get("vendor") or "Unknown")
        inv_no = str(rec.get("invoiceNumber") or "")
        ccy = str(rec.get("currency") or "USD").upper()
        total = float(rec.get("total") or 0.0)
        tax = float(rec.get("tax") or 0.0)
        cat = str(rec.get("category") or "Uncategorized")
        desc = str(rec.get("description") or f"{vendor} invoice {inv_no}".strip())

        master_rows.append([date_str, vendor, inv_no, ccy, f"{total:.2f}", f"{tax:.2f}", cat, desc, fn["filename"]])
        qbo_rows.append([date_str, f"{vendor} - {desc}", f"{-abs(total):.2f}"])
        xero_rows.append([vendor, inv_no or fn["filename"], date_str, date_str, desc, "1", f"{total:.2f}", "429", "Tax Exempt", ccy])

        bucket = summary_totals[(cat, ccy)]
        bucket["count"] += 1
        bucket["total"] += total
        bucket["tax"] += tax

    summary_rows = [
        [cat, ccy, int(vals["count"]), f"{vals['total']:.2f}", f"{vals['tax']:.2f}"]
        for (cat, ccy), vals in sorted(summary_totals.items())
    ]

    outputs = [
        (out_dir / "00_Master_Tax_Ledger.csv", ["Date", "Vendor", "InvoiceNumber", "Currency", "Total", "Tax", "Category", "Description", "PDFFile"], master_rows),
        (out_dir / "01_QuickBooks_Import.csv", ["Date", "Description", "Amount"], qbo_rows),
        (out_dir / "02_Xero_Bills_Import.csv", ["*ContactName", "*InvoiceNumber", "*InvoiceDate", "*DueDate", "*Description", "*Quantity", "*UnitAmount", "*AccountCode", "*TaxType", "Currency"], xero_rows),
        (out_dir / "03_Tax_Category_Summary.csv", ["Category", "Currency", "ReceiptCount", "TotalAmount", "TotalTax"], summary_rows),
    ]
    written: List[Path] = []
    for path, headers, rows in outputs:
        _write_csv(path, headers, rows)
        written.append(path)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="Gmail Invoice & Tax Receipt Local CLI Kit")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_q = sub.add_parser("query", help="Generate a Gmail tax-period search query")
    p_q.add_argument("--year", type=int, required=True)
    p_q.add_argument("--quarter", choices=["Q1", "Q2", "Q3", "Q4"], default=None)
    p_q.add_argument("--pdf-only", action="store_true")
    p_q.add_argument("--vendor", default=None)

    p_r = sub.add_parser("rename-plan", help="Preview CPA-standardized PDF filenames")
    p_r.add_argument("--input", type=Path, required=True)

    p_e = sub.add_parser("export-csv", help="Export Master, QuickBooks, Xero, and Summary CSVs")
    p_e.add_argument("--input", type=Path, required=True)
    p_e.add_argument("--out-dir", type=Path, required=True)

    args = parser.parse_args()
    if args.cmd == "query":
        print(build_gmail_query(args.year, args.quarter, args.pdf_only, args.vendor))
        return 0

    records = json.loads(args.input.read_text(encoding="utf-8"))
    if args.cmd == "rename-plan":
        print(json.dumps(build_cpa_filenames(records), indent=2))
        return 0
    if args.cmd == "export-csv":
        files = export_accounting_csvs(records, args.out_dir)
        print(json.dumps({"ok": True, "exported": [str(f) for f in files]}, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
