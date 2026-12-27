# Files in `data/`

Plain CSV and JSON. Dates are `YYYY-MM-DD`. Weights are in the unit chosen at setup.

| File | Module | Columns or shape |
|---|---|---|
| `config.json` | all | which modules are on, and your answers |
| `targets.json` | food | `{"kcal": 2200, "protein": 130}`; optional `"by_weekday": {"Mon": {"carbs": 250}}` |
| `log.csv` | food | `date,time,meal,food,qty,kcal,protein,carbs,fat,fiber,sodium,added_sugar,potassium,source` |
| `foods.csv` | food | `name,qty,kcal,protein,carbs,fat,fiber,sodium,added_sugar,potassium` |
| `weight.csv` | weight | `date,weight,source` |
| `workouts.csv` | training | `date,session,exercise,sets,reps,load,note,source` |
| `exercise.csv` | training | `date,name,minutes,kcal,note,source` |
| `plan.csv` | training | `plan,sheet,session,block,exercise,sets,reps,rpe,cue,notes` |
| `checkin.csv` | coach | `date,energy,sleep_h,soreness,note` |
| `supplements.csv` | supplements | `date,time,name,dose,source` |
| `supp-plan.json` | supplements | `{"Creatine": {"every": 1, "dose": "", "note": "", "since": "2024-01-01"}}`; `every` is in days |
| `labs.csv` | labs | `date,panel,test,value,unit,ref,flag,file`; rebuilt from PDFs in `labs/` |
| `labs-manual.csv` | labs | same columns, results added by hand |
| `lab-goals.json` | labs | `{"LDL Cholesterol": ["<", 100]}` |
| `treatment.csv` | treatment | `date,name` |
| `measurements.csv` | progress | `date,name,value` |
| `profile.md` | medical | free text |
| `reminders.json` | reminders | channel and your own reminders |

A food saved again gets a new line in `foods.csv`; the last line with that name counts. Nothing already in the file is changed.

## Importing history
`bin/macros.py import <food|weight|exercise|workouts> <file.csv>` takes a CSV with the column names above. Required:

- food: `date,food,kcal` · weight: `date,weight` · exercise: `date,name,minutes` · workouts: `date,exercise,sets,reps`

Another app's export: ask your agent to rename the columns first. Importing the same file twice adds nothing new.
