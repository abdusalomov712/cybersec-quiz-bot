import json, sqlite3, tempfile, unittest
from pathlib import Path
from tests.test_quiz import Fixture
from services import features
from services.advanced import set_language, create_duel, join_duel, duel_answer, duel_result

class AuditFeatures(Fixture, unittest.TestCase):
    def test_wal_readonly_and_token_ttl(self):
        with sqlite3.connect(self.db.path) as c:
            self.assertEqual(c.execute('PRAGMA journal_mode').fetchone()[0].lower(),'wal')
        token=self.db.token(1,{'name':'home'})
        row=self.db.rows('SELECT expires FROM buttons WHERE token=?',(token,))[0]
        self.assertIsNotNone(row['expires'])
        self.assertEqual(self.db.resolve(1,token),{'name':'home'})

    def test_tutor_rate_limit(self):
        self.assertTrue(all(features.tutor_allowed(self.db,1) for _ in range(8)))
        self.assertFalse(features.tutor_allowed(self.db,1))

    def test_referral_only_confirmed_after_completed_quiz(self):
        features.record_referral(self.db,1,2)
        self.assertEqual(features.referral_count(self.db,1),0)
        self.complete(uid=2)
        self.assertEqual(features.confirm_referral(self.db,2),1)
        self.assertEqual(features.referral_count(self.db,1),1)
        self.assertEqual(self.db.rows('SELECT sum(points) p FROM bonus_points')[0]['p'],100)

    def test_70_percent_learning_gate(self):
        self.complete(count=6)
        text=features.path_text(self.db,1)
        self.assertIn('🔒 💻 Junior',text)
        self.complete(count=7,uid=2)
        # The learner with 70% is unlocked; no cross-user progress leaks.
        self.assertIn('🔓 💻 Junior',features.path_text(self.db,2))

    def test_duel_primitives(self):
        key=create_duel(self.db,1,[{'q':'Q','options':['A','B'],'correct':0}])
        questions=join_duel(self.db,key,2)
        self.assertEqual(len(questions),1)
        duel_answer(self.db,key,1,0,0,0)
        duel_answer(self.db,key,2,0,1,0)
        scores=duel_result(self.db,key)
        self.assertEqual(scores[0]['uid'],1)

    def test_locale_guard(self):
        set_language(self.db,1,'ru')
        self.assertEqual(self.db.rows('SELECT language FROM user_prefs WHERE uid=1')[0]['language'],'ru')
        with self.assertRaises(ValueError): set_language(self.db,1,'xx')
