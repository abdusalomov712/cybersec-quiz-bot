import asyncio
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock
from aiogram import Bot
from aiogram.types import Message, Update
from aiogram.client.session.base import BaseSession
from tests.test_quiz import Fixture
from handlers import user, admin, editor
from services import quiz, admin_data, reports
from keyboards import go
from main import dispatcher, notices


class RecordingSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls = []

    async def close(self):
        pass

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if method.__api_method__ in ("sendMessage", "editMessageText"):
            return Message(
                message_id=len(self.calls),
                date=1,
                chat={"id": method.chat_id, "type": "private"},
                text=method.text,
            )
        return True

    async def stream_content(self, *args, **kwargs):
        if False:
            yield b""


class Telegram(Fixture, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.session = RecordingSession()
        self.bot = Bot("123456:offline", session=self.session)
        self.dp = dispatcher(self.db)
        self.i = 0

    async def feed(
        self, uid, text="", key=None, username="test", first="Ali", chat="private"
    ):
        self.i += 1
        who = dict(id=uid, is_bot=False, first_name=first, username=username)
        msg = dict(
            message_id=self.i, date=1, chat=dict(id=uid, type=chat), text=text or "x"
        )
        msg["from"] = who
        if key:
            update = dict(
                callback_query=dict(
                    id=str(self.i), chat_instance="0", message=msg, data=key
                )
            )
            update["callback_query"]["from"] = who
        else:
            update = dict(message=msg)
        await self.dp.feed_update(
            self.bot, Update.model_validate(dict(update_id=self.i, **update))
        )
        return self.session.calls[-1] if self.session.calls else None

    async def test_greeting_start_plain_and_fallback(self):
        for uid, txt, username, name, expected in [
            (11, "salom", "ali_dev", "Ali", "Salom, @ali_dev!"),
            (12, "/start", "bob", "Bob", "Salom, @bob!"),
            (13, "hey", None, "Ali", "Salom, Ali!"),
            (14, "hey", None, "", "Salom!"),
        ]:
            res = await self.feed(uid, txt, username=username, first=name)
            self.assertIn(expected, res.text)
            self.assertIn("adminlari", res.text)
            self.assertEqual(
                [len(row) for row in res.reply_markup.inline_keyboard], [2, 2, 2]
            )
        res = await self.feed(11, "/start", username=None, first="<Ali>")
        self.assertIn("<Ali>", res.text)
        self.assertNotIn("adminlari", res.text)
        self.assertEqual(admin_data.user(self.db, 11)["name"], "<Ali>")

    async def test_real_dispatch_restart_deeplink_and_callback(self):
        r = self.begin()
        res = await self.feed(1, "/start")
        btn = res.reply_markup.inline_keyboard[0][0]
        self.assertIn("Davom", btn.text)
        res = await self.feed(1, key=btn.callback_data)
        self.assertIn("Savol 1/10", res.text)
        res = await self.feed(
            1, key=res.reply_markup.inline_keyboard[0][0].callback_data
        )
        self.assertIn("Sizning javobingiz", res.text)
        self.assertEqual(quiz.screen(self.db, 1, r)[0]["state"], "feedback")
        res = await self.feed(7, "/start frontend")
        self.assertIn("Frontend", res.text)
        self.assertTrue(
            any("Junior" in row[0].text for row in res.reply_markup.inline_keyboard)
        )

    async def test_admin_auth_callback_fsm_private(self):
        with patch.object(admin, "ADMINS", {10}):
            await self.feed(3, "/admin")
            self.assertIn("yopiq", self.session.calls[-1].text)
            # Even a server-issued admin-shaped action for this non-admin is rejected.
            k = self.db.token(3, go("ad_student", uid=1))
            res = await self.feed(3, key=k)
            self.assertNotIn("ali_dev", res.text)
            res = await self.feed(3, key=self.db.token(10, go("ad_student", uid=1)))
            self.assertIn("tegishli emas", res.text)
            self.db.form(3, dict(kind="search", back=go("ad_students")))
            res = await self.feed(3, "@ali_dev")
            self.assertNotIn("ID: 1", res.text)
            with self.assertRaises(ValueError):
                await admin.message(self.db, 3, "x", None)
            with self.assertRaises(ValueError):
                await admin.route(self.db, 10, go("admin"), None, private=False)

    async def test_step_quick_fix_save_cancel(self):
        with patch.object(admin, "ADMINS", {1}):

            async def route(a):
                return await admin.route(self.db, 1, a, None)

            async def msg(txt):
                return await admin.message(self.db, 1, txt, None)

            await route(go("ad_begin", cat=self.cat, lvl=self.lvl, method="quick"))
            v = await msg(
                editor.TEMPLATE.replace(
                    "Joriy papka manzilini qaysi buyruq chiqaradi?",
                    "Qaysi namuna sinov uchun?",
                ).replace("C) cd", "C) ls")
            )
            self.assertIn("C varianti A bilan bir xil", v.blocks[0])
            action = next(x[1] for row in v.rows for x in row if x[0] == "Variantlar")
            await route(action)
            v = await msg("ls\npwd\ncd")
            v = await route(v.rows[1][0][1])
            self.assertIn("B — pwd", v.blocks[0])
            v = await route(v.rows[0][0][1])
            self.assertIn("Saqlandi", v.blocks[0])
            again = v.rows[0][0][1]
            await route(again)
            self.assertEqual(self.db.form(1)["q"]["level"], self.lvl)
            for text in ["Jarayon", "Yangi sinov savoli?", "A\nB\nC"]:
                v = await msg(text)
            await route(v.rows[2][0][1])
            v = await msg("Izoh matni.")
            self.assertIn("C — C", v.blocks[0])
            await route(go("ad_cancel"))
            self.assertFalse(self.db.form(1))
            self.assertEqual(len(self.db.rows("SELECT id FROM bank")), 121)

    async def test_notify_delivery_error(self):
        r = self.begin()
        admin_data.notification(self.db, 9, "all")
        quiz.answer(self.db, *self.args(r), admins={9})
        bot = AsyncMock()
        bot.send_message.side_effect = OSError("offline")
        with patch("main.ADMINS", {9}):
            t = asyncio.create_task(notices(self.db, bot))
            await asyncio.sleep(0.05)
            t.cancel()
            await asyncio.gather(t, return_exceptions=True)
        bot.send_message.assert_awaited_once()
        self.assertEqual(quiz.screen(self.db, 1, r)[2]["points"], 10)

    async def test_channel_preview_deeplink_duplicate_failure(self):
        q = self.db.question("KA-001")[0]
        a = go("ad_publish", id=q["id"], v=1, key="post", back=go("admin"))
        bot = AsyncMock()
        bot.get_me.return_value = SimpleNamespace(username="example_bot")
        with patch.object(admin, "ADMINS", {1}), patch.object(admin, "CHANNEL", ""):
            v = await admin.route(self.db, 1, go("ad_channel"), bot)
            self.assertIn("CHANNEL_ID", v.blocks[0])
        with patch.object(admin, "CHANNEL", "@test"):
            await admin.publish(self.db, a, bot)
            with self.assertRaises(ValueError):
                await admin.publish(self.db, a, bot)
            bot.send_message.assert_awaited_once()
            kw = bot.send_message.call_args.kwargs
            self.assertTrue(
                kw["reply_markup"]
                .inline_keyboard[0][0]
                .url.endswith("?start=kali_linux")
            )
            self.assertNotIn("Izoh:", bot.send_message.call_args.args[1])
            bot.send_message.side_effect = OSError()
            v = await admin.publish(self.db, dict(a, key="another"), bot)
            self.assertIn("tasdiqlanmadi", v.blocks[0])

    async def test_subscription_preserves_choice(self):
        bot = AsyncMock()
        a = go("start", cat="frontend", lvl="senior")
        with patch.object(user, "REQUIRE", True), patch.object(
            user, "CHANNEL", "@test"
        ), patch.object(user, "JOIN", "https://t.me/test"):
            bot.get_chat_member.return_value = SimpleNamespace(status="left")
            v = await user.route(self.db, 2, a, bot)
            self.assertEqual(v.rows[1][0][1], a)
            bot.get_chat_member.return_value = SimpleNamespace(status="member")
            v = await user.route(self.db, 2, a, bot)
            self.assertIn("Senior", v.blocks[0])
            self.assertIn("Frontend", v.blocks[0])

    async def test_result_buttons_history_and_ownership(self):
        for uid, score in [(1, 10), (2, 0)]:
            r = self.complete(score, uid=uid)
            v = await user.route(self.db, uid, go("result", r=r), None)
            buttons = [t for row in v.rows for t, _ in row]
            self.assertEqual("🔁 Xatolarimni qayta ishlash" in buttons, score == 0)
            before = self.db.rows("SELECT a FROM answers")
            nxt = await user.route(self.db, uid, v.rows[0][0][1], None)
            self.assertTrue(nxt.blocks[1].startswith("6."))
            self.assertEqual(before, self.db.rows("SELECT a FROM answers"))
            with self.assertRaises(ValueError):
                await user.route(self.db, 3, go("result", r=r), None)

    async def test_broadcast_continues_after_block(self):
        from unittest.mock import call

        bot = AsyncMock()
        bot.send_message.side_effect = [OSError(), None, None]
        await admin.send_batch(
            self.db, 3, bot, dict(key="batch", text="Salom", recipients=[1, 2])
        )
        self.assertEqual(
            bot.send_message.await_args_list[-1],
            call(3, "Yetkazildi: 1 · Yetkazilmadi: 1"),
        )
