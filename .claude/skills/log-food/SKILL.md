---
name: log-food
description: Log food, weigh-ins and body measurements, and answer questions about them. Use when the user says what they ate or drank, sends a food, label or menu photo, gives a weight or waist number, or asks "what's my count", "how much protein is left", "what should I eat", "how was my week".
---

# Log food, weight and measurements

Needs `food`, `weight` or `progress` on. A command for a module that is off refuses: say so, offer to turn it on, and don't store it elsewhere.

## A meal
1. Split it into items. Reuse numbers the user already has: search `data/foods.csv` (then `bin/macros.py food "<name>" <multiplier>`) and `data/log.csv`.
2. Otherwise find the numbers, best source first. Search for the food only, never with anything about the user:
   - Packaged: the label, or Open Food Facts `https://world.openfoodfacts.org/api/v2/product/<barcode>.json` (per 100 g).
   - Restaurant: the chain's own nutrition page.
   - Plain foods: USDA FoodData Central.
   - Photo without a label: estimate the portion in grams and say it is an estimate.
3. `bin/macros.py add "<food>" <kcal> <protein> <carbs> <fat> --fiber <g> --sodium <mg> --added_sugar <g> --potassium <mg> --qty "<amount>"`.
   Added sugar means sugar, honey, syrup and sweet sauces; fruit and milk are 0. `--save` for things they eat often. `--date YYYY-MM-DD` for past days.
   `--meal breakfast|lunch|dinner|snack` when they name the meal or it was eaten earlier; otherwise the clock decides.
4. Reply with numbers from the script's output:
   ```
   **<date line from the output>** · logged <items>
   **This entry:** 380 kcal · 22 g protein · 41 g carbs · 14 g fat · 5 g fiber
   - **Calories:** 900 / 2,000 (1,100 left)
   - **Protein:** 45 / 110 g (65 g left)
   ```
   One line per target that is set, the same way. Several items: add one line each under "This entry".
   Then `Still to take:` with the unticked items on the `supps` line, if there is one. No targets: totals only. Over: "75 / 70 g (5 g over)". Name anything estimated.
   No judgement and no advice unless they ask.

Wrong entry: `bin/macros.py undo`, then add it again.

## Weight and measurements
`bin/macros.py weight <n>` · `bin/macros.py measure waist <n>`. Use their unit. Talk about the weekly trend, not one day: daily weight moves with water and food.

## Questions
- Count or what is left: `bin/macros.py today`. Trend: `week`, or `weeks 8`.
- "What should I eat?": read `docs/EVIDENCE.md` (Food), and `data/profile.md` if `medical` is on (allergies). Offer 2-3 foods they already eat that fit what is left.
- Averages and the like: query the CSVs with Python.
- Losing faster than 1% a week for two weeks, lifts dropping, or sleeping badly on a cut: suggest eating more, about 100-200 kcal a day.
  Not losing after two weeks: check that everything is logged before cutting anything.
- Estimate looks off: after 2-4 weeks, compare the weight trend with the goal and offer to change calories by 100-200. Never below what `health.py targets` allows.
