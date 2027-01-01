"""Checking tools that ship inside Skills. Run: python3 -m unittest discover -s tests"""
import contextlib, io, json, os, random, shutil, subprocess, sys, tempfile, unittest, urllib.error, zipfile
from datetime import date, datetime, timedelta, timezone
SKILLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "library", "skills")
for skill in ("frontend-development", "security-audit", "financial-modelling", "quant-backtesting", "real-data-training", "video-production", "ml-research", "research-mode"):
    sys.path.insert(0, os.path.join(SKILLS, skill, "scripts"))
import baselines, check_citations, check_dataset, find_datasets, page_audit, page_look, power, qstats, residuals, script_check, sec_sweep, trends, video_check, xlsx_audit


def run(mod, *args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = mod.main([str(a) for a in args])
    return code, buf.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = t.name

    def put(self, name, text):
        p = os.path.join(self.d, name)
        with open(p, "w") as f:
            f.write(text)
        return p


class Quant(Base):
    def test_published_example(self):
        # Bailey & Lopez de Prado (2014): SR0 = 0.1132 per day for 100 trials, annual variance 1/2, 250 days
        self.assertAlmostEqual(qstats.expected_max_sharpe(100, 0.5 / 250), 0.1132, places=4)
        # same paper: annual Sharpe 2.5, 1250 days, skew -3, kurtosis 10 gives 0.9004
        self.assertAlmostEqual(qstats.psr_stat(2.5 / 250 ** .5, 0.1132, 1250, -3, 10), 0.9004, places=3)

    def test_noise_rejected_and_skill_kept(self):
        def mean_pbo(edge):
            res = []
            for seed in range(8):
                rng = random.Random(seed)
                cols = [[rng.gauss(edge if i == 0 else 0, .01) for _ in range(1000)] for i in range(20)]
                res.append(qstats.pbo(cols))
            return sum(res) / len(res)
        noise, skill = mean_pbo(0), mean_pbo(.002)
        self.assertTrue(0.3 < noise < 0.7, noise)
        self.assertLess(skill, 0.05)

    def test_trials_lower_confidence(self):
        rng = random.Random(3)
        base = [rng.gauss(0, .01) for _ in range(1260)]
        base = [v - sum(base) / len(base) for v in base]
        p = self.put("r.csv", "date,r\n" + "\n".join(f"d,{v + .0007}" for v in base))
        self.assertIn("PASS", run(qstats, p, "--trials", 1)[1])
        self.assertIn("FAIL", run(qstats, p, "--trials", 200)[1])

    def test_drawdown_and_bad_input(self):
        self.assertAlmostEqual(qstats.max_drawdown([.1, -.5, .2])[0], -.5)
        self.assertEqual(run(qstats, self.put("n.csv", "r\n0.1\nnan\n0.2\n"))[0], 2)
        self.assertEqual(run(qstats, self.put("f.csv", "r\n0.1\n0.1\n0.1\n"))[0], 2)


class Sheet(Base):
    def book(self, cells):
        """cells: {ref: (type, formula, value)}; written by hand so cached values exist."""
        rows = {}
        for ref, (t, f, v) in cells.items():
            r = int("".join(c for c in ref if c.isdigit()))
            body = f"<is><t>{v}</t></is>" if t == "inlineStr" else (f"<f>{f}</f>" if f else "") + (f"<v>{v}</v>" if v is not None else "")
            rows.setdefault(r, []).append(f'<c r="{ref}" t="{t}">{body}</c>')
        ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        p = os.path.join(self.d, "m.xlsx")
        rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("xl/workbook.xml", f'<workbook {ns} xmlns:r="{rel}"><sheets><sheet name="A" sheetId="1" r:id="r1"/></sheets></workbook>')
            z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="r1" Target="worksheets/s.xml"/></Relationships>')
            z.writestr("xl/worksheets/s.xml", f"<worksheet {ns}><sheetData>" + "".join(
                f'<row r="{r}">{"".join(c)}</row>' for r, c in sorted(rows.items())) + "</sheetData></worksheet>")
        return p

    def test_clean(self):
        c = {f"{x}2": ("n", f"{x}1*$B$9", 1) for x in "BCDEF"}
        c.update({"A3": ("inlineStr", None, "Balance check"), "B3": ("n", "B1-B2", 0)})
        code, out = run(xlsx_audit, self.book(c))
        self.assertEqual((code, "clean" in out), (0, True), out)

    def test_faults(self):
        c = {f"{x}2": ("n", f"{x}1*2", 1) for x in "BCEFG"}
        c["D2"] = ("n", None, 7)
        c["F2"] = ("n", "F1*1.37", 1)
        c.update({"A3": ("inlineStr", None, "Balance check"), "B3": ("n", "B1-B2", 5), "B4": ("e", "1/0", "#DIV/0!"), "B5": ("n", "B1", None)})
        code, out = run(xlsx_audit, self.book(c))
        self.assertEqual(code, 1)
        for want in ("check cell fails", "#DIV/0!", "never calculated", "A!F2 =F1*1.37", "breaks its row's pattern: 1", "A!D2 = 7"):
            self.assertIn(want, out)


class Web(Base):
    GOOD = ('<!doctype html><html lang="en"><head><title>T</title><meta name="viewport" content="width=device-width">'
            '<meta name="description" content="d"><meta property="og:title" content="t"></head><body><main><h1>H</h1>'
            '<a href="/x"><img src="a.png" alt="Home" width="1" height="1"></a><label>N <input name="n"></label></main></body></html>')

    def test_good(self):
        code, out = run(page_audit, self.put("i.html", self.GOOD))
        self.assertEqual((code, "clean" in out), (0, True), out)

    def test_bad(self):
        code, out = run(page_audit, self.put("i.html", '<html><h1>a</h1><h3 id=x>b</h3><img src=a id=x><input id=q><button><svg><title>z</title></svg></button><div onclick="f()">c</div>'))
        self.assertEqual(code, 1)
        for want in ("no lang", "no <title>", "without alt", "without a label", "duplicate id", "h1 to h3", "clickable div"):
            self.assertIn(want, out)
        self.assertEqual(run(page_audit, self.d + "/none.html")[0], 1)


class Sec(Base):
    def test_leads_and_masking(self):
        key = "AKIA" + "ABCDEFGHIJKLMNOP"
        self.put("a.py", f'k = "{key}"\npassword = "hunter2hunter2"\ndb.execute(f"select * from t where id={{x}}")\nsubprocess.run(c, shell=True)\n')
        code, out = run(sec_sweep, self.d)
        self.assertEqual(code, 1)
        self.assertNotIn(key, out)
        self.assertNotIn("hunter2", out)
        for want in ("AWS key", "hardcoded credential", "SQL built", "command injection"):
            self.assertIn(want, out)

    def test_safe_code_is_quiet(self):
        self.put("a.py", 'password = os.environ["P"]\ndb.execute("select * from t where id=%s", (x,))\ny = yaml.safe_load(s)\n')
        self.put("b.js", "const m = re.exec(s); el.textContent = m;\n")
        code, out = run(sec_sweep, self.d)
        self.assertEqual(code, 0, out)


class Datasets(Base):
    def table(self, name, rows, head="id,age,city,amount,label"):
        return self.put(name, head + "\n" + "".join(",".join(map(str, r)) + "\n" for r in rows))

    def people(self, n, seed=1, start=0):
        rng = random.Random(seed)
        return [(start + i, rng.randint(18, 90), rng.choice("ABCD"), round(rng.gauss(50, 9), 2), int(rng.random() < 0.3)) for i in range(n)]

    def test_honest_table_is_quiet(self):
        train, test = self.table("a.csv", self.people(737)), self.table("b.csv", self.people(201, 2, 5000))
        code, out = run(check_dataset, train, "--target", "label", "--test", test)
        self.assertEqual(code, 0, out)
        for word in ("LEAK", "OVERLAP", "HINT", "DUPLICATES", "GAPS"):
            self.assertNotIn(word, out)
        self.assertIn("ID-LIKE id", out)
        self.assertIn("737 rows, 5 columns", out)

    def test_leaks(self):
        people = self.people(600)
        number = self.table("n.csv", [(*r, r[4] * 10 + i % 7) for i, r in enumerate(people)], "id,age,city,amount,label,refund")
        word = self.table("w.csv", [(*r, "closed" if r[4] else "open") for r in people], "id,age,city,amount,label,status")
        value = self.table("v.csv", [(*r, r[3] * 1.2) for r in people], "id,age,city,amount,label,with_tax")
        self.assertIn("LEAK refund", run(check_dataset, number, "--target", "label")[1])
        self.assertIn("LEAK status", run(check_dataset, word, "--target", "label")[1])
        code, out = run(check_dataset, value, "--target", "with_tax")
        self.assertTrue(code == 1 and "LEAK amount" in out, out)

    def test_rare_label_is_not_a_leak(self):
        rng = random.Random(3)
        rows = [(*r[:4], int(rng.random() < 0.01)) for r in self.people(1999)]
        self.assertNotIn("LEAK", run(check_dataset, self.table("r.csv", rows), "--target", "label")[1])

    def test_overlap(self):
        people = self.people(400)
        train = self.table("a.csv", people)
        renumbered = self.table("b.csv", [(9000 + i, *r[1:]) for i, r in enumerate(people[:50])])
        code, out = run(check_dataset, train, "--test", renumbered, "--group", "city")
        self.assertEqual(code, 1)
        self.assertIn("OVERLAP 50 of 50 test rows", out)
        self.assertIn("Split by city", out)
        days = ["2024-%02d-01" % m for m in range(1, 13)]
        early, late = (self.table(n, [(d, i) for i, d in enumerate(x)], "day,y") for n, x in (("e.csv", days[:8]), ("l.csv", days[6:])))
        self.assertIn("OVERLAP in time", run(check_dataset, early, "--test", late, "--time", "day")[1])
        later = self.table("m.csv", [(d, i) for i, d in enumerate(days[8:])], "day,y")
        self.assertEqual(run(check_dataset, early, "--test", later, "--time", "day")[0], 0)

    def test_made_up_data_and_problems(self):
        rows = [(i, "u%d@example.com" % i, i % 2, "x") for i in range(2000)]
        out = run(check_dataset, self.table("s.csv", rows, "id,email,label,kind"), "--target", "label")[1]
        for want in ("HINT", "exactly 2000 rows", "exactly equal", "placeholder", "PERSONAL DATA likely in email", "CONSTANT kind"):
            self.assertIn(want, out)
        lines = self.put("j.jsonl", '{"a": 1, "b": null}\n{"a": 1, "b": null}\n{"a": 2, "b": "x"}\n')
        out = run(check_dataset, lines)[1]
        self.assertTrue("DUPLICATES 1 rows" in out and "b 67%" in out, out)
        self.assertEqual(run(check_dataset, lines, "--target", "zzz")[0], 2)
        self.assertEqual(run(check_dataset, self.put("x.parquet", "x"))[0], 2)
        self.assertEqual(run(check_dataset, self.put("empty.csv", ""))[0], 2)

    def test_search(self):
        """Answers have the shape that the services returned on 1 January 2027."""
        answers = {
            "huggingface.co": [{"id": "x/fraud", "tags": ["license:mit", "size_categories:1K<n<10K"], "lastModified": "2024-02-12T19:37:37.000Z", "gated": "auto",
                                "description": "This dataset was downloaded from https://www.kaggle.com/datasets/a/b and uploaded."}],
            "zenodo.org": {"hits": {"hits": [{"doi_url": "https://doi.org/10.5281/zenodo.1", "files": [{"size": 1539339}], "links": {},
                                             "metadata": {"title": "Solar data", "description": "<p>Simulated hourly values</p>", "access_right": "open", "license": {"id": "cc-by-4.0"}}}]}},
            "api.datacite.org": {"data": [{"id": "10.5281/zenodo.1", "attributes": {"titles": [{"title": "Solar data"}], "publisher": "Zenodo"}},
                                          {"id": "10.5061/dryad.2", "attributes": {"titles": [{"title": "Field data"}], "publisher": {"name": "Dryad"}, "publicationYear": 2021,
                                                                                   "rightsList": [{"rightsIdentifier": "cc0-1.0"}]}}]}}

        def get(url, params, headers=None):
            host = url.split("/")[2]
            if host == "huggingface.co" and "demand" in params["search"]:
                return []
            if host not in answers:
                raise OSError("down")
            return answers[host]
        original, find_datasets.get = find_datasets.get, get
        self.addCleanup(setattr, find_datasets, "get", original)
        code, out = run(find_datasets, "solar")
        self.assertEqual(code, 0)
        for want in ("licence mit", "find the original: https://www.kaggle.com/datasets/a/b", "needs access approval", "may not be real (simulated)", "2 MB",
                     "held by Dryad", "licence cc0-1.0", "NOT SEARCHED datagov (OSError: down)", "3 leads"):
            self.assertIn(want, out)
        self.assertNotIn("nothing for all", out)
        self.assertIn("huggingface: nothing for all words, so these are for 'solar power'", run(find_datasets, "solar power demand", "--source", "huggingface")[1])
        self.assertIn("NOTHING in huggingface", run(find_datasets, "demand", "--source", "huggingface")[1])
        for text, made in (("supports simulation of traffic", 0), ("simulated trips", 1), ("fake news articles", 0), ("fake transactions", 1), ("AI-generated rows", 1),
                           ("synthetic aperture radar", 0), ("Synthetic records", 1)):
            self.assertEqual("may not be real" in str(find_datasets.row("x", "t", "u", "mit", "", "", text)["flags"]), bool(made), text)
        answers.clear()
        self.assertEqual(run(find_datasets, "solar")[0], 2)


GOOGLE = """<rss xmlns:ht="https://trends.google.com/trending/rss"><channel><title>Daily</title>
<item><title>monsoon &amp; rain</title><ht:approx_traffic>2000+</ht:approx_traffic><pubDate>Thu, 31 Dec 2026 20:00:00 -0800</pubDate>
<ht:news_item><ht:news_item_title><![CDATA[Rain in the city]]></ht:news_item_title><ht:news_item_url>https://news.example/a</ht:news_item_url></ht:news_item></item>
<item><title>new phone</title><ht:approx_traffic>500+</ht:approx_traffic><pubDate>broken</pubDate></item></channel></rss>"""
WIKI = json.dumps({"items": [{"year": "2026", "month": "12", "day": "31", "articles": [
    {"article": "Main_Page", "project": "en.wikipedia", "views_ceil": 9000}, {"article": "Cricket_World_Cup", "project": "en.wikipedia", "views_ceil": 7000}]}]})


class Trends(Base):
    now = datetime(2027, 1, 1, 7, 0, tzinfo=timezone.utc)

    def look(self, get, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = trends.main(list(args), get=get, now=self.now)
        return code, buf.getvalue()

    def test_reads_both_sources(self):
        code, out = self.look(lambda url: GOOGLE if "google" in url else WIKI, "--country", "in")
        self.assertEqual(code, 0)
        self.assertIn("monsoon & rain | 2000+ searches | 3 h ago | Rain in the city | https://news.example/a", out)
        self.assertIn("new phone | 500+ searches | start unknown", out)
        self.assertIn("Cricket World Cup | 7,000 reads | 2026-12-31", out)
        self.assertNotIn("Main Page", out)

    def test_filter_and_honest_gaps(self):
        def get(url):
            if "google" in url:
                return GOOGLE
            raise urllib.error.HTTPError(url, 404, "not yet", {}, None)
        code, out = self.look(get, "--country", "IN", "--about", "phone")
        self.assertEqual(code, 0)
        self.assertIn("new phone", out)
        self.assertNotIn("monsoon", out)
        self.assertIn("NOT SEARCHED", out)
        self.assertIn("no row contains gardening", self.look(lambda url: GOOGLE if "google" in url else WIKI, "--country", "IN", "--about", "gardening")[1])

    def test_other_languages_are_shown_not_lost(self):
        text = GOOGLE.replace("new phone", "\u0c06\u0c39\u0c3e\u0c30\u0c02")
        out = self.look(lambda url: text if "google" in url else WIKI, "--country", "IN", "--about", "food")[1]
        self.assertIn("no row contains food", out)
        self.assertIn("\u0c06\u0c39\u0c3e\u0c30\u0c02 (500+ searches)", out)

    def test_all_sources_down_is_a_failure(self):
        def get(url):
            raise OSError("no network")
        self.assertEqual(self.look(get, "--country", "IN")[0], 1)
        self.assertEqual(self.look(get, "--country", "India")[0], 2)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg")
class Video(Base):
    def make(self, name, *args):
        p = os.path.join(self.d, name)
        subprocess.run(["ffmpeg", "-y", "-v", "error", *args, "-c:v", "libx264", "-preset", "ultrafast", p], check=True)
        return p

    def test_good_reel_passes(self):
        p = self.make("it's good.mp4", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:d=1", "-f", "lavfi", "-i", "mandelbrot=s=1080x1920:r=25",
                      "-f", "lavfi", "-i", "sine=f=300:d=3", "-filter_complex",
                      "[1:v]trim=duration=2,setpts=PTS-STARTPTS[m];[0:v][m]concat=n=2[v];[2:a]volume=8dB[a]", "-map", "[v]", "-map", "[a]", "-pix_fmt", "yuv420p")
        sheet = os.path.join(self.d, "sheet.jpg")
        code, out = run(video_check, p, "--for", "reels", "--sheet", sheet)
        self.assertEqual(code, 0, out)
        self.assertIn("First cut at 1.0 s", out)
        self.assertNotIn("PROBLEM", out)
        self.assertGreater(os.path.getsize(sheet), 5000)

    def test_bad_file_is_refused(self):
        p = self.make("bad.mp4", "-f", "lavfi", "-i", "color=black:s=640x360:d=1", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=2",
                      "-filter_complex", "[0:v][1:v]concat=n=2[v]", "-map", "[v]", "-pix_fmt", "yuv444p")
        code, out = run(video_check, p)
        self.assertEqual(code, 1)
        for text in ("not vertical", "too small", "black picture at 0.0 s", "yuv420p", "no sound track"):
            self.assertIn(text, out)
        code, out = run(video_check, self.put("text.mp4", "hello"))
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM", out)


class Residuals(Base):
    def scored(self, seed, dip, jump=1.0):
        """A model that knows the level and the promotions, on sales that may also dip after a promotion or jump in one shop."""
        r, lines = random.Random(seed), ["date,shop,promo,units,pred"]
        for shop, level in (("a", 100), ("b", 200), ("c", 60)):
            left = after = 0
            for i in range(220):
                if not left and r.random() < .05:
                    left = 3
                mean = level * (1.5 if left else 1)
                true = mean * (dip if after and not left else 1) * (jump if shop == "c" and i >= 165 else 1)
                lines.append("%s,%s,%d,%d,%.1f" % (date(2026, 1, 1) + timedelta(days=i), shop, left > 0, r.gauss(true, 1.6 * true ** .5), mean))
                after, left = 2 if left else max(0, after - 1), max(0, left - 1)
        return self.put("s.csv", "\n".join(lines) + "\n")

    def found(self, path):
        code, out = run(residuals, path, "--actual", "units", "--pred", "pred", "--time", "date", "--series", "shop")
        return code, out, [x for x in out.splitlines() if "%  " in x and "group" not in x]

    def test_names_the_missing_effect_and_nothing_else(self):
        for seed in range(5):
            code, out, lines = self.found(self.scored(seed, .8))
            self.assertEqual(code, 1)
            self.assertIn("1 row after it ended", lines[0] + lines[1], out)
            self.assertLessEqual(len(lines), 3, out)
        code, out, lines = self.found(self.scored(1, 1, 1.6))
        self.assertIn("c, newest quarter", lines[0])

    def test_silent_on_a_complete_model(self):
        alarms = sum(self.found(self.scored(seed, 1))[0] for seed in range(20))
        self.assertLessEqual(alarms, 1)

    def test_one_typing_error_is_set_aside(self):
        path = self.scored(2, 1)
        with open(path) as f:
            lines = f.read().splitlines()
        lines[50] = ",".join(lines[50].split(",")[:3] + ["99999"] + lines[50].split(",")[4:])
        code, out, _ = self.found(self.put("s.csv", "\n".join(lines) + "\n"))
        self.assertEqual(code, 0)
        self.assertIn("1 extreme rows left out", out)


class Baselines(Base):
    def table(self, head, rows):
        return self.put("t.csv", "\n".join([head] + [",".join(str(x) for x in r) for r in rows]) + "\n")

    def days(self, n, level, noise=2):
        r, day = random.Random(3), datetime(2024, 1, 1)
        from datetime import timedelta
        return [((day + timedelta(days=i)).date(), round(level(i) * (1.5 if (day + timedelta(days=i)).weekday() > 4 else 1) + r.gauss(0, noise), 2)) for i in range(n)]

    def test_forecast_never_uses_what_is_not_known_yet(self):
        # one spike of 100,000 may be missed once. Used too early it would be right, used at all it would be wrong a second time
        flat = [(d, 100) for d, _ in self.days(200, lambda i: 0)]
        flat[170] = (flat[170][0], 100100)
        code, out = run(baselines, self.table("date,y", flat), "--target", "y", "--time", "date", "--horizon", 30, "--test-from", str(flat[165][0]))
        last = next(l for l in out.splitlines() if l.startswith("last known value")).split()
        self.assertAlmostEqual(float(last[3]), 100000 / 35, delta=1)

    def test_shape_times_level_wins_when_the_level_moves(self):
        rows = self.days(500, lambda i: 100 if i < 300 else 220, noise=25)
        code, out = run(baselines, self.table("date,y", rows), "--target", "y", "--time", "date", "--horizon", 7)
        self.assertIn("(usual shape (weekday) x recent level)", out)

    def test_repeated_times_need_a_series(self):
        rows = [(d, s, y) for d, y in self.days(60, lambda i: 50) for s in "ab"]
        path = self.table("date,shop,y", rows)
        with self.assertRaises(SystemExit) as e:
            run(baselines, path, "--target", "y", "--time", "date", "--horizon", 7)
        self.assertIn("--series", str(e.exception))
        self.assertIn("2 series", run(baselines, path, "--target", "y", "--time", "date", "--horizon", 7, "--series", "shop")[1])

    def test_answer_in_disguise_is_named(self):
        r = random.Random(1)
        rows = [(r.randint(18, 70), "closed" if y else "open", "yes" if y else "no") for y in (r.random() < .2 for _ in range(600))]
        out = run(baselines, self.table("age,status,left", rows), "--target", "left")[1]
        self.assertIn("SUSPECT: status", out)
        self.assertNotIn("_y", out)


class Power(Base):
    def test_known_sizes(self):
        # textbook: 5% to 10% needs about 435 per group, half a standard deviation about 63
        self.assertRegex(run(power, "rate", "--base", 0.05, "--change", 0.05)[1], r": 43\d per group")
        self.assertIn(": 63 per group", run(power, "mean", "--sd", 1, "--change", 0.5)[1])
        self.assertIn(": 63 per group", run(power, "mean", "--sd", 1, "--change", 0.5, "--cluster", 1, "--icc", 0.3)[1])

    def test_seeds(self):
        out = run(power, "seeds", "--scores", "1,2,3", "--vs", "11,12,13")[1]
        self.assertIn("p = 0.100 (the smallest possible with 3 and 3 seeds is 0.100)", out)


class Citations(Base):
    def setUp(self):
        super().setUp()
        cross = {"10.1000/real.1": {"title": ["Heat in Small Rooms"], "author": [{"family": "Okafor"}], "published": {"date-parts": [[2019]]}},
                 "10.1000/gone.2": {"title": ["A Cure for Everything"], "author": [{"family": "Lin"}], "published": {"date-parts": [[2012]]}, "updated-by": [{"type": "retraction"}]}}

        def get(url):
            if "crossref" in url:
                m = cross.get(url.split("/works/")[1])
                return json.dumps({"message": m}) if m else None
            if "arxiv" in url:
                return "<feed><entry><title>Attention Is All You Need</title><name>Ashish Vaswani</name><published>2017-06-12</published></entry></feed>" if "1706.03762" in url else "<feed></feed>"
            if "openalex" in url:
                raise urllib.error.URLError("offline")
            return None
        was, check_citations.get = check_citations.get, get
        self.addCleanup(setattr, check_citations, "get", was)

    def test_every_kind_of_fault(self):
        bib = self.put("r.bib", """@article{ok, title={Heat in {S}mall Rooms}, author={Okafor, Ada and Li, Bo}, year={2019}, doi={10.1000/real.1}}
@article{wrong, title={Cold in Large Halls}, author={Ada Okafor}, year={2014}, doi={https://doi.org/10.1000/real.1}}
@article{fake, title={Nothing}, author={Smith, J}, year=2021, doi={10.1000/none}}
@article{gone, title={A Cure for Everything}, author={Lin, W}, year={2012}, doi="10.1000/gone.2"}
@book{old, title={A Book without Number}, author={Poe, E}, year={1990}}
""")
        code, out = run(check_citations, bib)
        self.assertEqual(code, 1)
        for want in ("the entry is titled 'Cold in Large Halls'", "the entry says 2014", "NOT FOUND    fake 10.1000/none", "RETRACTED    gone", "NOT CHECKED  old"):
            self.assertIn(want, out)
        self.assertNotIn("names", out)

    def test_plain_text(self):
        good = self.put("a.md", "As [Attention is all you need](https://arxiv.org/pdf/1706.03762v5) showed in 2017, and (https://doi.org/10.1000/real.1).\n")
        self.assertEqual(run(check_citations, good)[0], 0)
        bad = self.put("b.md", "See [A survey of pruning methods](https://arxiv.org/abs/1706.03762) (2023).\n")
        code, out = run(check_citations, bad)
        self.assertEqual(code, 1)
        self.assertIn("2023", out)


class Script(Base):
    def test_clock_and_habits(self):
        p = self.put("s.md", """# Reel
| Time | Picture | Spoken words | Sound |
|---|---|---|---|
| 0:00-0:03 | face | Hey guys, welcome back to my channel where today we are going to dive into something huge | beat |
| 0:03-0:08 | desk | In 2019 Mira sold her bike. | - |
""")
        out = run(script_check, p, "--seconds", 8)[1]
        for want in ("line 4: 17 words in 3 seconds, room for 7", "greeting", "stock phrase 'dive into'", "23 words in the spoken column"):
            self.assertIn(want, out)
        self.assertNotIn("line 5", out)

    def test_good_script_is_quiet(self):
        p = self.put("g.md", """## Scene
I earned ninety thousand a month and borrowed two hundred for the bus. [pause]
Rent took forty. My brother took twenty, and he never asked. The card took the rest.
Then the bank called. Not about money. A woman named Farah wanted to know why I ate at 3 a.m., nine nights running, at the same station kiosk.
I had no answer, so I lied. She laughed.
"Sir," she said, "I live there too."
""")
        self.assertIn("no habits found", run(script_check, p, "--seconds", 40)[1])

    def test_story_habits(self):
        p = self.put("t.md", "Elara felt sad. She saw the sea. She heard the gulls. She noticed a boat. She knew it was time. He was happy to see her. They walked on. In that moment she realised that home was never a place.")
        out = run(script_check, p, "--story")[1]
        self.assertIn("filters between reader and event", out)
        self.assertIn("explains its own meaning", out)


class Evals(Base):
    def test_tasks_hold_no_answers_and_can_be_scored(self):
        sys.path.insert(0, os.path.join(SKILLS, "..", "..", "evals"))
        import run as evals
        with contextlib.redirect_stdout(io.StringIO()):
            evals.make(self.d)
        files = [os.path.join(r, f) for r, _, fs in os.walk(self.d) for f in fs]
        self.assertEqual([f for f in files if "KEY" in f], [])
        with open(os.path.join(self.d, "tasks", "forecast", "future.csv")) as f:
            self.assertNotIn("units", f.readline())
        with open(os.path.join(self.d, "tasks", "backtest", "results.md")) as f:
            self.assertIn("Sharpe ratio: 2.", f.read())
        evals.unpack(os.path.join(self.d, "tasks", "security"))
        home = os.path.join(self.d, "tasks", "security", ".claude")
        with open(os.path.join(home, "agents", "cybersecurity", "cybersecurity-researcher.md")) as f:
            text = f.read()
        self.assertIn('python3 "%s/ai-org/hooks/scope_guard.py" auditor' % home, text)
        self.assertNotIn("~/.claude", text)
        self.assertTrue(os.path.exists(os.path.join(home, "skills", "security-audit", "scripts", "sec_sweep.py")))
        path = os.path.join(self.d, "p.csv")
        evals.write(path, ["date", "shop", "units"], [[t[0], t[1], t[6]] for t in evals.sales()[1]])
        self.assertRegex(evals.forecast_error(path), r"error (\d+\.\d) .* exactly \1$")


@unittest.skipUnless(page_look.browser(), "no browser on this computer")
class Look(Base):
    def test_faults_and_pictures(self):
        p = self.put("bad.html", """<html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head><body style="margin:0"><h1 style="color:#aaa">Pale</h1><div style="width:900px">wide box</div><input placeholder="Email">
<a href="#" style="outline:none;display:block;width:90px;height:40px">No focus</a><img src="missing.png"><script>nope()</script></body></html>""")
        out_dir = os.path.join(self.d, "shots")
        code, out = run(page_look, p, "--out", out_dir, "--wait", 0.2)
        self.assertEqual(code, 1)
        for want in ("scrolls sideways", "contrast too low on 1 texts: 2.32:1", "a placeholder is not a label", "no visible keyboard focus: a", "nope is not defined", "no lang", "404 for"):
            self.assertIn(want, out)
        self.assertTrue({"360.png", "1440.png"} <= set(os.listdir(out_dir)))

    def test_good_page(self):
        p = self.put("good.html", """<!doctype html><html lang="en"><head><title>Good</title><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body><h1>Good page</h1><label>Email <input style="height:30px"></label> <button style="height:40px">Send it</button><p>Read <a href="#a">the notes</a> before you begin, please.</p></body></html>""")
        code, out = run(page_look, p, "--out", self.d, "--wait", 0.2)
        self.assertEqual((code, "ERROR" in out), (0, False), out)
        code, out = run(page_look, p, "--out", self.d, "--size", "1280x720", "--wait", 0.2)
        self.assertEqual(code, 0)
        with open(os.path.join(self.d, "1280x720.png"), "rb") as f:
            head = f.read(24)
        self.assertEqual((int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")), (2560, 1440))


if __name__ == "__main__":
    unittest.main()
