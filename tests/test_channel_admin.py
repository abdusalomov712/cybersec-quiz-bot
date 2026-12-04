import unittest
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock, patch
from tests.test_quiz import Fixture
from handlers import admin, user
from keyboards import go
from database import Store


class ChannelSettings(Fixture, unittest.IsolatedAsyncioTestCase):
    async def test_admin_select_enable_restart_and_gate(self):
        bot = AsyncMock()
        bot.get_chat.return_value = Obj(
            id=-100123, type="channel", username="publicquiz", title="Quiz"
        )
        bot.get_me.return_value = Obj(id=8)
        bot.get_chat_member.return_value = Obj(status="administrator")
        with patch.object(admin, "ADMINS", {1}):
            await admin.route(self.db, 1, go("ad_sub_edit"), bot)
            await admin.message(self.db, 1, "https://t.me/publicquiz", bot)
            await admin.route(self.db, 1, go("ad_sub_toggle", enabled=True), bot)
            fresh = Store(self.db.path)
            self.assertTrue(fresh.subscription("", "", False)["enabled"])
            bot.get_chat_member.return_value = Obj(status="left")
            a = go("start", cat="backend", lvl="beginner")
            v = await user.route(fresh, 2, a, bot)
            self.assertEqual(v.rows[0][0][1]["url"], "https://t.me/publicquiz")
            self.assertEqual(v.rows[1][0][1], a)
            bot.get_chat_member.return_value = Obj(status="member")
            v = await user.route(fresh, 2, a, bot)
            self.assertIn("Beginner", v.blocks[0])
            bot.get_chat_member.return_value = Obj(status="left")
            retry = await user.route(fresh, 2, v.rows[0][0][1], bot)
            self.assertIn("qo‘shiling", retry.blocks[0])
            await admin.route(fresh, 1, go("ad_sub_toggle", enabled=False), bot)
            self.assertFalse(fresh.subscription("", "", True)["enabled"])

    async def test_invalid_channel_preserves_settings(self):
        bot = AsyncMock()
        bot.get_chat.return_value = Obj(type="group")
        with patch.object(admin, "ADMINS", {1}):
            await admin.route(self.db, 1, go("ad_sub_edit"), bot)
            with self.assertRaises(ValueError):
                await admin.message(self.db, 1, "@testchannel", bot)
            with self.assertRaises(ValueError):
                await admin.route(self.db, 2, go("ad_sub_toggle", enabled=True), bot)
            self.assertFalse(self.db.subscription("", "", False)["channel"])

    async def test_private_channel_invite(self):
        bot = AsyncMock()
        bot.get_chat.return_value = Obj(
            type="channel", id=-100987, username=None, title="Yopiq", invite_link=None
        )
        bot.get_me.return_value = Obj(id=1)
        bot.get_chat_member.return_value = Obj(
            status="administrator", can_invite_users=True
        )
        bot.create_chat_invite_link.return_value = Obj(invite_link="https://t.me/+test")
        row = await admin.checked_channel(bot, "-100987")
        self.assertEqual(row["url"], "https://t.me/+test")
