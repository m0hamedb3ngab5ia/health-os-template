---
name: supplements
description: Log supplements, keep a daily checklist, and check whether one is worth taking against the user's own food log and labs. Use when the user says they took a supplement, asks what to take, or mentions one (vitamin D, omega-3, magnesium, creatine, iron, B12, zinc).
---

# Supplements (module `supplements`)

## Log
- Taken: `bin/macros.py supp "<name>" ["<dose>"]`. Without a dose ("my usual") it uses the one on the checklist.
- Checklist: `bin/macros.py supp-plan "<name>" <every N days | off> ["<dose>"] [--note "with food"]`. `bin/macros.py today` shows what is still open.

## "Should I take X?"
Answer from data, not habit. Use only modules that are on; say "unknown" when the data is missing.

| Supplement | Worth looking at when | Check |
|---|---|---|
| Vitamin D | low 25-hydroxy vitamin D, or little sun (then test) | labs |
| Iron | low ferritin or hemoglobin, and a clinician agrees; never blind | labs |
| B12 | low B12, or little or no animal food | labs, food log |
| Omega-3 | fish less than about twice a week | `bin/macros.py week` |
| Fiber | well under the fiber target | `bin/macros.py week` |
| Magnesium | a clinician found it low; the food log does not track it | labs, else unknown |
| Creatine | they lift and want more strength or size | training on |

1. For each: recommend, not needed, or unknown, with the number behind it.
2. Before stating a dose or upper limit, open that nutrient's fact sheet from the NIH Office of Dietary Supplements
   (https://ods.od.nih.gov/factsheets/list-all/) and cite it.
3. Always ask whether they take medicine, are pregnant, or have kidney or liver disease. If so, their pharmacist or clinician decides.
   Don't save the answer unless `medical` is on.
4. Prefer food first, and a retest over taking something forever.

## Timing (confirm on the fact sheet)
- Iron: away from coffee, tea, milk and calcium, with some vitamin C. Upset stomach: stop and ask their clinician. Retest rather than carry on.
- Vitamin D: with a meal that has fat.
- Creatine: daily; the hour doesn't matter.
