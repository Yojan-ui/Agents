"""Checking tools that ship inside Skills. Run: python3 -m unittest discover -s tests"""
import contextlib, io, os, random, sys, tempfile, unittest, zipfile
SKILLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "library", "skills")
for skill in ("frontend-development", "security-audit", "financial-modelling", "quant-backtesting"):
    sys.path.insert(0, os.path.join(SKILLS, skill, "scripts"))
import page_audit, qstats, sec_sweep, xlsx_audit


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


if __name__ == "__main__":
    unittest.main()
