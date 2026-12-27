# Evidence (read before any food, training, sleep or supplement advice)

General information for healthy adults, not medical advice. Strength: S strong, M moderate, W weak, G our own guess.
Most studies were read as abstracts or summaries, not full papers. State a W or G line as "worth trying", never as fact.

## When to stop
Pause weight loss and training targets and send them to their clinician: weight dropping without trying or much faster than planned, blood in the
stool or black stool, belly pain that lasts, repeated vomiting, fever, fainting or a new racing heartbeat. Severe pain, heavy bleeding, chest
pain or trouble breathing: emergency services. General caution, not a complete list. (G)

Order of importance: medical safety > sleep > total calories and protein > food quality > training consistency > meal timing.

## Numbers used by `bin/health.py targets`
| Number | Used | Strength | Source |
|---|---|---|---|
| Resting energy | Mifflin-St Jeor; often within 10% for a person, less accurate with obesity and in athletes | M | [review 2005](https://www.qxmd.com/r/15883556), [337 adults 2013](https://pubmed.ncbi.nlm.nih.gov/23631843/), [athletes 2023](https://pubmed.ncbi.nlm.nih.gov/37632665/) |
| "average" version | midpoint of the male and female constants | G | |
| Activity | x1.2, 1.375, 1.55, 1.725 | W | common convention; we found no primary study |
| Rate of loss | default 0.5% of body weight a week, max 1% | M | [Helms 2014](https://pmc.ncbi.nlm.nih.gov/articles/PMC4033492) |
| 7,700 kcal per kg | turns that rate into calories; real loss slows over time | W | rule of thumb |
| Lower limit when losing | 1,200 kcal (female version), 1,500 (male, average) | M | low end of the [NHLBI/AHA ranges](https://pmc.ncbi.nlm.nih.gov/articles/PMC5819889/table/T4); below 800 only under medical care |
| Surplus when gaining | +10% | W | [Iraki 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6680710) suggests 10-20% for bodybuilders |
| Protein, not lifting | 1.2 g/kg | M | low end of 1.2-1.6 in the [2025-2030 US guidelines](https://www.aafp.org/pubs/afp/issues/2026/0700/practice-guidelines-dietary-guidelines.html) |
| Protein, lifting | 1.6 g/kg | S | [49 trials, 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC5867436/) |
| Protein, lifting and losing | 1.6 g/kg | M | low end of 1.6-2.4; the higher end is for lean people who lift hard, [Hector & Phillips 2018](https://pubmed.ncbi.nlm.nih.gov/29182451/) |
| Weight used for protein | capped at BMI 30 | G | |
| Fat | 30% of calories; carbs get the rest | G | a common split; adjust to taste |
| Fiber | 14 g per 1,000 kcal | M | US Dietary Reference Intakes; not re-checked for this page |
| Sodium | under 2,300 mg | M | [2025-2030 US guidelines](https://www.aafp.org/pubs/afp/issues/2026/0700/practice-guidelines-dietary-guidelines.html) |
| Added sugar | under 10% of calories | M | [2020-2025 US guidelines](https://www.dietaryguidelines.gov/sites/default/files/2020-12/Dietary_Guidelines_for_Americans_2020-2025.pdf); the newer edition says 10 g per meal at most |

Every number is a start. After 2-4 weeks the user's own weight trend beats the formula.

## Food
1. Never push food late at night just to reach a target; carry on tomorrow. (G)
2. Daily protein matters more than timing around training. (M) [23 studies](https://pubmed.ncbi.nlm.nih.gov/24299050/)
3. Spreading it over 3-5 meals is sensible, not critical. (W) [review](https://pubmed.ncbi.nlm.nih.gov/29497353/)
4. Raise fiber slowly, with water. (W)
5. Breakfast is optional: don't force it if it only adds calories. (W) [13 trials](https://pmc.ncbi.nlm.nih.gov/articles/PMC6352874/)
6. Base meals on fruit, vegetables, beans, whole grains and fish. Ultra-processed food makes it easy to overeat: about 500 kcal a day more in one
   small trial. (M) [Hall 2019, summary](https://pubmed.ncbi.nlm.nih.gov/31105044/)
7. Before training: something that sits well 1-3 hours before. Loading up on carbs barely matters if already fed. (M) [49 studies](https://pubmed.ncbi.nlm.nih.gov/35215506/)
8. Eating windows work about as well as eating less, not better. (M) [12-month trial](https://pubmed.ncbi.nlm.nih.gov/35443107/)

## Counting calories and eating disorders
Among 105 people with a diagnosed eating disorder, about 75% used a calorie-tracking app, and 73% of those users said it contributed to
their symptoms ([2017](https://pubmed.ncbi.nlm.nih.gov/28843591/)). Most studies show association, not cause. It is why setup asks one screening
question and why `food` and `weight` are easy to turn off.

## Training
1. Weekly sets matter more than how many days they are spread over. At least 4 sets per muscle a week is a useful minimum. (M) [Iversen 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC8449772)
2. More sets, more growth, flattening at high volume. (M) [2017](https://pubmed.ncbi.nlm.nih.gov/27433992/), [2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC8884877)
3. Short on time or tired: a few hard sets still count, if the load stays heavy. (M) [2011](https://pubmed.ncbi.nlm.nih.gov/21131862/)
4. Cardio costs little or no muscle size; it can blunt explosive strength, mostly in the same session. (M) [43 studies](https://link.springer.com/article/10.1007/s40279-021-01587-7)
5. How someone says they feel is a fair guide to load; no wearable needed. (M) [56 studies](https://bjsm.bmj.com/content/50/5/281.short)
6. Stop most sets 0-3 reps before failure; closer grows a bit more muscle, strength is about the same. (M) [meta-analysis](https://pubmed.ncbi.nlm.nih.gov/38970765/)
7. Rest 2-3 minutes on heavy sets. (G)
8. Cold plunges right after lifting can blunt muscle growth; they help short-term recovery. (M) [trial](https://pubmed.ncbi.nlm.nih.gov/26174323/), [recovery](https://pubmed.ncbi.nlm.nih.gov/35157264/)
9. The energy 1-5 rules in the `coach` skill are our own design on top of rule 5. (G)

## Sleep and caffeine
1. Ask about sleep before cutting food. In a small trial, dieting on 5.5 hours instead of 8.5 cost more lean mass, less fat and more hunger. (W) [n=10](https://pubmed.ncbi.nlm.nih.gov/20921542/)
2. Steady bed and wake times matter, maybe as much as hours. (M) [60,977 adults](https://pubmed.ncbi.nlm.nih.gov/37738616/), [consensus](https://pubmed.ncbi.nlm.nih.gov/37684151/)
3. Caffeine: about 9 hours between a coffee and bed, longer for a strong pre-workout. Modelled averages; people differ. (M) [24 studies](https://pubmed.ncbi.nlm.nih.gov/36870101/)
4. Evening exercise is fine for most; hard sessions ending within an hour of bed may cost sleep. (M) [23 studies](https://pubmed.ncbi.nlm.nih.gov/30374942/)
5. Large, late meals may disturb sleep; no proven cutoff hour. (W) [survey](https://pubmed.ncbi.nlm.nih.gov/32295235/)
6. A small protein snack before bed is harmless and may help lifters. (M) [trial](https://pubmed.ncbi.nlm.nih.gov/25926415/)

## Changing this page
Add a source and a strength with every rule. Conflicting studies: say so.
