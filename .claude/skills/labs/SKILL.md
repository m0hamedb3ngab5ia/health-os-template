---
name: labs
description: Import blood test results, show trends and out-of-range values, track lab goals, and log recurring treatment dates. Use when the user uploads or mentions a lab report or blood test, asks about a marker (cholesterol, A1c, vitamin D, iron), or says they had a recurring treatment such as an injection.
---

# Labs and treatments (modules `labs`, `treatment`)

Never commit or upload results. Not a diagnosis: anything out of range goes to their clinician.

## Add a report
- **Any lab** (PDF, photo, portal): read it, list date, test, value, unit and reference range, and ask the user to check the list. Then per result:
  `bin/labs.py add <collection date> "<test>" <value> --unit <u> --ref <low-high>`. The flag is worked out from the range; pass `--flag` if the report shows one, or if the
  command says it could not read the range.
  Reuse test names from `bin/labs.py latest`, so trends line up. Don't save name, birth date, address or ID numbers.
- **LabCorp PDF**: save it as `data/labs/labcorp-YYYY-MM-DD.pdf` (collection date) and run `bin/labs.py import`. It is parsed on this
  computer and needs `pdftotext`. Compare a few values with the PDF: layouts change.

Mixed units (ng/mL and nmol/L) break a trend: convert to the unit already used and say so.

## Read results
`latest` · `flags 1` (last draw) · `trend <test>` · `goals` · `due`.
Reply with what is out of range first, with value, range and change since last time, then one line on what it generally relates to, then questions
worth asking their clinician. Don't explain away a flag. A value far outside its range: tell them to call their clinician today.

## Goals
Only numbers they agreed with a clinician: `bin/labs.py goal "<test>" "<" 100`.

## Treatments
`bin/labs.py dose "<name>" [date]` · `doses` · `cycle "<name>" <test>...` lines up each draw with the days since the last dose.
Never suggest changing a dose or its timing.
