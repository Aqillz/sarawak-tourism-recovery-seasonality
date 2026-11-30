"""Download official reports and extract their original wide tables."""

import argparse
import csv
import hashlib
import json
import re
from calendar import month_abbr
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MONTHS = list(month_abbr)[1:]
ROW = re.compile(r"^(.+?) ((?:[\d,]+ +){12}[\d,]+)$")


def extract(report_path):
    import pdfplumber

    with pdfplumber.open(report_path) as report:
        if len(report.pages) != 1:
            raise ValueError(f"Review the page layout of {report_path.name}")
        # Narrow spacing keeps adjacent six-digit values in their own columns.
        lines = report.pages[0].extract_text(x_tolerance=0.45).splitlines()
    for line in lines[2:]:
        match = ROW.fullmatch(line.strip())
        if match:
            label, numbers = match.groups()
            yield [label, *(int(n.replace(",", "")) for n in numbers.split())]
        elif re.search(r"\d[\d,]*(?: +\d[\d,]*){5}", line):
            raise ValueError(f"Could not extract a complete row from {report_path.name}: {line}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Download reports missing from data/raw")
    args = parser.parse_args()
    sources = json.loads((ROOT / "data" / "sources.json").read_text(encoding="utf-8"))
    hashes = {}
    for period, url in sorted(sources.items()):
        report = RAW / f"mtcp-{period}.pdf"
        if args.fetch and not report.exists():
            with urlopen(Request(url, headers={"User-Agent": "Sarawak-arrivals-analysis/1.0"}), timeout=45) as response:
                payload = response.read()
            if not payload.startswith(b"%PDF"):
                raise ValueError(f"Expected a PDF for {period}")
            report.write_bytes(payload)
        rows = list(extract(report))
        expected = 33 if int(period[:4]) <= 2023 else 42
        if len(rows) != expected or len({row[0] for row in rows}) != expected:
            raise ValueError(f"{period}: expected {expected} distinct report rows, found {len(rows)}")
        with report.with_suffix(".csv").open("w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(["source_label", *MONTHS, "published_total"])
            writer.writerows(rows)
        hashes[period] = hashlib.sha256(report.read_bytes()).hexdigest()
    (RAW / "pdf_sha256.json").write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")
    print(f"Extracted {len(hashes)} official reports")


if __name__ == "__main__":
    main()
