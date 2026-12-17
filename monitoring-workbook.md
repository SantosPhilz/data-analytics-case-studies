# Two-wave monitoring workbook

**Sample workbook.** Region labels, sites, sample IDs, and indicator values are all synthetic. No original workbook data, labels, institution names, or geographical identifiers were used.

[Open the Excel workbook](Monitoring_Sample.xlsx). Start on **Summary** for the two wave results and the comparison chart. Then open **Cohort audit** to see how many people had both responses and whether baseline outcomes differ for the people missing follow-up. **Sample records** contains the inputs and calculated flags.

- **All respondents:** each wave uses its own responding and eligible denominator.
- **Matched cohort:** both waves use the same sample IDs, eligible and responding in both periods.
- **Nonresponse check:** compares baseline outcome rates for matched respondents and baseline respondents eligible in both waves who did not respond at follow-up.
- Changes are percentage points, not percent changes. A true zero is an observed outcome. A blank is missing. Do not combine counts across indicators without deduplicating the repeated sample IDs.

## Rebuild and verify

```bash
python -m pip install -r requirements.txt
python build.py
python -m unittest -v test_workbook
```

The reproducible builder stores both Excel formulas and independently calculated cached values for static previews. Tests inspect the actual generated file, its cached results, and formula references. Excel will recalculate formulas upon opening or edits; an interactive Excel session was not required for this build.
