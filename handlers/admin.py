import asyncio
import json
import re
from uuid import uuid4
from config import ADMINS, CATS, LEVELS, CHANNEL, REQUIRE, JOIN, AI, ROOT, now
from keyboards import go, button as b, view, back, page_rows, View
from handlers import editor, user
from services import reports as rep, admin_data as data, generator as ai, features as feat, advanced

MENU = go("admin")
NOTIFY = {
    "off": "🔕 O‘chiq",
    "right": "✅ Faqat to‘g‘ri",
    "wrong": "❌ Faqat xato",
    "all": "🔔 Barcha javoblar",
}
TASKS = set()


def background(coro):
    task = asyncio.create_task(coro)
    TASKS.add(task)
    task.add_done_callback(TASKS.discard)


def guard(uid, private):
    if not private or uid not in ADMINS:
        raise ValueError("Bu bo‘lim yopiq.")


def menu():
    items = [
        ("➕ Savol qo‘shish", "ad_add"),
        ("📚 Savollar banki", "ad_bank"),
        ("📊 Javoblarni ko‘rish", "ad_report"),
        ("👥 O‘quvchilar", "ad_students"),
        ("📥 JSON import", "ad_import"),
        ("📣 Kanalga chiqarish", "ad_channel"),
        ("📈 Statistika", "ad_stats"),
        ("🖥 Admin Dashboard", "ad_dashboard"),
        ("🔔 Bildirishnomalar", "ad_notify"),
        ("✉️ Xabar yuborish", "ad_broadcast"),
        ("🤖 AI savollar", "ad_ai"),
        ("📢 Majburiy obuna", "ad_subscription"),
        ("🏠 Asosiy menyu", "home"),
    ]
    buttons = [b(t, k) for t, k in items]
    return view(
        "⚙️ Admin menyu", [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    )


def choose(label, options, action, field, origin):
    return view(
        label,
        [[(t, dict(action, **{field: k}))] for k, t in options.items()]
        + [back(origin)],
    )


def form(db, uid, kind, msg, origin=MENU, **extra):
    db.form(uid, dict(kind=kind, back=origin, **extra))
    return view(msg, [back(origin), [b("❌ Bekor qilish", "ad_cancel")]])


def filters(a, spec):
    return [[b(title, "ad_filter", origin=a, field=k)] for k, title in spec]


async def route(db, uid, a, bot, private=True):
    guard(uid, private)
    name = a["name"]
    if name == "ad_editor":
        return editor.editor_click(db, uid, a)
    if name in ("ad_confirm_import", "ad_confirm_send"):
        f = db.form(uid)
        required = (
            "import_preview" if name == "ad_confirm_import" else "broadcast_preview"
        )
        if f.get("kind") != required or f.get("key") != a["key"]:
            raise ValueError("Tasdiq eskirgan")
        if name == "ad_confirm_import":
            n, d, errors = db.importing(f["records"], True)
            if errors:
                raise ValueError("\n".join(errors))
            msg = f"Saqlandi: {n} · Takror: {d}"
        else:
            if not data.claim(db, a["key"]):
                raise ValueError("Jo‘natish avval boshlangan")
            db.form(uid, {})
            background(send_batch(db, uid, bot, f))
            msg = "Jo‘natish boshlandi. Natija shu chatga keladi."
        db.form(uid, {})
        return view(msg, [back(MENU)])
    db.form(uid, {})
    origin = a.get("back", MENU)
    if name in ("admin", "ad_cancel"):
        return menu()
    if name == "ad_dashboard":
        return view(feat.admin_dashboard(db), [back(MENU)])
    if name == "ad_sub_edit":
        return form(
            db,
            uid,
            "subscription",
            "Botni kanalga admin qiling. Ommaviy kanal uchun @username yoki https://t.me/kanal, yopiq kanal uchun -100 bilan boshlanuvchi ID yuboring.",
            go("ad_subscription"),
        )
    if name in ("ad_subscription", "ad_sub_toggle"):
        sub = db.subscription(CHANNEL, JOIN, REQUIRE)
        if name == "ad_sub_toggle":
            if a["enabled"]:
                if not sub["channel"]:
                    raise ValueError("Avval kanal qo‘shing.")
                sub = await checked_channel(bot, sub["channel"], sub["url"])
            sub["enabled"] = a["enabled"]
            db.set_subscription(**sub)
        enabled = bool(sub["enabled"])
        buttons = [
            [
                b(
                    (
                        "✏️ Kanalni almashtirish"
                        if sub["channel"]
                        else "➕ Kanal qo‘shish"
                    ),
                    "ad_sub_edit",
                )
            ]
        ]
        if sub["channel"]:
            buttons.append(
                [
                    b(
                        "🔕 O‘chirish" if enabled else "✅ Yoqish",
                        "ad_sub_toggle",
                        enabled=not enabled,
                    )
                ]
            )
        return view(
            "📢 Majburiy obuna · "
            + ("Yoqilgan" if enabled else "O‘chiq")
            + "\nKanal: "
            + (sub["title"] or "Tanlanmagan"),
            buttons + [back(MENU)],
        )
    if name == "ad_add":
        return view(
            "Savol qo‘shish usuli",
            [
                [b("🪜 Bosqichma-bosqich", "ad_begin", method="step")],
                [b("⚡ Tez qo‘shish", "ad_begin", method="quick")],
                back(MENU),
            ],
        )
    if name == "ad_begin":
        if "cat" not in a:
            return choose("Yo‘nalish", CATS, a, "cat", go("ad_add"))
        if "lvl" not in a:
            return choose(
                "Daraja", LEVELS, a, "lvl", go("ad_begin", method=a["method"])
            )
        q = dict(category=a["cat"], level=a["lvl"], id="Q-" + uuid4().hex[:16])
        return editor.new(
            db, uid, q, "quick" if a["method"] == "quick" else "topic", go("ad_add")
        )
    if name == "ad_filter":
        opts = {
            "cat": {"": "Barchasi", **CATS},
            "lvl": {"": "Barchasi", **LEVELS},
            "status": {"all": "Barchasi", "active": "Faol", "archived": "Arxiv"},
            "period": {"all": "Barcha vaqt", "day": "Bugun", "week": "Shu hafta"},
            "mode": {"normal": "Oddiy quiz", "practice": "Xatolar mashqi"},
            "outcome": {"all": "Barchasi", "right": "✅ To‘g‘ri", "wrong": "❌ Xato"},
        }
        return choose(
            "Filtrni tanlang",
            opts[a["field"]],
            dict(a["origin"], page=0),
            a["field"],
            a["origin"],
        )
    if name == "ad_search":
        return form(
            db,
            uid,
            "search",
            "ID yoki "
            + ("savol matnini" if a["origin"]["name"] == "ad_bank" else "@username")
            + " yuboring.",
            a["origin"],
        )
    if name == "ad_bank":
        rows, total, p, n = rep.banklist(
            db,
            **{k: a[k] for k in ("cat", "lvl", "status", "search", "page") if k in a},
        )
        buttons = [
            [b(x["id"] + " · " + x["title"][:46], "ad_question", id=x["id"], back=a)]
            for x in rows
        ]
        return view(
            "📚 Savollar banki · " + total,
            buttons
            + page_rows(a, p, n)
            + [[b("🔎 Qidirish", "ad_search", origin=a)]]
            + filters(a, [("cat", "Yo‘nalish"), ("lvl", "Daraja"), ("status", "Holat")])
            + [back(MENU)],
        )
    if name == "ad_question":
        q, v, active = db.question(a["id"])
        return view(
            f"#{q['id']} v{v} · {'Faol' if active else 'Arxiv'}\n" + editor.template(q),
            [
                [
                    b(
                        "📊 Shu savolga javoblar",
                        "ad_report",
                        q=q["id"],
                        unique=True,
                        back=a,
                    )
                ],
                [
                    b("✏️ Tahrirlash", "ad_edit", id=q["id"], back=a),
                    b("📦 Arxivlash", "ad_archive", id=q["id"], v=v, back=a),
                ],
                back(origin),
            ],
        )
    if name == "ad_edit":
        q, v, _ = db.question(a["id"])
        return editor.new(db, uid, q, "fix", origin, version=v)
    if name == "ad_archive":
        if a.get("confirm"):
            data.archive(db, a["id"], a["v"])
            return view("Savol arxivlandi.", [back(origin)])
        return view(
            "Savol yangi quizlardan chiqarilsinmi?",
            [[("📦 Arxivlash", dict(a, confirm=True))], back(origin)],
        )
    if name == "ad_report":
        args = {
            k: a[k]
            for k in ("q", "uid", "period", "mode", "outcome", "unique", "page")
            if k in a
        }
        rows, total, p, n = rep.report(db, **args)
        buttons = [
            [
                b(
                    ("✅ " if x["ok"] else "❌ ") + data.identity(x) + " · " + x["q"],
                    "ad_answer",
                    a=x["a"],
                    back=a,
                )
            ]
            for x in rows
        ]
        if a.get("q"):
            buttons += [
                [
                    ("👥 O‘quvchilar", dict(a, unique=True, page=0)),
                    ("🕓 Barcha urinishlar", dict(a, unique=False, page=0)),
                ]
            ]
        info = " · ".join(
            [
                a.get("q", "So‘nggi javoblar"),
                "O‘quvchilar" if a.get("unique") else "Urinishlar",
                {"normal": "Oddiy quiz", "practice": "Mashq"}[a.get("mode", "normal")],
                {"all": "Barcha vaqt", "day": "Bugun", "week": "Shu hafta"}[
                    a.get("period", "all")
                ],
                {"all": "Barchasi", "right": "To‘g‘ri", "wrong": "Xato"}[
                    a.get("outcome", "all")
                ],
            ]
        )
        return view(
            info + "\n" + total,
            buttons
            + page_rows(a, p, n)
            + filters(a, [("period", "Davr"), ("mode", "Rejim"), ("outcome", "Natija")])
            + [[("🔄 Yangilash", a)], back(origin)],
        )
    if name == "ad_answer":
        x, t = data.card(db, a["a"])
        return view(
            t, [[b("👤 O‘quvchi", "ad_student", uid=x["uid"], back=a)], back(origin)]
        )
    if name == "ad_students":
        rows, total, p, n = rep.students(db, a.get("search", ""), a.get("page", 0))
        return view(
            "👥 O‘quvchilar · " + total,
            [[b(data.identity(x), "ad_student", uid=x["uid"], back=a)] for x in rows]
            + page_rows(a, p, n)
            + [[b("🔎 ID / @username", "ad_search", origin=a)], back(MENU)],
        )
    if name == "ad_student":
        who = a["uid"]
        return view(
            data.identity(data.user(db, who)) + "\n" + rep.profile(db, who),
            [
                [b("📋 Ishlagan quizlar", "ad_history", uid=who, back=a)],
                [b("🕓 Javoblar tarixi", "ad_report", uid=who, back=a)],
                back(origin),
            ],
        )
    if name == "ad_history":
        rows, total, p, n = rep.history(db, a["uid"], a.get("page", 0))
        return view(
            "Natijalar · " + total,
            [
                [b(user.history_label(x), "ad_result", uid=a["uid"], r=x["r"], back=a)]
                for x in rows
            ]
            + page_rows(a, p, n)
            + [back(origin)],
        )
    if name == "ad_result":
        return user.results(db, a["uid"], a, admin=True)
    if name == "ad_notify":
        m = data.notification(db, uid, a.get("mode"))
        return view(
            "Bildirishnomalar · " + NOTIFY[m],
            [[b(t, "ad_notify", mode=k)] for k, t in NOTIFY.items()] + [back(MENU)],
        )
    if name == "ad_stats":
        t, problems = rep.stats(db)
        difficulty=db.rows("SELECT b.id,b.title,count(a.a) total,coalesce(sum(a.ok),0) good FROM bank b LEFT JOIN answers a ON a.q=b.id GROUP BY b.id HAVING total>0 ORDER BY 1.0*good/total,b.id")
        hardest=difficulty[:5]; easiest=list(reversed(difficulty[-5:]))
        summary="\n\nEng qiyin (to‘g‘ri javob %):\n"+("\n".join(f"• {x['title'][:55]} — {100*x['good']/x['total']:.1f}%" for x in hardest) if hardest else "Ma’lumot yo‘q")
        summary+="\n\nEng oson (to‘g‘ri javob %):\n"+("\n".join(f"• {x['title'][:55]} — {100*x['good']/x['total']:.1f}%" for x in easiest) if easiest else "Ma’lumot yo‘q")
        return view(
            t + summary + "\n\nEng ko‘p xato qilingan savollar (xato / jami)",
            [
                [
                    b(
                        f"{x['q']} · {x['wrong']} / {x['total']}",
                        "ad_report",
                        q=x["q"],
                        back=a,
                    )
                ]
                for x in problems
            ]
            + [[b("📤 Savollar statistikasi CSV", "ad_export")]]
            + [back(MENU)],
        )
    if name == "ad_export":
        path=ROOT/"data"/"question_report.csv"
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(advanced.admin_question_csv(db),encoding="utf-8-sig")
        v=view("📤 Savollar statistikasi CSV tayyor.", [back(go("ad_stats"))])
        v.file=str(path)
        return v
    if name in ("ad_import", "ad_sample"):
        v = form(db, uid, "import", "JSON faylini yuboring.")
        v.rows.insert(0, [b("📎 JSON namunasi", "ad_sample")])
        if name == "ad_sample":
            v.file = str(ROOT / "data/questions_sample.json")
        return v
    if name == "ad_broadcast":
        return form(
            db, uid, "broadcast", "O‘quvchilarga yuboriladigan matnni kiriting."
        )
    if name == "ad_channel":
        if not CHANNEL:
            return view(
                "Kanalga chiqarish uchun .env ichida CHANNEL_ID ni kiriting.",
                [back(MENU)],
            )
        if "cat" not in a:
            return choose("Kanal posti uchun yo‘nalish", CATS, a, "cat", MENU)
        rows, total, p, n = rep.banklist(
            db, cat=a["cat"], status="active", page=a.get("page", 0)
        )
        return view(
            "Post uchun savol · " + total,
            [
                [b(x["id"] + " · " + x["title"][:40], "ad_post", id=x["id"], back=a)]
                for x in rows
            ]
            + page_rows(a, p, n)
            + [back(go("ad_channel"))],
        )
    if name == "ad_post":
        q, v, _ = db.question(a["id"])
        return view(
            "📣 Post namunasi\n\n" + post_text(q),
            [
                [
                    b(
                        "✅ Kanalga chiqarish",
                        "ad_publish",
                        id=q["id"],
                        v=v,
                        key=uuid4().hex,
                        back=a,
                    )
                ],
                back(origin),
            ],
        )
    if name == "ad_publish":
        return await publish(db, a, bot)
    if name == "ad_ai":
        day = now().date().isoformat()
        rows = ai.jobs(db, day)
        buttons = [
            [
                b(
                    f"{CATS[x['cat']]} / {LEVELS[x['lvl']]} · {job_status(x['status'])}",
                    "ad_job",
                    key=[day, x["cat"], x["lvl"]],
                )
            ]
            for x in rows
        ]
        if AI:
            buttons.append([b("➕ Yangi savollar yaratish", "ad_gen")])
            if any(x['status']=='draft' for x in rows):
                buttons.append([b("✅ Barcha qoralamalarni tasdiqlash", "ad_bulk", cmd="approve", day=day), b("❌ Barchasini rad etish", "ad_bulk", cmd="reject", day=day)])
        return view(
            f"🤖 AI savollar · {day}\nOllama savol qoralamalarini tayyorlaydi. Siz tasdiqlagan savollar quizga qo‘shiladi. API kaliti talab qilinmaydi.\n"
            + ("Generator yoqilgan" if AI else "Generator o‘chiq · AI_ENABLED=false"),
            buttons + [[("🔄 Yangilash", a)], back(MENU)],
        )
    if name == "ad_bulk":
        changed=ai.bulk_decision(db,a["day"],a["cmd"])
        return view(f"Ommaviy amal bajarildi: {len(changed)} ta qoralama.",[back(go("ad_ai"))])
    if name == "ad_gen":
        if not AI:
            raise ValueError("AI_ENABLED=false")
        background(asyncio.to_thread(ai.batch, db, now().date().isoformat()))
        return view(
            "Tugallanmagan to‘plamlar qayta tekshirilmoqda.", [back(go("ad_ai"))]
        )
    if name == "ad_job":
        key = a["key"]
        row = next(
            (x for x in ai.jobs(db, key[0]) if [x["cat"], x["lvl"]] == key[1:]), None
        )
        if not row:
            raise ValueError("Topshiriq topilmadi")
        text = (
            job_status(row["status"]) + f" · urinish {row['tries']}/3\n" + row["note"]
        )
        rows = []
        if row["status"] == "draft":
            q = json.loads(row["body"])
            text += "\n" + editor.template(q)
            rows = [
                [b(t, "ad_job_action", key=key, cmd=k, expected=row["body"])]
                for k, t in [
                    ("approve", "✅ Tasdiqlash"),
                    ("edit", "✏️ Tahrirlash"),
                    ("reject", "❌ Rad qilish"),
                ]
            ]
        if AI and row["status"] in ("draft", "error", "rejected"):
            rows.append(
                [
                    b(
                        "🔁 Qayta yaratish",
                        "ad_job_action",
                        key=key,
                        cmd="redo",
                        expected=row["body"],
                    )
                ]
            )
        return view(text, rows + [back(go("ad_ai"))])
    if name == "ad_job_action":
        key = a["key"]
        if a["cmd"] == "edit":
            return editor.new(
                db,
                uid,
                json.loads(a["expected"]),
                "fix",
                go("ad_job", key=key),
                job=key,
                expected=a["expected"],
            )
        ai.decision(db, key, a["cmd"], expected=a["expected"])
        if a["cmd"] == "redo" and AI:
            background(asyncio.to_thread(ai.generate, db, *key))
        return view("Qoralama holati yangilandi.", [back(go("ad_ai"))])
    raise ValueError("Tugma topilmadi")


def job_status(s):
    return {
        "pending": "Kutilmoqda",
        "running": "Yaratilmoqda",
        "draft": "Qoralama",
        "error": "Xato",
        "approved": "Tasdiqlangan",
        "rejected": "Rad etilgan",
    }[s]


async def checked_channel(bot, identifier, fallback_url=""):
    try:
        channel = await bot.get_chat(
            int(identifier) if identifier.startswith("-") else identifier
        )
        if channel.type != "channel":
            raise ValueError("Telegram kanalini tanlang.")
        me = await bot.get_me()
        member = await bot.get_chat_member(channel.id, me.id)
        if member.status not in ("administrator", "creator"):
            raise ValueError("Avval botni kanalga admin qiling.")
        url = (
            "https://t.me/" + channel.username
            if channel.username
            else channel.invite_link or fallback_url
        )
        if not url:
            if not getattr(member, "can_invite_users", False):
                raise ValueError(
                    "Yopiq kanal uchun botga taklif havolasi yaratish huquqini bering."
                )
            url = (
                await bot.create_chat_invite_link(channel.id, name="Cyber Quiz")
            ).invite_link
    except ValueError:
        raise
    except Exception:
        raise ValueError(
            "Kanalni tekshirib bo‘lmadi. Kanal manzili va botning admin huquqini tekshiring."
        )
    return dict(channel=str(channel.id), title=channel.title, url=url)


async def message(db, uid, text, bot, records=None, private=True):
    guard(uid, private)
    f = db.form(uid)
    kind = f.get("kind")
    if kind == "subscription":
        ref = text.strip()
        public = re.fullmatch(
            r"(?:@|https://t[.]me/)([A-Za-z][A-Za-z0-9_]{3,31})/?", ref
        )
        if public:
            ref = "@" + public[1]
        elif not re.fullmatch(r"-100[0-9]+", ref):
            raise ValueError(
                "Kanal @username yoki -100 bilan boshlangan raqamli ID ni yuboring."
            )
        sub = await checked_channel(bot, ref)
        enabled = db.subscription(CHANNEL, JOIN, REQUIRE)["enabled"]
        db.set_subscription(**sub, enabled=enabled)
        return await route(db, uid, go("ad_subscription"), bot)
    if kind == "editor":
        return editor.editor_text(db, uid, f, text)
    if kind == "search":
        return await route(db, uid, dict(f["back"], page=0, search=text.strip()), bot)
    key = uuid4().hex
    if kind == "import":
        n, d, errors = db.importing(records)
        v = view(
            f"Yangi: {n} · Takror: {d} · Xato: {len(errors)}",
            [back(go("ad_import")), [b("❌ Bekor qilish", "ad_cancel")]],
        )
        if errors:
            v.blocks += errors
        else:
            db.form(uid, dict(kind="import_preview", key=key, records=records))
            v.rows.insert(
                0, [b("✅ Importni tasdiqlash", "ad_confirm_import", key=key)]
            )
        return v
    if kind == "broadcast" and text.strip():
        dest = data.recipients(db)
        db.form(
            uid, dict(kind="broadcast_preview", key=key, recipients=dest, text=text)
        )
        return View(
            ["✉️ Namuna", text, f"Qabul qiluvchilar: {len(dest)}"],
            [
                [b("✅ Yuborish", "ad_confirm_send", key=key)],
                back(go("ad_broadcast")),
                [b("❌ Bekor qilish", "ad_cancel")],
            ],
        )
    raise ValueError("Tegishli tugmani tanlang yoki /cancel yozing.")


async def send_batch(db, uid, bot, f):
    good = 0
    for dest in f["recipients"]:
        try:
            await bot.send_message(dest, f["text"])
            good += 1
        except Exception:
            pass
        await asyncio.sleep(0.05)
    data.finish(db, f["key"], "done")
    await bot.send_message(
        uid, f"Yetkazildi: {good} · Yetkazilmadi: {len(f['recipients'])-good}"
    )


def post_text(q):
    return (
        CATS[q["category"]]
        + "\n\n"
        + q["text"]
        + "\n\n"
        + "\n".join(f"{chr(65+i)} · {x['text']}" for i, x in enumerate(q["options"]))
    )


async def publish(db, a, bot):
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    q, v, active = db.question(a["id"])
    if not CHANNEL or v != a["v"] or not active:
        raise ValueError("CHANNEL_ID yoki savol holatini tekshiring")
    if not data.claim(db, a["key"]):
        raise ValueError("Bu tasdiq avval ishlatilgan")
    try:
        me = await bot.get_me()
        link = f"https://t.me/{me.username}?start={q['category']}"
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🎯 Shu yo‘nalishda quiz ishlash", url=link)]
            ]
        )
        await bot.send_message(CHANNEL, post_text(q), reply_markup=kb)
    except Exception:
        data.finish(db, a["key"], "unknown")
        return view(
            "Yetkazish tasdiqlanmadi. Yangi urinishdan oldin kanalni tekshiring.",
            [back(a["back"])],
        )
    data.finish(db, a["key"], "done")
    return view("✅ Kanalga yuborildi.", [back(a["back"])])
