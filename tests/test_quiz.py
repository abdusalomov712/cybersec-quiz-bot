import json
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from collections import Counter
from config import TZ, periods, CATS, LEVELS
from database import Store
from services import bank, quiz, reports, admin_data
from keyboards import chunks


class Fixture:
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Store(Path(self.tmp.name) / "test.db")
        self.db.identify(1, "Ali Karimov", "ali_dev")
        self.db.identify(2, "Ali Karimov", "")
        self.cat, self.lvl = "kali_linux", "beginner"

    def begin(self, uid=1, **kw):
        return quiz.start(self.db, uid, self.cat, self.lvl, **kw)[1]

    def args(self, r, right=True, uid=1):
        run, q, _ = quiz.screen(self.db, uid, r)
        idx = next(
            i for i, o in enumerate(q["options"]) if (o["id"] == q["correct"]) == right
        )
        return uid, r, run["pos"], q["id"], idx

    def complete(self, count=7, uid=1, moment=None, **kw):
        r = self.begin(uid, **kw)
        n = quiz.screen(self.db, uid, r)[0]["n"]
        for pos in range(1, n + 1):
            quiz.answer(self.db, *self.args(r, pos <= count, uid), moment=moment)
            quiz.advance(self.db, uid, r, pos)
        return r


class Engine(Fixture, unittest.TestCase):
    def test_seed_sets_schema_unique(self):
        qs = bank.seed_bank()
        self.assertEqual(
            set(Counter((q["category"], q["level"]) for q in qs).values()), {10}
        )
        self.assertEqual(len({q["id"] for q in qs}), 120)
        self.assertTrue(all(bank.validate(q) for q in qs))

    def test_idempotent_seed_preserves_revision(self):
        q, v, _ = self.db.question("KA-001")
        q["text"] = "Tahrirlangan savol?"
        with self.db.tx() as c:
            self.db.put(c, q, v)
        other = Store(self.db.path)
        self.assertEqual(other.question(q["id"])[:2], (q, 2))
        self.assertEqual(len(other.rows("SELECT id FROM bank")), 120)

    def test_selection_prefers_unseen(self):
        q = self.db.question("KA-001")[0]
        for i in range(4):
            self.db.importing(
                [dict(q, id=f"new{i}", text=f"Qo‘shimcha sinov {i}?")], True
            )
        r = self.complete()
        s = self.begin()
        ids = lambda run: {
            x["q"] for x in self.db.rows("SELECT q FROM items WHERE r=?", (run,))
        }
        self.assertEqual(len(ids(r)), 10)
        self.assertEqual(len(ids(s) - ids(r)), 4)
        for x in self.db.rows("SELECT body FROM items WHERE r=?", (s,)):
            item = json.loads(x["body"])
            self.assertEqual((item["category"], item["level"]), (self.cat, self.lvl))

    def test_exhausted_short_and_conflict(self):
        r = self.complete()
        self.assertEqual(quiz.start(self.db, 1, self.cat, self.lvl), ("repeat", 0))
        s = self.begin(repeat=True)
        self.assertNotEqual(s, r)
        self.assertEqual(quiz.start(self.db, 1, "frontend", "junior"), ("conflict", s))
        self.assertEqual(
            quiz.start(self.db, 1, "frontend", "junior", replace=s)[0], "ok"
        )
        admin_data.archive(self.db, "KA-001", 1)
        self.assertEqual(quiz.start(self.db, 2, self.cat, self.lvl), ("short", 0))

    def test_parallel_double_stale_foreign(self):
        r = self.begin()
        args = self.args(r)
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(lambda _: quiz.answer(self.db, *args), range(5)))
        self.assertEqual(sum(results), 1)
        with self.assertRaises(ValueError):
            quiz.answer(self.db, 2, *args[1:])
        quiz.advance(self.db, 1, r, 1)
        self.assertFalse(quiz.answer(self.db, *args))
        with self.assertRaises(ValueError):
            quiz.answer(self.db, 1, r, 2, "invalid", 0)
        self.assertEqual(self.db.rows("SELECT points FROM answers"), [{"points": 10}])

    def test_restart_both_phases_and_archived_snapshot(self):
        r = self.begin()
        run, q, _ = quiz.screen(self.db, 1, r)
        fresh = Store(self.db.path)
        self.assertEqual(quiz.screen(fresh, 1, r), (run, q, None))
        changed = dict(q, text="Yangi matn?")
        with fresh.tx() as c:
            fresh.put(c, changed, 1)
        admin_data.archive(fresh, q["id"], 2)
        quiz.answer(self.db, *self.args(r))
        restored = quiz.screen(Store(fresh.path), 1, r)
        self.assertEqual(restored[0]["state"], "feedback")
        self.assertEqual(restored[1], q)
        x, t = admin_data.card(fresh, restored[2]["a"])
        self.assertEqual(x["v"], 1)
        self.assertIn(q["text"], t)
        self.assertIn(quiz.label(q, x["choice"]), t)

    def test_week_boundary_first_wrong_and_practice(self):
        sun = datetime(2026, 11, 29, 23, 59, tzinfo=TZ)
        mon = sun + timedelta(minutes=1)
        self.assertNotEqual(periods(sun)[1], periods(mon)[1])
        r = self.complete(0, moment=sun)
        s = self.complete(10, moment=mon, source=r)
        self.assertIn("+0 ball", quiz.result(self.db, 1, s, 0)[2][0])
        t = self.complete(10, moment=sun, repeat=True)
        self.assertIn("+0 ball", quiz.result(self.db, 1, t, 0)[2][0])
        u = self.complete(10, moment=mon, repeat=True)
        self.assertIn("+100 ball", quiz.result(self.db, 1, u, 0)[2][0])

    def check_result(self, good):
        r = self.complete(good)
        row, wrong, p1 = quiz.result(self.db, 1, r, 0)
        self.assertIn(f"{good}/10 · {good*10}%", p1[0])
        self.assertEqual(wrong, 10 - good)
        p2 = quiz.result(self.db, 1, r, 1)[2]
        self.assertEqual(
            [int(x.split(".")[0]) for x in p1[1:] + p2[1:]], list(range(1, 11))
        )
        for block in p1[1:] + p2[1:]:
            self.assertIn("Sizning javobingiz:", block)
            self.assertIn("To‘g‘ri javob:", block)
        with self.assertRaises(ValueError):
            quiz.result(self.db, 2, r, 0)
        self.assertEqual(reports.history(self.db, 1)[0][0]["r"], r)
        if wrong:
            practice = self.complete(10, source=r)
            self.assertEqual(quiz.screen(self.db, 1, practice)[0]["n"], wrong)
            expected = {
                x["q"]
                for x in self.db.rows("SELECT q FROM answers WHERE r=? AND ok=0", (r,))
            }
            actual = {
                x["q"]
                for x in self.db.rows("SELECT q FROM items WHERE r=?", (practice,))
            }
            self.assertEqual(expected, actual)
        self.assertEqual(quiz.result(self.db, 1, r, 0)[2], p1)
        return p1

    def test_seven(self):
        self.check_result(7)

    def test_zero(self):
        self.check_result(0)

    def test_perfect(self):
        self.assertIn("🎉", self.check_result(10)[0])

    def test_profile_rank_ties_and_streak(self):
        r = self.complete(7)
        self.complete(3, source=r)
        self.complete(7, uid=2)
        self.assertIn("1 quiz · 7/10 · 70% · 70 ball", reports.profile(self.db, 1))
        self.assertIn("Seriya: 0", reports.profile(self.db, 1))
        self.assertEqual(
            [(x["uid"], x["place"]) for x in reports.board(self.db, self.cat)],
            [(1, 1), (2, 1)],
        )
        self.assertEqual(reports.board(self.db, "frontend"), [])

    def test_report_latest_before_outcome_and_snapshot(self):
        r = self.complete(0)
        self.db.identify(1, "Yangi", "new")
        self.complete(10, repeat=True)
        rows = reports.report(self.db, q="KA-001", unique=False)[0]
        self.assertEqual([x["ok"] for x in rows], [1, 0])
        self.assertEqual(
            len(reports.report(self.db, q="KA-001", unique=True, outcome="wrong")[0]), 0
        )
        self.assertEqual(
            len(reports.report(self.db, q="KA-001", unique=True, outcome="right")[0]), 1
        )
        x, t = admin_data.card(self.db, rows[-1]["a"])
        for s in [
            "Ali Karimov",
            "@ali_dev",
            "ID: 1",
            "Toshkent",
            "To‘g‘ri javob:",
            quiz.label(json.loads(x["body"]), x["choice"]),
        ]:
            self.assertIn(s, t)
        self.assertEqual(len(reports.report(self.db, page=1)[0]), 10)

    def test_import_atomic_search_and_duplicates(self):
        q = bank.seed_bank()[0]
        new = dict(q, id="xx", text="Maxsus namuna?")
        bad = dict(q, id="yy", options=[])
        n, d, errors = self.db.importing([new, bad, q], True)
        self.assertEqual((n, d, len(errors)), (1, 1, 1))
        self.assertIn("2-yozuv", errors[0])
        self.assertFalse(reports.banklist(self.db, search="Maxsus")[0])
        self.assertEqual(self.db.importing([new], True), (1, 0, []))
        self.assertEqual(self.db.importing([new], True), (0, 1, []))
        self.assertEqual(
            reports.banklist(
                self.db, search="Maxsus", cat="cybersecurity", lvl="beginner"
            )[0][0]["id"],
            "xx",
        )
        self.assertEqual(reports.students(self.db, "@ali_dev")[0][0]["uid"], 1)

    def test_notice_filter_commit_and_dedupe(self):
        for uid, mode in [(3, "wrong"), (4, "right"), (5, "all")]:
            admin_data.notification(self.db, uid, mode)
        r = self.begin()
        args = self.args(r, False)
        for _ in range(2):
            quiz.answer(self.db, *args, admins=[3, 4, 5, 6])
        self.assertEqual(
            [admin_data.claim_notice(self.db)[1] for _ in range(2)], [3, 5]
        )
        self.assertIsNone(admin_data.claim_notice(self.db))
        self.assertEqual(len(self.db.rows("SELECT a FROM answers")), 1)

    def test_chunking_at_question_boundaries(self):
        blocks = [str(i) + ("🙂" * 950) for i in range(5)]
        parts = chunks(blocks)
        self.assertTrue(all(len(s.encode("utf-16-le")) // 2 <= 4050 for s in parts))
        self.assertEqual("\n\n".join(parts), "\n\n".join(blocks))
