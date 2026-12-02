import unittest
from concurrent.futures import ThreadPoolExecutor
from tests.test_quiz import Fixture
from services import generator as ai, bank
from config import now, CATS, LEVELS


class Generator(Fixture, unittest.TestCase):
    day = "2026-11-30"

    def model(self, cat, lvl, topics):
        q = next(
            q for q in bank.seed_bank() if q["category"] == cat and q["level"] == lvl
        )
        self.assertTrue(all(isinstance(x, str) for x in topics))
        return dict(q, text=f"{cat} {lvl} uchun qanday vosita kerak?")

    def test_twelve_drafts_concurrent_and_approval(self):
        with ThreadPoolExecutor(max_workers=2) as p:
            list(p.map(lambda _: ai.batch(self.db, self.day, self.model), range(2)))
        rows = ai.jobs(self.db, self.day)
        self.assertEqual(
            {(x["cat"], x["lvl"]) for x in rows}, {(c, l) for c in CATS for l in LEVELS}
        )
        self.assertTrue(all(x["status"] == "draft" and x["tries"] == 1 for x in rows))
        self.assertEqual(len(self.db.rows("SELECT id FROM bank")), 120)
        key = (self.day, "frontend", "junior")
        ai.decision(self.db, key, "approve")
        with self.assertRaises(ValueError):
            ai.decision(self.db, key, "approve")
        self.assertEqual(len(self.db.rows("SELECT id FROM bank")), 121)

    def test_invalid_retry_resume_and_limit(self):
        def fail(*args):
            raise OSError()

        key = (self.day, "backend", "senior")
        ai.generate(self.db, *key, fail)
        ai.generate(self.db, *key, lambda *a: [])
        self.assertEqual(ai.jobs(self.db, self.day)[0]["status"], "error")
        ai.generate(self.db, *key, self.model)
        self.assertEqual(ai.jobs(self.db, self.day)[0]["tries"], 3)
        ai.generate(self.db, *key, fail)
        self.assertEqual(ai.jobs(self.db, self.day)[0]["status"], "draft")
        other = (self.day, "frontend", "beginner")
        for _ in range(5):
            ai.generate(self.db, *other, fail)
        self.assertEqual(
            next(x for x in ai.jobs(self.db, self.day) if x["cat"] == "frontend")[
                "tries"
            ],
            3,
        )

    def test_duplicate_similarity_beginner(self):
        key = (self.day, "cybersecurity", "beginner")
        q = bank.seed_bank()[0]
        ai.generate(self.db, *key, lambda *a: q)
        self.assertIn("takror", ai.jobs(self.db, self.day)[0]["note"])
        ai.generate(
            self.db, *key, lambda *a: dict(q, text="Birinchi gap. Ikkinchi gap?")
        )
        self.assertIn("Beginner", ai.jobs(self.db, self.day)[0]["note"])
        ai.generate(
            self.db,
            *key,
            lambda *a: dict(q, text=q["text"].replace("saytda", "xizmatda")),
        )
        row = ai.jobs(self.db, self.day)[0]
        self.assertIn("O‘xshash", row["note"])
        ai.decision(self.db, key, "reject")
        ai.decision(self.db, key, "redo")
        self.assertEqual(ai.jobs(self.db, self.day)[0]["tries"], 0)
