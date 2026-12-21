# Market data and case inputs

**treasury.csv** contains 2,750 dated Treasury curves from January 2, 2015 through December 31, 2025. The case uses eleven complete calendar years, fixed at the latest completed year-end for the December 2026 portfolio project. Each observation contains nine nominal annualized par yields in **percent**. The daily observations are published constant-maturity curves derived from indicative quotes. They are not individual security transaction prices.

| Data | Origin and treatment |
| --- | --- |
| 2015–2024 | Extract dates and the nine specified columns from Treasury's 1990–2024 historical CSV. [Archive index](https://home.treasury.gov/interest-rates-data-csv-archive/) · [Original CSV](https://home.treasury.gov/system/files/276/yield-curve-rates-1990-2024.csv) |
| 2025 | Parse the nominal daily yield curve Atom XML feed, including the December 31, 2025 observation. [Annual XML](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=2025) · [Feed documentation](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed) |
| Case and funding assumptions | Fictional borrower, two close-out sets, opening fully margined positions, constant funding rate, hard limit, origination buffer and scenario liquidity costs. [case.json](case.json) |

The transformation keeps dates with published observations, sorts them in ascending order, checks for duplicate dates, and preserves the selected rates to two decimal places as quoted. It performs no forward-filling, holiday interpolation or outlier removal. Treasury changed its official curve-fitting methodology on December 6, 2021. Both regimes remain in the historical sample. [Treasury methodology](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology)

**Frozen CSV SHA-256:** `0196ca0fdf38ef0b6c02379d81208f08db8b12033668932a8efe238e4c40e947`

Run this optional command from the repository root to re-extract the source data. It needs internet access to the two official source files. Treasury may revise historical values after the project snapshot. The shipped CSV supports offline reproduction.

```bash
python tools/freeze_data.py --out treasury-rebuilt.csv
```

The extractor also accepts local raw source copies via `--archive path/to/archive.csv --feed path/to/year.xml`. SHA-256 hashes of the raw source bytes used here follow.

| Source | Digest |
| --- | --- |
| 1990–2024 archive | `258a594eb64e9d21d9e8574b0b8580b0a5230dce56bb284ec6aa49a9a260897f` |
| 2025 annual feed | `cc5379ee3ddf6f0abc6af82804a67a1d0a85f9b9b5c2fcc9d6755615c2e56972` |
