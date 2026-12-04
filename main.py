import argparse
import asyncio
import json
import os
import threading
import logging
from logging.handlers import RotatingFileHandler
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, HTTPServer
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    FSInputFile,
)
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.exceptions import TelegramBadRequest
from config import ADMINS, CATS, TOKEN, AI, SCHEDULE, now
from database import Store
from handlers import user, admin
from services import admin_data, generator, features, duel as duel_svc
from services.bank import seed_bank
from keyboards import go, chunks, view, button as b


class _KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running!")

    def log_message(self, format, *args):
        pass


def start_keep_alive():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), _KeepAliveHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()


def keyboard(db, uid, rows):
    return (
        InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=label,
                        **(
                            {"url": action["url"]}
                            if "url" in action
                            else {"callback_data": db.token(uid, action)}
                        ),
                    )
                    for label, action in row
                ]
                for row in rows
            ]
        )
        if rows
        else None
    )


async def render(bot, db, uid, v, old=None):
    if v.file:
        await bot.send_document(uid, FSInputFile(v.file))
    texts = chunks(v.blocks)
    kb = keyboard(db, uid, v.rows)
    # Telegram permits 4096 UTF-16 units. Only the last chunk carries navigation.
    if old:
        for mid in db.panel(uid, old)[:-1]:
            with suppress(TelegramBadRequest):
                await bot.delete_message(uid, mid)
    if old and len(texts) == 1:
        try:
            await bot.edit_message_text(
                texts[0], chat_id=uid, message_id=old, reply_markup=kb
            )
            return
        except TelegramBadRequest as e:
            if "not modified" in str(e):
                return
    if old:
        with suppress(TelegramBadRequest):
            await bot.delete_message(uid, old)
    ids = []
    for i, t in enumerate(texts):
        sent = await bot.send_message(
            uid, t, reply_markup=kb if i == len(texts) - 1 else None
        )
        ids.append(sent.message_id)
    db.save_panel(uid, ids)


async def notify_new_user(bot, uid, name, username):
    display = name or "Nomsiz foydalanuvchi"
    nick = f"@{username}" if username else "yo‘q"
    text = (
        f"🆕 Yangi foydalanuvchi!\n"
        f"👤 Ism/Nick: {display}\n"
        f"🔗 Username: {nick}\n"
        f"🆔 ID: <code>{uid}</code>"
    )
    for admin_id in ADMINS:
        if admin_id == uid:
            continue
        with suppress(Exception):
            await bot.send_message(admin_id, text, parse_mode="HTML")


def setup_logging():
    logdir = os.path.join(os.path.dirname(__file__), "logs")
    os.makedirs(logdir, exist_ok=True)
    handler = RotatingFileHandler(
        os.path.join(logdir, "bot.log"),
        maxBytes=2_000_000,
        backupCount=4,
        encoding="utf-8",
    )
    logging.basicConfig(
        level=logging.INFO,
        handlers=[handler],
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def dispatcher(db):
    dp = Dispatcher(events_isolation=SimpleEventIsolation())

    @dp.errors()
    async def global_error(event, exception):
        logging.exception("Unhandled Telegram update error", exc_info=exception)
        upd = event.update
        msg = getattr(upd, "message", None)
        if msg and msg.chat.type == "private":
            with suppress(Exception):
                await msg.answer(
                    "Kutilmagan texnik xatolik yuz berdi. Xatolik qayd etildi, birozdan so‘ng qayta urinib ko‘ring."
                )
        cq = getattr(upd, "callback_query", None)
        if cq:
            with suppress(Exception):
                await cq.answer(
                    "Xatolik yuz berdi. Qayta urinib ko‘ring.", show_alert=True
                )
        return True

    @dp.message(F.chat.type == "private")
    async def on_message(m: Message, bot: Bot):
        who = m.from_user
        uid = who.id
        name = " ".join(s for s in (who.first_name, who.last_name) if s).strip()
        first = db.identify(uid, name, who.username or "")
        txt = m.text or ""
        parts = txt.split(maxsplit=1)
        cmd = (parts or [""])[0].split("@")[0]
        try:
            if cmd == "/admin":
                v = await admin.route(db, uid, go("admin"), bot)
            elif cmd == "/start" and len(parts) > 1 and parts[1].startswith("ref_"):
                if first:
                    with suppress(ValueError):
                        features.record_referral(db, int(parts[1][4:]), uid)
                v = user.home(db, uid, user.greeting(name, who.username))
            elif cmd == "/start" and len(parts) > 1 and parts[1].startswith("duel_"):
                duel_id = parts[1][5:].strip()
                ok, info_msg, d_info = duel_svc.join_duel(db, duel_id, uid)
                if not ok or not d_info:
                    v = view(info_msg, [[b("⚔️ 1v1 Duel", "duel_menu"), b("🏠 Bosh menyu", "home")]])
                else:
                    v = view(
                        "⚔️ 1v1 Duelga kirdingiz! Bir xil savollarni vaqtga qarshi ishlang.",
                        [
                            [b("▶️ Duelni boshlash", "duel_screen", did=d_info["id"])],
                            [b("🏠 Bosh menyu", "home")],
                        ],
                    )
            elif cmd == "/cancel":
                db.write("INSERT OR REPLACE INTO tutor_state VALUES(?,0)", (uid,))
                db.form(uid, {})
                v = admin.menu() if uid in ADMINS else user.home(db, uid)
            elif cmd != "/start" and db.rows(
                "SELECT active FROM tutor_state WHERE uid=? AND active=1", (uid,)
            ):
                db.write("INSERT OR REPLACE INTO tutor_state VALUES(?,0)", (uid,))
                if not features.tutor_allowed(db, uid):
                    v = view(
                        "⏳ AI ustoz so‘rovlari limiti: 60 soniyada 8 ta. Biroz kutib qayta urinib ko‘ring.",
                        [[b("🏠 Bosh menyu", "home")]],
                    )
                else:
                    answer = await asyncio.to_thread(features.tutor_answer, txt)
                    v = view(
                        "🤖 AI ustoz\n\n" + answer,
                        [[b("❓ Yana savol berish", "tutor")], [b("🏠 Bosh menyu", "home")]],
                    )
            elif cmd != "/start" and uid in ADMINS and db.form(uid):
                admin.guard(uid, True)
                records = None
                if m.document and db.form(uid).get("kind") == "import":
                    if (m.document.file_size or 0) > 2_000_000:
                        raise ValueError("JSON fayl 2 MB dan oshmasin.")
                    blob = await bot.download(m.document)
                    records = json.loads(blob.read().decode("utf-8-sig"))
                v = await admin.message(db, uid, txt, bot, records)
            else:
                db.form(uid, {})
                v = user.home(db, uid, user.greeting(name, who.username))
                if cmd == "/start" and len(parts) > 1 and parts[1] in CATS:
                    v = await user.route(db, uid, go("levels", cat=parts[1]), bot)
                    if first:
                        v.blocks.insert(0, user.greeting(name, who.username))
        except (ValueError, UnicodeError) as e:
            v = view(
                str(e),
                [[b("❌ Bekor qilish", "ad_cancel" if uid in ADMINS else "home")]],
            )
        if first:
            v.blocks.append(
                "ℹ️ Quiz javoblaringiz va natijalaringizni bot adminlari ko‘ra oladi."
            )
            await notify_new_user(bot, uid, name, who.username or "")
        await render(bot, db, uid, v)

    @dp.callback_query()
    async def on_click(c: CallbackQuery, bot: Bot):
        uid = c.from_user.id
        if (
            not c.message
            or c.message.chat.type != "private"
            or c.message.chat.id != uid
        ):
            await c.answer("Faqat shaxsiy chatda.")
            return
        try:
            await c.answer()
        except Exception as e:
            logging.info("Callback answer expired/invalid: %s", e)
        db.write("INSERT OR REPLACE INTO tutor_state VALUES(?,0)", (uid,))
        db.identify(uid, c.from_user.full_name, c.from_user.username or "")
        try:
            a = db.resolve(uid, c.data)
            if a["name"] == "tutor":
                db.write("INSERT OR REPLACE INTO tutor_state VALUES(?,1)", (uid,))
            if a["name"].startswith("ad"):
                v = await admin.route(db, uid, a, bot)
            else:
                db.form(uid, {})
                v = await user.route(db, uid, a, bot)
        except ValueError as e:
            v = view(str(e), [[b("⬅️ Orqaga", "admin" if uid in ADMINS else "home")]])
        except Exception:
            logging.exception("Callback route failed uid=%s", uid)
            v = view(
                "Kutilmagan xatolik yuz berdi. Iltimos, qayta urinib ko‘ring.",
                [[b("🏠 Bosh menyu", "home")]],
            )
        await render(bot, db, uid, v, c.message.message_id)

    return dp


async def notices(db, bot):
    while True:
        row = admin_data.claim_notice(db)
        if not row:
            await asyncio.sleep(0.5)
            continue
        answer, uid = row
        if uid not in ADMINS:
            continue
        x, t = admin_data.card(db, answer)
        current = admin_data.notification(db, uid)
        if current not in ("all", "right" if x["ok"] else "wrong"):
            continue
        v = view(
            t,
            [
                [
                    b(
                        "📊 Savol hisoboti",
                        "ad_report",
                        q=x["q"],
                        mode=x["mode"],
                        unique=True,
                    ),
                    b("👤 O‘quvchi", "ad_student", uid=x["uid"]),
                ]
            ],
        )
        try:
            await render(bot, db, uid, v)
        except Exception:
            continue


async def schedule(db):
    while True:
        t = now()
        if t.time() >= SCHEDULE:
            await asyncio.to_thread(generator.batch, db, t.date().isoformat())
        await asyncio.sleep(60)


async def polling(db):
    if not TOKEN:
        raise SystemExit(
            "BOT_TOKEN ni .env fayliga kiriting. Tokensiz tekshiruv: python main.py check"
        )
    bot = Bot(TOKEN)
    tasks = [asyncio.create_task(notices(db, bot))]
    if AI:
        tasks.append(asyncio.create_task(schedule(db)))
    try:
        await dispatcher(db).start_polling(bot, close_bot_session=False)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if admin.TASKS:
            await asyncio.gather(*list(admin.TASKS), return_exceptions=True)
        await bot.session.close()


if __name__ == "__main__":
    setup_logging()
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command", choices=["run", "init", "check"], default="run", nargs="?"
    )
    args = parser.parse_args()
    if args.command == "check":
        print(f"{len(seed_bank())} ta savol tekshirildi · 12 to‘plam.")
    else:
        db = Store()
        if args.command == "init":
            print(
                f"Baza tayyor: {db.path} · {len(db.rows('SELECT id FROM bank'))} ta savol."
            )
        else:
            start_keep_alive()
            asyncio.run(polling(db))


