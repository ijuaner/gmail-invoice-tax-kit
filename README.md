# Gmail Invoice & Tax Receipt Kit (Zero-Cloud CLI + Templates)

Zero-dependency **Python 3** and **Node.js** toolkit for freelancers, LLC founders, and bookkeepers preparing quarterly or year-end tax packages from Gmail receipts — **without granting third-party cloud OAuth access (`gmail.readonly`) to your inbox**.

> **Want 1-click Gmail Side Panel scanning + automatic PDF attachment renaming + instant Tax ZIP?**
> Install [**MailLedger on Chrome Web Store (Free)**](https://chromewebstore.google.com/detail/lacjcddjjlemhbkdgnjgjekchpmfcmom) · [**Microsoft Edge Add-ons (Free)**](https://microsoftedge.microsoft.com/addons/detail/bflgegjnlgpkigdeiknkkhnfjjiidoeh) · [Website](https://mailledger.newideas.cc/) · [Step-by-Step Tax ZIP Guide](https://mailledger.newideas.cc/guides/export-gmail-receipts-to-zip-for-taxes/)

## What This Open-Source Kit Includes

1. **Tax-Period Gmail Query Builder (`query`)**: Generate exact, inclusive Gmail search filters for any tax year, quarter (`Q1`–`Q4`), month, PDF-only mode, or vendor list.
2. **CPA Filename Standardizer (`rename-plan`)**: Deterministically map raw invoice records to collision-safe filenames (`YYYY-MM-DD_Vendor_USD64.25_INV-771904.pdf`).
3. **Accounting CSV Exporter (`export-csv`)**: Export a normalized JSON invoice list into 4 ready-to-import accounting files with **UTF-8 BOM** and **spreadsheet formula-injection protection** (`=`, `+`, `-`, `@`):
   - `00_Master_Tax_Ledger.csv`
   - `01_QuickBooks_Import.csv` (3-column `Date,Description,Amount`)
   - `02_Xero_Bills_Import.csv` (Xero Bills schema)
   - `03_Tax_Category_Summary.csv` (Totals grouped by Schedule C category & currency)

## Quick Start (Python 3 — Zero Dependencies)

```bash
# 1. Generate a Q4 2026 Gmail PDF invoice search query
python3 python/gmail_tax_kit.py query --year 2026 --quarter Q4 --pdf-only

# 2. Preview CPA-standardized PDF filenames from sample data
python3 python/gmail_tax_kit.py rename-plan --input samples/sample-invoices.json

# 3. Export Master, QuickBooks, Xero, and Schedule C Summary CSVs locally
python3 python/gmail_tax_kit.py export-csv --input samples/sample-invoices.json --out-dir ./out
```

## Quick Start (Node.js 18+ — Zero Dependencies)

```bash
# 1. Generate a Full Tax Year 2026 Gmail search query
node bin/gmail-tax-kit.mjs query --year 2026

# 2. Export accounting CSVs locally
node bin/gmail-tax-kit.mjs export-csv --input samples/sample-invoices.json --out-dir ./out-node
```

## Copy-Paste Gmail Tax Queries

```text
# Full 2026 Tax Year — Invoices & Receipts
(invoice OR receipt OR "tax invoice" OR billing OR "payment confirmation" OR statement) after:2026/01/01 before:2027/01/01

# Q4 2026 PDF Attachments Only
(invoice OR receipt OR billing) has:attachment filename:pdf after:2026/10/01 before:2027/01/01
```

## Why Local-First Instead of Cloud Invoice Scrapers?

Traditional cloud tools (WellyBox, Dext, Expensify email forwarding) require continuous mailbox forwarding or offline OAuth tokens stored on remote servers. Both this open-source CLI kit and the [**MailLedger Chrome Extension**](https://chromewebstore.google.com/detail/lacjcddjjlemhbkdgnjgjekchpmfcmom) keep 100% of invoice parsing, PDF bundling, and CSV generation inside your own machine.

## Related Links

- Chrome Web Store (Live): https://chromewebstore.google.com/detail/lacjcddjjlemhbkdgnjgjekchpmfcmom
- MailLedger Home: https://mailledger.newideas.cc/
- Guide — Export Gmail Receipts to ZIP for Taxes: https://mailledger.newideas.cc/guides/export-gmail-receipts-to-zip-for-taxes/
- Zero-Cloud Privacy Architecture: https://mailledger.newideas.cc/privacy/
