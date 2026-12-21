"""Rebuild the frozen 2015–2025 panel from two original U.S. Treasury sources."""

from __future__ import annotations

import argparse
import csv
import io
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path
from urllib.request import urlopen

ARCHIVE = "https://home.treasury.gov/system/files/276/yield-curve-rates-1990-2024.csv"
FEED = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=2025"
)
TENORS = ("6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr", "20 Yr", "30 Yr")
FIELDS = ("BC_6MONTH", *[f"BC_{y}YEAR" for y in (1, 2, 3, 5, 7, 10, 20, 30)])
COLUMNS = ("date", "6m", "1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y")


def raw(path, url):
    if path:
        return path.read_bytes()
    with urlopen(url, timeout=60) as response:
        return response.read()


def freeze(archive, feed):
    quotes = []
    for row in csv.DictReader(io.StringIO(archive.decode("utf-8-sig"))):
        day = datetime.strptime(row["Date"], "%m/%d/%y").date()
        if 2015 <= day.year <= 2024:
            quotes.append((day, [float(row[k]) for k in TENORS]))
    for record in ET.fromstring(feed).findall(".//{*}properties"):
        day = date.fromisoformat(record.findtext("{*}NEW_DATE")[:10])
        if day.year != 2025:
            raise ValueError("Unexpected XML feed year")
        quotes.append((day, [float(record.findtext("{*}" + k)) for k in FIELDS]))
    quotes.sort()
    if len(quotes) != len({day for day, _ in quotes}):
        raise ValueError("Duplicate observation")
    if (quotes[0][0], quotes[-1][0]) != (date(2015, 1, 2), date(2025, 12, 31)):
        raise ValueError("Incomplete sample")
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(COLUMNS)
    for day, rates in quotes:
        writer.writerow([day, *[f"{r:.2f}" for r in rates]])
    return buf.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archive", type=Path, help="Optional local copy of Treasury archive"
    )
    parser.add_argument("--feed", type=Path, help="Optional local copy of Treasury XML")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_bytes(
        freeze(raw(args.archive, ARCHIVE), raw(args.feed, FEED)).encode()
    )
