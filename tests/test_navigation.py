import json
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from tests.test_quiz import Fixture
from services import quiz, reports, admin_data
from handlers import user, admin
from keyboards import go
from config import ROOT, periods, now


class Navigation(Fixture, unittest.IsolatedAsyncioTestCase):
    async def test_leaderboard_privacy_top_ten_and_own_position(self):
        for uid in range(1, 13):
            self.db.identify(uid, f"Ism{uid}", "")
            r = self.begin(uid)
            quiz.answer(self.db, *self.args(r, uid != 12, uid))
        v = await user.route(self.db, 12, go("board"), None)
        text = v.blocks[0]
        self.assertEqual(text.count("1. Ism"), 10)
        self.assertIn("Sizning o‘rningiz: 12", text)
        self.assertNotIn("ID:", text)
        self.assertNotIn("Ism11 ", text)

    async def test_report_filter_retained_on_back_refresh(self):
        self.complete()
        with patch.object(admin, "ADMINS", {1}):
            a = go("ad_report", period="week", outcome="wrong", mode="normal")
            v = await admin.route(self.db, 1, a, None)
            self.assertIn("3 ta", v.blocks[0])
            detail = v.rows[0][0][1]
            card = await admin.route(self.db, 1, detail, None)
            self.assertEqual(card.rows[-1][0][1], a)
            self.assertEqual(v.rows[-2][0][1], a)
            student = await admin.route(self.db, 1, card.rows[0][0][1], None)
            self.assertEqual(student.rows[-1][0][1], detail)

    async def test_import_preview_and_confirm_once(self):
        sample = json.loads((ROOT / "data/questions_sample.json").read_text("utf8"))
        with patch.object(admin, "ADMINS", {1}):
            await admin.route(self.db, 1, go("ad_import"), None)
            v = await admin.message(self.db, 1, "", None, sample)
            self.assertEqual(reports.banklist(self.db, search=sample[0]["id"])[0], [])
            save = v.rows[0][0][1]
            await admin.route(self.db, 1, save, None)
            with self.assertRaises(ValueError):
                await admin.route(self.db, 1, save, None)
            self.assertEqual(
                len(reports.banklist(self.db, search=sample[0]["id"])[0]), 1
            )

    async def test_missing_quick_field_preserves_others(self):
        with patch.object(admin, "ADMINS", {1}):
            await admin.route(
                self.db,
                1,
                go("ad_begin", method="quick", cat=self.cat, lvl=self.lvl),
                None,
            )
            v = await admin.message(
                self.db,
                1,
                "Mavzu: Test\nSavol: Qaysi variant sinovga mos?\nA) a\nB) b\nC) c\nTo‘g‘ri: C",
                None,
            )
            self.assertIn("Izoh yuboring", v.blocks[0])
            v = await admin.message(self.db, 1, "Izoh to‘ldirildi.", None)
            self.assertIn("C — c", v.blocks[0])

    async def test_stats_and_topic_practice(self):
        r = self.complete(0)
        topics = await user.route(self.db, 1, go("topics"), None)
        a = topics.rows[0][0][1]
        v = await user.route(self.db, 1, a, None)
        self.assertIn("1/1", v.blocks[0])
        quiz.answer(self.db, *self.args(quiz.active(self.db, 1)["r"]))
        t, problems = reports.stats(self.db)
        self.assertIn("Bugun faol: 1", t)
        self.assertIn("Jami quiz: 1 boshlangan · 1 tugagan", t)
        self.assertEqual(len(problems), 10)
        self.assertEqual(problems[0]["total"], 1)

    async def test_final_double_press_single_result(self):
        r = self.begin()
        for p in range(1, 10):
            quiz.answer(self.db, *self.args(r))
            quiz.advance(self.db, 1, r, p)
        args = self.args(r)
        with ThreadPoolExecutor(max_workers=3) as pool:
            self.assertEqual(
                sum(pool.map(lambda _: quiz.answer(self.db, *args), range(3))), 1
            )
        self.assertEqual(len(reports.history(self.db, 1)[0]), 1)
        self.assertEqual(len(self.db.rows("SELECT a FROM answers")), 10)
        self.assertIn("+100 ball", quiz.result(self.db, 1, r, 0)[2][0])

    async def test_per_category_level_and_oldest_seen(self):
        self.complete()
        q = self.db.question("KA-001")[0]
        self.db.importing([dict(q, id="extra", text="Yangi test savoli?")], True)
        before = self.db.rows("SELECT q FROM items ORDER BY shown")
        r = self.begin()
        chosen = [
            x["q"]
            for x in self.db.rows("SELECT q FROM items WHERE r=? ORDER BY pos", (r,))
        ]
        self.assertEqual(chosen, ["extra"] + [x["q"] for x in before[:9]])
        quiz.start(self.db, 1, "frontend", "senior", replace=r)
        self.assertEqual(
            {x["cat"]: x["lvl"] for x in admin_data.prefs(self.db, 1)},
            {self.cat: self.lvl, "frontend": "senior"},
        )
