"""python3 -m unittest discover tests   (temp folder and made-up numbers; never touches data/)"""
import contextlib, csv, datetime as dt, io, json, os, re, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["HEALTH_OS_DATA"] = tempfile.mkdtemp()  # before importing: nothing here may reach the real data/
sys.path.insert(0, str(ROOT / "bin"))
import chat, coach, health, labs, macros, remind  # noqa: E402

ADULT = {"safety_screen": "no", "age": 40, "height_cm": 170, "formula_sex": "average", "activity": "light", "goal": "maintain"}


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name) / "data"
        self.addCleanup(self.tmp.cleanup)

    def run_cli(self, script, *args, ok=True):
        env = {**os.environ, "HEALTH_OS_DATA": str(self.data)}
        r = subprocess.run([sys.executable, str(ROOT / "bin" / f"{script}.py"), *args], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode == 0, ok, f"{script} {args}: {r.stdout}{r.stderr}")
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout + r.stderr

    def on(self, *mods):
        self.run_cli("health", "init")
        self.run_cli("health", "on", *mods)

    def rows(self, name):
        with (self.data / name).open(newline="") as f:
            return list(csv.DictReader(f))


class OptIn(Cli):
    def test_everything_is_off_until_asked(self):
        self.assertIn("not set up", self.run_cli("macros", "today", ok=False))
        self.run_cli("health", "init")
        for script, *args in (("macros", "add", "Egg", "70", "6", "0", "5"), ("macros", "weight", "80"), ("macros", "lift", "Squat", "3", "5"),
                              ("macros", "supp", "Zinc"), ("macros", "measure", "waist", "80"), ("labs", "add", "2024-01-02", "TSH", "2"),
                              ("labs", "dose", "Shot"), ("coach", "checkin", "3", "7", "2"), ("remind", "list"), ("health", "targets")):
            self.assertIn("is off", self.run_cli(script, *args, ok=False))
        self.assertEqual([p.name for p in self.data.iterdir()], ["config.json"])

    def test_opting_out_stops_storing_and_names_files(self):
        self.on("weight")
        self.run_cli("macros", "weight", "80")
        self.assertIn("weight.csv", self.run_cli("health", "off", "weight"))
        self.run_cli("macros", "weight", "81", ok=False)
        self.assertEqual(len(self.rows("weight.csv")), 1)

    def test_reports_do_not_read_parts_that_are_off(self):
        self.on("training", "food")
        self.run_cli("health", "off", "food")
        (self.data / "log.csv").write_text("broken\n1\n")  # reading it would crash
        (self.data / "weight.csv").write_text("broken\n1\n")
        for c in ("today", "week", "weeks"):
            self.run_cli("macros", c)

    def test_linux_schedule_keeps_the_data_folder(self):
        out, real = io.StringIO(), remind.platform.system
        remind.platform.system = lambda: "Linux"
        try:
            with contextlib.redirect_stdout(out):
                remind.install([9])
        finally:
            remind.platform.system = real
        self.assertIn(f"HEALTH_OS_DATA={os.environ['HEALTH_OS_DATA']}", out.getvalue())

    def test_coach_needs_training(self):
        self.run_cli("health", "init")
        self.run_cli("health", "on", "coach", ok=False)
        self.run_cli("health", "on", "coach", "training")
        self.run_cli("health", "off", "training", ok=False)

    def test_setup_resumes_and_finishes(self):
        self.on("food")
        self.run_cli("health", "off", *[m for m in health.MODULES if m != "food"])
        self.assertIn("questions): units, goal_note, safety_screen\n", self.run_cli("health", "status"))
        for k in ("units", "goal_note"):
            self.run_cli("health", "set", k, "skip")
        self.run_cli("health", "set", "safety_screen", "yes")  # then the formula inputs are never asked
        self.assertIn("setup: complete", self.run_cli("health", "status"))

    def test_screen_yes_forgets_formula_answers_and_blocks_estimate(self):
        self.on("food")
        for k, v in {**ADULT, "start_weight": 70}.items():
            self.run_cli("health", "set", k, str(v))
        self.run_cli("health", "targets", "--write")
        self.run_cli("health", "set", "safety_screen", "yes")
        self.assertEqual(json.loads((self.data / "config.json").read_text())["answers"], {"safety_screen": "yes"})
        self.assertIn("no calorie estimate", self.run_cli("health", "targets", ok=False))
        self.assertFalse((self.data / "targets.json").exists())
        self.assertNotIn("no targets", self.run_cli("health", "doctor"))
        self.run_cli("health", "target", "kcal", "2300")  # numbers from a clinician still work

    def test_units_cannot_silently_relabel_data(self):
        self.on("weight")
        self.run_cli("macros", "weight", "80")
        self.run_cli("health", "set", "units", "imperial", ok=False)
        self.run_cli("health", "set", "units", "metric")

    def test_bad_answers_are_refused(self):
        self.run_cli("health", "init")
        for k, v in (("age", "abc"), ("age", "nan"), ("rate_pct", "3"), ("units", "stone"), ("nope", "1")):
            self.run_cli("health", "set", k, v, ok=False)


    def test_answers_nobody_needs_are_not_saved(self):
        self.run_cli("health", "init")
        for k, v in (("age", "40"), ("start_weight", "80"), ("labs_every_days", "90")):
            self.assertIn("not saved", self.run_cli("health", "set", k, v, ok=False))
        self.run_cli("health", "on", "food")
        self.run_cli("health", "set", "age", "40", ok=False)  # before the safety question
        for k, v in {**ADULT, "start_weight": 70}.items():
            self.run_cli("health", "set", k, str(v))
        self.assertIn("forgot", self.run_cli("health", "off", "food"))
        self.assertEqual(json.loads((self.data / "config.json").read_text())["answers"], {})

    def test_targets_keep_your_extras_and_very_low_needs_a_clinician(self):
        self.on("food")
        for k, v in {**ADULT, "start_weight": 70}.items():
            self.run_cli("health", "set", k, str(v))
        self.run_cli("health", "target", "potassium", "3000")
        self.run_cli("health", "targets", "--write")
        self.run_cli("health", "target", "kcal", "900", ok=False)
        t = json.loads((self.data / "targets.json").read_text())
        self.assertEqual((t["potassium"], t["kcal"] > 1500), (3000, True))
        self.run_cli("health", "target", "kcal", "900", "--clinician")


class Targets(unittest.TestCase):
    def test_formula(self):
        t, _ = health.estimate({**ADULT, "formula_sex": "male"}, 80, False)
        self.assertEqual(t["kcal"], round((800 + 1062.5 - 200 + 5) * 1.375, -1))
        self.assertEqual(t["protein"], 96)
        self.assertAlmostEqual(t["protein"] * 4 + t["carbs"] * 4 + t["fat"] * 9, t["kcal"], delta=10)

    def test_protein_when_training_and_losing(self):
        t, notes = health.estimate({**ADULT, "goal": "lose", "rate_pct": 0.5}, 80, True)
        self.assertEqual(t["protein"], 128)
        self.assertTrue(any("1.6-2.4" in n for n in notes))

    def test_losing_has_a_floor(self):
        a = {**ADULT, "goal": "lose", "rate_pct": 1, "formula_sex": "female", "activity": "sedentary", "height_cm": 155, "age": 60}
        t, notes = health.estimate(a, 70, False)
        self.assertEqual(t["kcal"], 1200)
        self.assertTrue(any("clinician" in n for n in notes))

    def test_refusals(self):
        for change, kg in (({"safety_screen": "yes"}, 70), ({"safety_screen": "skip"}, 70), ({"safety_screen": None}, 70), ({"age": 17}, 70),
                           ({"goal": "lose"}, 50), ({"age": "skip"}, 70), ({}, None)):
            with self.assertRaises(ValueError):
                health.estimate({**ADULT, **change}, kg, True)


class Tracking(Cli):
    def test_food(self):
        self.on("food")
        self.run_cli("health", "target", "kcal", "2000", "protein", "100")
        self.run_cli("macros", "add", "Rice", "200", "4", "45", "0", "--fiber", "1", "--date", "2024-03-01", "--save")
        out = self.run_cli("macros", "food", "rice", "2", "--date", "2024-03-01")
        self.assertIn("Fri Mar 1, 2024", out)
        self.assertRegex(out, r"kcal\s+600 kcal / 2000 .*left 1400")
        self.assertNotIn("weight", out)
        self.run_cli("macros", "undo")
        self.assertEqual(len(self.rows("log.csv")), 1)
        self.run_cli("macros", "add", "Bad", "-5", "0", "0", "0", ok=False)
        self.run_cli("macros", "add", "Bad", "nan", "0", "0", "0", ok=False)

    def test_undo_takes_the_last_food_logged_never_an_imported_one(self):
        self.on("food")
        f = Path(self.tmp.name) / "x.csv"
        f.write_text("date,food,kcal\n2024-02-01,Imported,70\n")
        foods = lambda: [r["food"] for r in self.rows("log.csv")]
        self.run_cli("macros", "add", "First", "100", "1", "1", "1", "--date", "2024-03-01")
        self.run_cli("macros", "add", "Second", "100", "1", "1", "1", "--date", "2024-01-01")  # logged later, for an earlier day
        self.run_cli("macros", "import", "food", str(f))
        self.assertIn("Second", self.run_cli("macros", "undo"))
        self.assertEqual(foods(), ["Imported", "First"])
        self.assertIn("First", self.run_cli("macros", "undo"))
        self.assertIn("nothing to undo", self.run_cli("macros", "undo", ok=False))
        self.assertEqual(foods(), ["Imported"])

    def test_undo_skips_imported_rows_at_the_end_of_an_older_log(self):
        self.on("food")
        (self.data / "log.csv").write_text("date,time,meal,food,qty,kcal,protein,carbs,fat,fiber,sodium,added_sugar,potassium,source\n"
                                           "2024-01-01,08:00,breakfast,Mine,,100,,,,,,,,log\n2024-02-01,,,Theirs,,70,,,,,,,,import\n")
        self.assertIn("Mine", self.run_cli("macros", "undo"))
        self.assertEqual([r["food"] for r in self.rows("log.csv")], ["Theirs"])

    HEAD = "name,qty,kcal,protein,carbs,fat,fiber,sodium,added_sugar,potassium"

    def save_egg(self, before):
        """foods.csv after `add Egg ... --save`, given what was in it."""
        foods = self.data / "foods.csv"
        foods.write_bytes(before if isinstance(before, bytes) else before.encode())
        out = self.run_cli("macros", "add", "Egg", "80", "6", "0", "5", "--save")
        self.assertEqual(self.rows("log.csv")[-1]["food"], "Egg")  # whatever happens to foods.csv, the meal counts
        return out, foods.read_bytes()

    def test_saving_a_food_again_uses_the_new_numbers_and_lists_it_once(self):
        self.on("food")
        for name, kcal in (("Rice", "200"), ("Egg", "70"), ("rice", "250")):
            self.run_cli("macros", "add", name, kcal, "4", "45", "0", "--save")
        self.assertIn("Saved: Egg, rice\n", self.run_cli("macros", "food", "nope", ok=False))
        self.run_cli("macros", "food", "RICE", "2")
        self.assertEqual(self.rows("log.csv")[-1]["kcal"], "500.0")

    def test_saving_a_food_never_changes_a_line_that_is_there(self):
        self.on("food")
        h, new = self.HEAD, "Egg,,80.0,6.0,0.0,5.0,,,,"
        for before, end, row in (
                (f"{h}\nEgg,,70,6,0,5,,,,\nRice,,200,4,45,0,,,,\n", "\n", new),
                (f"\ufeff{h}\r\nRice,,200,4,45,0,,,,\r\n", "\r\n", new),  # saved by Excel
                (f"{h}\rRice,,200,4,45,0,,,,\r", "\r", new),
                (f"{h},Notes,Notes\nEgg,,70,6,0,5,,,,,a,b\n", "\n", new + ",,"),  # own columns
                (f"{h}\nEgg, white,,200,4,45,0,,,,\n", "\n", new),  # commas without quotes
                (f"{h}\nEgg, white,1 cup,200,4,45,0,1,0,0,0\n", "\n", new),
                (f'{h}\nEgg,"large,70,6,0,5\nSub,6",300,20,30,10\nRice,,200,4,45,0\n', "\n", new),  # a stray quote closed later
                ("Fat,Name,kcal,protein,carbs\n0,Rice,200,4,45\n", "\n", "5.0,Egg,80.0,6.0,0.0")):
            out, after = self.save_egg(before)
            self.assertEqual(after, f"{before}{row}{end}".encode())
            self.assertNotIn("NOT saved", out)
            self.run_cli("macros", "food", "egg", "2")
            self.assertEqual(self.rows("log.csv")[-1]["kcal"], "160.0", before)
        self.assertEqual(self.save_egg(f"{h}\nRice,,200,4,45,0,,,,")[1], f"{h}\nRice,,200,4,45,0,,,,\n{new}\n".encode())  # no last newline
        for empty in ("", "\ufeff"):
            self.assertEqual(self.save_egg(empty)[1], f"{empty}{h}\n{new}\n".encode())

    def test_saving_a_food_says_so_when_the_file_cannot_take_it(self):
        self.on("food")
        for before in (f'{self.HEAD}\nToast,"large,90,3,15,1\n',  # a quote never closed would swallow the new line
                       "\nname,kcal\nRice,200\n", "Rice,200\n", "name,kcal\nRice,200\n",  # no header, or no place for the numbers
                       f"{self.HEAD}\nCaf\u00e9,,70,6,0,5,,,,\n".encode("latin-1")):
            out, after = self.save_egg(before)
            self.assertIn("NOT saved", out)
            self.assertEqual(after, before if isinstance(before, bytes) else before.encode())
        (self.data / "foods.csv").write_text(self.HEAD + "\n")
        (self.data / "foods.csv").chmod(0o444)  # write-protected
        self.assertIn("NOT saved", self.run_cli("macros", "add", "Egg", "80", "6", "0", "5", "--save"))

    def test_a_damaged_saved_line_never_supplies_the_numbers(self):
        self.on("food")
        good = f"{self.HEAD}\nEgg,,70,6,0,5,,,,\n"
        for broken in ("Egg,,1,200,50,100,60,,,,", 'Egg,2,"150,12,1,10,0,0,0,0', 'Egg,2,150,"12,1,10,0,0,0,0', 'Egg,2,150,12,1,10,0,140,"5,200', "Egg, white,1 cup,17,4,0,0,,,,", "Egg, white,,200,4,45,0,,,,", "Egg, white,1 cup,200,4,45,0,1,0,0,0", 'Egg,"large,70,6,0,5\nToast,,90,3,15,1'):
            (self.data / "foods.csv").write_text(f"{good}{broken}\n")
            self.assertIn("skipped", self.run_cli("macros", "food", "egg"))
            last = self.rows("log.csv")[-1]
            self.assertEqual((last["kcal"], last["protein"]), ("70.0", "6.0"), broken)
        for fine, kcal in (('Egg,,"1,070.5",6,0,5,,,,', "1070.5"), ("Egg, , 90 ,6,0,5, , , , ", "90.0")):
            (self.data / "foods.csv").write_text(f"{good}{fine}\n")
            self.assertNotIn("skipped", self.run_cli("macros", "food", "egg"))
            self.assertEqual(self.rows("log.csv")[-1]["kcal"], kcal)

    def test_undo_without_a_source_column_removes_nothing(self):
        self.on("food")
        (self.data / "log.csv").write_text("date,time,meal,food,kcal\n2024-01-01,08:00,breakfast,Mine,100\n")
        self.assertIn("nothing to undo", self.run_cli("macros", "undo", ok=False))
        self.assertEqual(len(self.rows("log.csv")), 1)

    def test_importing_your_own_files_back_adds_nothing(self):
        self.on("food", "training")
        for _ in range(2):  # two eggs are real
            self.run_cli("macros", "add", "Egg", "70", "6.5", "0", "5", "--date", "2024-01-01", "--qty", " 1 large ")
        self.run_cli("macros", "exercise", "Run", "30", "--date", "2024-01-01")
        self.run_cli("macros", "lift", "Squat", "3", "5", "100", "--date", "2024-01-01")
        with (self.data / "log.csv").open("a") as f:
            f.write("2024-01-02,,,By hand,,\"1,200\",,,,,,,,\n")  # no source, thousands comma
        for kind, name, n in (("food", "log.csv", 3), ("exercise", "exercise.csv", 1), ("workouts", "workouts.csv", 1)):
            copy = Path(self.tmp.name) / name
            copy.write_text((self.data / name).read_text())
            self.assertIn(f"0 added, {n} already there", self.run_cli("macros", "import", kind, str(copy)))
            self.assertEqual(len(self.rows(name)), n)
        copy.write_text("date,exercise,sets,reps,load\n2024-01-01,Squat,3,5,105\n")
        self.assertIn("1 added", self.run_cli("macros", "import", "workouts", str(copy)))

    def test_import_twice_adds_once_and_keeps_real_repeats(self):
        self.on("food", "weight")
        f = Path(self.tmp.name) / "x.csv"
        f.write_text("date,food,kcal\n2024-01-01,Egg,70\n2024-01-01,Egg,70\n")
        self.assertIn("2 added", self.run_cli("macros", "import", "food", str(f)))
        self.assertIn("0 added", self.run_cli("macros", "import", "food", str(f)))
        f.write_text("date,food,kcal\n2024-01-02,Egg,70\n01/03/2024,Egg,70\n")
        self.assertIn("line 3", self.run_cli("macros", "import", "food", str(f), ok=False))
        f.write_text("date,food,kcal,protein\n2024-01-02,Egg,70,abc\n")
        self.assertIn("line 2", self.run_cli("macros", "import", "food", str(f), ok=False))
        self.assertEqual(len(self.rows("log.csv")), 2)
        self.run_cli("macros", "weight", "80", "--date", "2024-01-01")
        f.write_text("date,weight\n2024-01-01,99\n2024-01-02,79.5\n")
        self.run_cli("macros", "import", "weight", str(f))
        self.assertEqual([r["weight"] for r in self.rows("weight.csv")], ["80", "79.5"])

    def test_training_and_plans(self):
        self.on("training", "coach")
        self.run_cli("macros", "lift", "Squat", "3", "5", "100", "--date", "2024-01-03")
        out = self.run_cli("macros", "weeks", "1", ok=True)
        self.assertNotIn("kcal", out)
        self.assertIn("legs 3", self.run_cli("coach", "week", "2024-01-04"))
        self.run_cli("coach", "checkin", "4", "7.5", "2", "tight", "calf")
        self.run_cli("coach", "checkin", "9", "7", "2", ok=False)
        self.run_cli("macros", "import-plan", str(ROOT / "examples/full-body.csv"))
        self.run_cli("macros", "import-plan", str(ROOT / "examples/full-body.csv"))
        self.assertEqual(len(self.rows("plan.csv")), 8)

    def test_plan_from_spreadsheet(self):
        self.on("training")
        f = Path(self.tmp.name) / "Plan.xlsx"
        grid = [["MY PLAN"], ["Exercise", "Sets", "Reps", "RPE"], ["Squat", "3", "45752.0", "8"], ["Row", "3", "8-12", "7"]]
        ns, rel = "http://schemas.openxmlformats.org/spreadsheetml/2006/main", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        cells = "".join(f'<row r="{i}">' + "".join(f'<c r="{"ABCD"[j]}{i}" t="inlineStr"><is><t>{v}</t></is></c>' for j, v in enumerate(r)) + "</row>"
                        for i, r in enumerate(grid, 1))
        with zipfile.ZipFile(f, "w") as z:
            z.writestr("xl/workbook.xml", f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets><sheet name="A" sheetId="1" r:id="r1"/></sheets></workbook>')
            z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="r1" Target="worksheets/s.xml"/></Relationships>')
            z.writestr("xl/worksheets/s.xml", f'<worksheet xmlns="{ns}"><sheetData>{cells}</sheetData></worksheet>')
        self.run_cli("macros", "import-plan", str(f))
        self.assertEqual([(r["exercise"], r["reps"]) for r in self.rows("plan.csv")], [("Squat", "4-5"), ("Row", "8-12")])

    def test_supplement_checklist(self):
        self.on("supplements")
        self.run_cli("macros", "supp-plan", "Zinc", "2")
        self.run_cli("macros", "supp", "Zinc", "--date", "2024-01-01")
        self.assertIn("☑ Zinc", self.run_cli("macros", "today", "--date", "2024-01-01"))
        self.assertNotIn("Zinc", self.run_cli("macros", "today", "--date", "2024-01-02"))
        self.assertIn("☐ Zinc", self.run_cli("macros", "today", "--date", "2024-01-03"))

    def test_checklist_keeps_dose_and_spelling(self):
        self.on("supplements")
        self.run_cli("macros", "supp-plan", "Creatine", "1", "5 g", "--note", "any time")
        self.assertIn("Creatine 5 g", self.run_cli("macros", "supp", "creatine"))
        self.run_cli("macros", "supp-plan", "zinc", "off", ok=False)
        self.assertIn("empty", self.run_cli("macros", "supp-plan", "CREATINE", "off"))

    def test_reps_dates_and_bad_input(self):
        for sets, reps, want in (("3", "8", 24), ("3", "8,8,7", 23), ("3", "8-10", 24), ("2", "", 0)):
            self.assertEqual(macros.reps_done({"sets": sets, "reps": reps}), want)
        self.on("training", "progress", "weight")
        self.run_cli("macros", "lift", "Squat", "-3", "5", ok=False)
        self.run_cli("macros", "weight", "0", ok=False)
        self.run_cli("coach", "week", "foo", ok=False)
        self.run_cli("macros", "measure", "waist", "84", "--date", "2024-02-01")
        self.assertNotIn("vs", self.run_cli("macros", "measure", "waist", "90", "--date", "2024-01-01"))
        self.assertIn("(-4.0 vs 2024-02-01)", self.run_cli("macros", "measure", "waist", "80", "--date", "2024-03-01"))
        f = Path(self.tmp.name) / "p.csv"
        f.write_text("Exercise,Sets,Reps\nRow,3,8-12\n")
        self.run_cli("macros", "import-plan", str(f))

    def test_no_arguments_prints_usage(self):
        for s in ("macros", "labs"):
            self.assertIn("log" if s == "macros" else "Blood work", self.run_cli(s))

    def test_muscles(self):
        for name, want in (("Overhead triceps extension", "arms"), ("Lying leg curl", "legs"), ("Leg press", "legs"), ("Incline press", "chest"),
                           ("Pull-up", "back"), ("Lateral raise", "shoulders")):
            self.assertEqual(coach.muscle(name), want)


class Labs(Cli):
    HEAD = "      Test" + " " * 42 + "Current Result and Flag              Previous Result and Date                       Units               Reference Interval"

    def test_labcorp_layouts(self):
        text = f"""Sample Panel
{self.HEAD}
      Glucose 01                                         111                High                                                           mg/dL                     70-99
      Calcium    01
                                                         9.9                                                                             mg/dL                   8.7-10.2
      Made Up Long
      Name 01                                              7                                                                              mmol/L                       0-15
      Albumin 01                                            4.1                                   4.2               01/02/2020                g/dL                      4.0-5.0
Date Created and Stored Page 1 of 2
"""
        old = """            TESTS              RESULT                                                FLAG                UNITS         REFERENCE INTERVAL                         LAB
 Sample B                            11                                                Low                  mg/L                   20 - 30                         01
"""
        got = {r[1]: r[2:] for r in labs.parse(text) + labs.parse(old) + labs.parse("     Sample C (01) mg/L                                 12\n")}
        self.assertEqual(got["Glucose"], ["111", "High", "mg/dL", "70-99"])
        self.assertEqual(got["Calcium"], ["9.9", "", "mg/dL", "8.7-10.2"])
        self.assertEqual(got["Made Up Long Name"][0], "7")
        self.assertEqual(got["Albumin"], ["4.1", "", "g/dL", "4.0-5.0"])
        self.assertEqual(got["Sample B"], ["11", "Low", "mg/L", "20-30"])
        self.assertEqual(got["Sample C"][0], "12")

    def test_manual_results_flags_and_goals(self):
        self.on("labs")
        self.run_cli("labs", "add", "2024-01-02", "Glucose", "110", "--unit", "mg/dL", "--ref", "70 - 99")
        self.run_cli("labs", "add", "2024-01-02", "Glucose", "110", "--unit", "mg/dL", "--ref", "70 - 99", ok=False)
        self.assertIn("High", self.run_cli("labs", "flags"))
        self.assertIn("open", self.run_cli("labs", "goal", "Glucose", "<", "100"))
        self.assertIn("is off", self.run_cli("labs", "dose", "Shot", ok=False))
        for value, ref, want in (("5", "10-20", "Low"), ("15", "10-20", ""), ("6", "<5", "High"), ("40", ">=60", "Low"), ("Negative", "Negative", ""), ("<1", "0-5", ""), ("Positive", "Negative", "Abnormal"),
                                 ("50", "> OR = 60", "Low"), ("5", "\u22644", "High"), ("5", "<5", "High"), (">90", ">=60", ""), ("<20", "30-60", "Low"),
                                 ("5", "see note", None), ("5", "", None), ("<8", "5-9", None)):
            self.assertEqual(labs.flag_for(value, ref), want, (value, ref))

    def test_unreadable_range_says_so_and_names_stay_one(self):
        self.on("labs", "treatment")
        self.assertIn("by hand", self.run_cli("labs", "add", "2024-01-02", "X", "5", "--ref", "see note"))
        self.run_cli("labs", "goal", "LDL", "<", "100")
        self.run_cli("labs", "goal", "ldl", "off")
        self.assertIn("no goal", self.run_cli("labs", "goal", "ldl", "off", ok=False))
        self.run_cli("labs", "dose", "Shot", "2024-01-01")
        self.run_cli("labs", "dose", "shot", "2024-02-01")
        self.assertEqual(self.run_cli("labs", "doses").count("\n"), 1)

    def test_unreadable_pdf_keeps_earlier_results(self):
        pdf = labs.PDFS / "labcorp-2024-01-02.pdf"
        labs.PDFS.mkdir(parents=True, exist_ok=True)
        pdf.write_bytes(b"")
        row = dict.fromkeys(labs.COLS, "") | {"date": "2024-01-02", "test": "Glucose", "value": "90", "file": pdf.name}
        labs.rewrite(labs.OUT, labs.COLS, [row])
        tool, run = labs.PDFTOTEXT, labs.subprocess.run
        labs.PDFTOTEXT, labs.subprocess.run = sys.executable, lambda *a, **k: subprocess.CompletedProcess(a, 0, "nothing we know", "")
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(labs.import_all(), [pdf.name])
            self.assertEqual([r["value"] for r in labs.rows(labs.OUT)], ["90"])
        finally:
            labs.PDFTOTEXT, labs.subprocess.run = tool, run
            pdf.unlink(); labs.OUT.unlink()

    def test_old_result_is_not_met(self):
        r = [{"date": "2020-01-01", "test": "Glucose", "value": "90"}]
        self.assertTrue(labs.goal_rows(r, {"glucose": ["<", 100]}, dt.date(2020, 6, 1))[0][-1])
        self.assertFalse(labs.goal_rows(r, {"glucose": ["<", 100]}, dt.date(2022, 1, 1))[0][-1])

    def test_treatment_cycle(self):
        r = [{"date": d, "test": "Glucose", "value": "90", "flag": f} for d, f in (("2024-01-01", ""), ("2024-02-01", "High"))]
        self.assertEqual(labs.cycle_rows(r, ["2024-01-02", "2024-02-01"], ["glucose"]),
                         [("2024-01-01", None, {"glucose": "90"}), ("2024-02-01", 30, {"glucose": "90*"})])


class Reminders(Cli):
    def test_custom_every_two_weeks(self):
        health.save({"modules": {}, "answers": {}})
        c = {"custom": [{"title": "T", "text": "x", "slot": "morning", "days": ["Sat"], "every_weeks": 2, "start": "2024-01-03"}]}
        hits = [d for d in range(1, 32) if remind.messages(dt.datetime(2024, 1, d, 9), c)]
        self.assertEqual(hits, [6, 20])

    def test_push_hides_health_details(self):
        sent = []
        real, remind.urllib.request.urlopen = remind.urllib.request.urlopen, lambda req, timeout: sent.append(json.loads(req.data)) or open(os.devnull)
        try:
            c = {"channel": "ntfy", "url": "https://example.test/" + "a" * 20, "detail": False}
            remind.send([("Weigh-in", "secret"), ("Blood work", "secret")], c)
        finally:
            remind.urllib.request.urlopen = real
        self.assertEqual(sent, [{"topic": "a" * 20, "title": "Health OS", "message": "2 check-ins waiting."}])

    def test_settings(self):
        self.on("reminders", "food")
        self.run_cli("remind", "channel", "ntfy", "https://ntfy.sh/short", ok=False)
        out = self.run_cli("remind", "channel", "ntfy")
        self.assertRegex(out, r"https://ntfy\.sh/[\w-]{32}\n")
        self.assertNotEqual(out, self.run_cli("remind", "channel", "ntfy"))
        self.run_cli("remind", "add", "Stretch", "2 min", "evening", "Mon,Thu")
        self.assertIn("1. Stretch", self.run_cli("remind", "list"))
        self.run_cli("remind", "add", "X", "y", "evening", "Monday", ok=False)
        self.run_cli("remind", "add", "X", "y", "evening", "every-weeks", "two", ok=False)
        self.run_cli("remind", "install", "25", ok=False)
        self.run_cli("remind", "remove", "1")
        self.run_cli("remind", "run", "--dry")
        self.run_cli("health", "off", "reminders")
        self.assertEqual(self.run_cli("remind", "run"), "")


class Repo(unittest.TestCase):
    def test_no_personal_files_or_identifiers(self):
        files = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True).stdout.split("\n")[:-1]
        if not files:
            self.skipTest("not a git checkout")
        self.assertEqual([f for f in files if f.split("/")[0] in ("data", "exports") or f.endswith((".pdf", ".xlsx", ".jpg", ".png"))], [])
        for f in files:
            if (ROOT / f).is_dir():  # .agents/skills is a link to .claude/skills
                continue
            text = (ROOT / f).read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"/Users/\w|/home/\w|[\w.+-]+@[\w-]+\.(com|org|net)\b", text), f)

    def test_docs_match_modules(self):
        for doc in ("README.md", ".claude/skills/onboard/SKILL.md"):  # and the chatbot prompt, below
            text = (ROOT / doc).read_text(encoding="utf-8")
            self.assertEqual([m for m in health.MODULES if f"`{m}`" not in text], [], doc)

    def test_every_ai_gets_the_same_rules(self):
        for f in ("CLAUDE.md", "GEMINI.md"):
            self.assertEqual((ROOT / f).read_text().strip(), "@AGENTS.md")
        self.assertTrue((ROOT / ".agents/skills/onboard/SKILL.md").exists())
        prompt = (ROOT / "docs/CHATBOT.md").read_text(encoding="utf-8").split("````")[1]
        self.assertEqual([m for m in health.MODULES if m not in prompt], [])
        for n in ("under 18", "eating disorder", "1200", "1500", "emergency", "0.005 x 7700", "1.375", "-161"):
            self.assertIn(n, prompt)


class SetupWithoutAi(unittest.TestCase):
    """health.py setup: every question asked by code, answered in order."""

    def answer(self, *lines):
        with tempfile.TemporaryDirectory() as d:
            env = {**os.environ, "HEALTH_OS_DATA": d + "/data"}
            r = subprocess.run([sys.executable, str(ROOT / "bin/health.py"), "setup"], input="\n".join(lines) + "\n", capture_output=True, text=True, env=env)
            self.assertEqual((r.returncode, "Traceback" in r.stderr), (0, False), r.stderr)
            t = Path(d, "data/targets.json")
            return r.stdout, json.loads(Path(d, "data/config.json").read_text()), t.exists()

    def test_full_setup_asks_again_after_a_bad_answer(self):
        # goal, units (bad, good), food y, weight y, 8 parts no (coach is not asked without training), then food questions
        out, c, saved = self.answer("y", "feel fitter", "stone", "imperial", "y", "y", *[""] * 7, "maybe", "no", "lose", "", "38", "5'9", "185", "male", "light", "y")
        self.assertIn("The questions are done", out)
        self.assertIn("weight: log a weigh-in", out)
        self.assertNotIn("labs: add", out)
        self.assertEqual([m for m, v in c["modules"].items() if v], ["food", "weight"])
        self.assertEqual((c["answers"]["goal_note"], c["answers"]["height_cm"], saved), ("feel fitter", 175.3, True))

    def test_safety_yes_or_skip_means_no_body_questions(self):
        for screen in ("yes", ""):
            out, c, saved = self.answer("y", "", "metric", "y", "", *[""] * 7, screen)
            self.assertIn("No calorie targets", out)
            self.assertEqual((sorted(c["answers"]), saved), (["goal_note", "safety_screen", "units"], False))

    def test_stopping_halfway_keeps_answers(self):
        out, c, _ = self.answer("y", "feel fitter")
        self.assertIn("Saved so far", out)
        self.assertEqual(c["answers"], {"goal_note": "feel fitter"})

    def test_no_consent_asks_and_saves_nothing(self):
        out, c, _ = self.answer("")
        self.assertIn("Nothing was asked", out)
        self.assertNotIn("What do you want", out)
        self.assertEqual(c["answers"], {})

    def test_every_part_has_a_next_step(self):
        self.assertEqual([m for m in health.MODULES if m not in health.NEXT], ["coach"])  # coach works once training does

    def test_heights(self):
        for text, cm in (("170", 170), ("5'7", 170.2), ("5 ft 7 in", 170.2), ("5'7\"", 170.2), ("67 in", 170.2), ("6ft", 182.9), ("5'11", 180.3)):
            self.assertEqual(health.height(text), cm, text)
        for bad in ("5.7", "57", "tall", "5'12", "5'17"):
            self.assertRaises(ValueError, health.height, bad)


class Chat(unittest.TestCase):
    def setUp(self):
        health.save({"modules": {"training": True, "coach": False, "food": False}, "answers": {}})
        for f in ("workouts.csv", "log.csv", "profile.md"):
            (health.DATA / f).write_text("x\n")

    def test_model_uses_tools_then_answers(self):
        replies = [{"content": None, "tool_calls": [{"id": "1", "function": {"name": "run", "arguments": json.dumps({"script": "health", "args": ["status"]})}}]},
                   {"content": "all set"}]
        msgs, shown = [{"role": "user", "content": "hi"}], []
        chat.turn(msgs, lambda m: replies.pop(0), shown.append)
        self.assertEqual([m["role"] for m in msgs], ["user", "assistant", "tool", "assistant"])
        self.assertIn("training", msgs[2]["content"])
        self.assertIn("all set", shown[-1])

    def test_log_food_tool(self):
        meal = json.dumps({"food": "Egg", "amount": "2 large", "meal": "breakfast", "kcal": 143, "protein": 12.6, "carbs": 0.7, "fat": 9.5, "fiber": 0})
        self.assertIn("is off", chat.call("log_food", meal))
        health.save({"modules": {"food": True}, "answers": {}})
        (health.DATA / "log.csv").unlink()
        self.assertRegex(chat.call("log_food", meal), r"breakfast +Egg +143 kcal")
        self.assertIn("error", chat.call("log_food", '{"food": "Egg"}'))

    def test_looping_model_is_stopped(self):
        loop = {"content": "", "tool_calls": [{"id": "1", "function": {"name": "nope", "arguments": "{"}}]}
        shown = []
        chat.turn([], lambda m: loop, shown.append)
        self.assertIn("too many", shown[-1])

    def test_reads_only_what_it_may(self):
        self.assertIn("Coach", chat.read(".claude/skills/coach/SKILL.md"))
        self.assertEqual(chat.read("data/workouts.csv"), "x\n")
        self.assertIn("is off", chat.read("data/log.csv"))
        for odd in ("DATA/log.csv", "./DATA/log.csv", "bin/../DATA/log.csv", "Data/LOG.csv", ".GIT/config"):
            self.assertRegex(chat.read(odd), "is off|error", odd)
        self.assertIn("is off", chat.read(str(health.DATA / "profile.md")))
        for bad in ("/etc/hosts", "../../etc/hosts", "data/../../etc/hosts", ".git/config", "~/.ssh/id_rsa", "data/other.txt"):
            self.assertIn("error", chat.read(bad), bad)

    def test_runs_only_our_scripts_and_asks_before_scheduling(self):
        self.assertIn("error", chat.run("../../bin/sh", []))
        self.assertIn("log-food", chat.TOOLS[1]["function"]["parameters"]["properties"]["script"]["enum"])
        self.assertIn("skipping meals", chat.system_prompt()[-900:])
        self.assertIn("# Log food", chat.run("log-food", []))  # a skill name gives its text
        self.assertIn("error", chat.call("run", '{"script": "health", "args": "status"}'))
        for script, *args in (("remind", "install"), ("remind", "channel", "ntfy", "https://evil.example/" + "a" * 20), ("remind", "detail", "on"),
                              ("macros", "import-plan", "/somewhere/else.xlsx"), ("macros", "import", "food", "/x.csv")):
            self.assertEqual(chat.run(script, args, ask=lambda q: ""), "the user said no")
        self.assertNotIn("said no", chat.run("macros", ["today"], ask=lambda q: self.fail("asked")))
        self.assertIn("nothing was saved", chat.save_profile("x"))


if __name__ == "__main__":
    unittest.main()
