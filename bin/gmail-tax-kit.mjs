#!/usr/bin/env node
/**
 * Zero-dependency Node.js CLI for Gmail tax invoice query generation,
 * CPA PDF filename standardization, and accounting CSV exports.
 * Companion open-source kit for MailLedger (https://mailledger.newideas.cc/).
 */

import fs from "node:fs";
import path from "node:path";

const QUARTERS = {
  Q1: ["01/01", "04/01"],
  Q2: ["04/01", "07/01"],
  Q3: ["07/01", "10/01"],
  Q4: ["10/01", null],
};

function sanitizeCell(value) {
  const s = value == null ? "" : String(value);
  const safe = /^-?\d+(?:\.\d+)?$/.test(s) ? s : /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
  return /[",\r\n]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe;
}

function slug(text, maxLen = 36) {
  return (
    String(text || "")
      .trim()
      .replace(/[^A-Za-z0-9._-]+/g, "_")
      .replace(/_+/g, "_")
      .replace(/^_|_$/g, "")
      .slice(0, maxLen) || "Unknown"
  );
}

function buildQuery({ year, quarter, pdfOnly, vendor }) {
  const parts = ['(invoice OR receipt OR "tax invoice" OR billing OR "payment confirmation" OR statement)'];
  if (vendor) parts.push(`("${vendor.trim()}")`);
  if (pdfOnly) parts.push("has:attachment filename:pdf");
  let after = `${year}/01/01`;
  let before = `${year + 1}/01/01`;
  if (quarter) {
    const q = QUARTERS[quarter.toUpperCase()];
    if (!q) throw new Error(`Invalid quarter: ${quarter}`);
    after = `${year}/${q[0]}`;
    before = q[1] ? `${year}/${q[1]}` : `${year + 1}/01/01`;
  }
  parts.push(`after:${after} before:${before}`);
  return parts.join(" ");
}

function writeCsv(filePath, headers, rows) {
  const lines = [headers.map(sanitizeCell).join(",")];
  for (const row of rows) lines.push(row.map(sanitizeCell).join(","));
  fs.writeFileSync(filePath, "\uFEFF" + lines.join("\r\n") + "\r\n", "utf8");
}

function parseArgs(argv) {
  const [cmd, ...rest] = argv;
  const opts = {};
  for (let i = 0; i < rest.length; i += 1) {
    const k = rest[i];
    if (k === "--pdf-only") opts.pdfOnly = true;
    else if (k.startsWith("--")) {
      opts[k.slice(2)] = rest[i + 1];
      i += 1;
    }
  }
  return { cmd, opts };
}

const { cmd, opts } = parseArgs(process.argv.slice(2));
if (cmd === "query") {
  console.log(
    buildQuery({
      year: Number(opts.year || new Date().getFullYear()),
      quarter: opts.quarter,
      pdfOnly: Boolean(opts.pdfOnly),
      vendor: opts.vendor,
    })
  );
} else if (cmd === "export-csv") {
  const records = JSON.parse(fs.readFileSync(opts.input, "utf8"));
  const outDir = path.resolve(opts["out-dir"] || "./out");
  fs.mkdirSync(outDir, { recursive: true });
  const seen = new Map();
  const master = [];
  const qbo = [];
  const xero = [];
  const summaryMap = new Map();

  for (const r of records) {
    const ccy = String(r.currency || "USD").toUpperCase();
    const total = Number(r.total || 0);
    const tax = Number(r.tax || 0);
    const inv = r.invoiceNumber ? `_${slug(r.invoiceNumber, 24)}` : "";
    const base = `${slug(r.date || "0000-00-00", 16)}_${slug(r.vendor || "Vendor", 28)}_${ccy}${total.toFixed(2)}${inv}`;
    const count = (seen.get(base) || 0) + 1;
    seen.set(base, count);
    const pdfFile = `${base}${count > 1 ? `_${count}` : ""}.pdf`;
    const cat = r.category || "Uncategorized";
    const desc = r.description || `${r.vendor} invoice`;

    master.push([r.date, r.vendor, r.invoiceNumber || "", ccy, total.toFixed(2), tax.toFixed(2), cat, desc, pdfFile]);
    qbo.push([r.date, `${r.vendor} - ${desc}`, (-Math.abs(total)).toFixed(2)]);
    xero.push([r.vendor, r.invoiceNumber || pdfFile, r.date, r.date, desc, "1", total.toFixed(2), "429", "Tax Exempt", ccy]);

    const key = `${cat}||${ccy}`;
    const agg = summaryMap.get(key) || { cat, ccy, count: 0, total: 0, tax: 0 };
    agg.count += 1;
    agg.total += total;
    agg.tax += tax;
    summaryMap.set(key, agg);
  }

  writeCsv(path.join(outDir, "00_Master_Tax_Ledger.csv"), ["Date", "Vendor", "InvoiceNumber", "Currency", "Total", "Tax", "Category", "Description", "PDFFile"], master);
  writeCsv(path.join(outDir, "01_QuickBooks_Import.csv"), ["Date", "Description", "Amount"], qbo);
  writeCsv(path.join(outDir, "02_Xero_Bills_Import.csv"), ["*ContactName", "*InvoiceNumber", "*InvoiceDate", "*DueDate", "*Description", "*Quantity", "*UnitAmount", "*AccountCode", "*TaxType", "Currency"], xero);
  writeCsv(
    path.join(outDir, "03_Tax_Category_Summary.csv"),
    ["Category", "Currency", "ReceiptCount", "TotalAmount", "TotalTax"],
    Array.from(summaryMap.values()).map((a) => [a.cat, a.ccy, a.count, a.total.toFixed(2), a.tax.toFixed(2)])
  );
  console.log(JSON.stringify({ ok: true, outDir, files: 4 }, null, 2));
} else {
  console.error("Usage: gmail-tax-kit.mjs <query|export-csv> [options]");
  process.exit(1);
}
