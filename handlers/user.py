from contextlib import suppress
from config import CATS, LEVELS, ADMINS, REQUIRE, CHANNEL, JOIN
from keyboards import button as b, go, view, View, back, page_rows
from services import quiz as game, reports as rep, admin_data as data, features as feat, duel as duel_svc


def greeting(name, username):
    who = "@" + username if username else name
    return (
        ("Salom, " + who if who else "Salom")
        + "! 👋\nCybersecurit Quiz’ga xush kelibsiz. Qaysi yo‘nalishda bilimingizni sinab ko‘rasiz?"
    )


def home(db, uid, title="🏠 Bosh menyu"):
    run = game.active(db, uid)
    prefs = data.prefs(db, uid)
    rows = []
    if run:
        rows.append(
            [b(f"▶️ Davom etish · {run['pos']}/{run['n']}", "screen", r=run["r"])]
        )
    elif prefs:
        p = prefs[0]
        rows.append(
            [
                b(
                    f"🔁 Yana 10 ta · {CATS[p['cat']]} / {LEVELS[p['lvl']]}",
                    "start",
                    cat=p["cat"],
                    lvl=p["lvl"],
                )
            ]
        )
    buttons = [b(t, "levels", cat=c) for c, t in CATS.items()]
    rows += [
        buttons[:2], buttons[2:],
        [b("🔥 Kunlik vazifa", "daily"), b("🎓 O‘quv yo‘li", "learning_path")],
        [b("⚔️ 1v1 Duel", "duel_menu"), b("🏆 Turnir", "tournament")],
        [b("🏅 Medallar", "badges"), b("📊 Statistika", "stats")],
        [b("🤖 AI ustoz", "tutor"), b("👥 Do‘st taklif qilish", "referral")],
        [b("👤 Profilim", "profile"), b("🏆 Haftalik reyting", "board")],
    ]
    if uid in ADMINS:
        rows.append([b("⚙️ Admin menyu", "admin")])
    return view(title, rows)


def question(q):
    long = any(len(x["text"]) > 32 for x in q["options"])
    labels = [chr(65 + i) + " · " + o["text"] for i, o in enumerate(q["options"])]
    return q["text"] + ("\n\n" + "\n".join(labels) if long else ""), (
        [chr(65 + i) for i in range(len(labels))] if long else labels
    )


def results(db, uid, a, admin=False):
    r = a["r"]
    run, wrong, blocks = game.result(db, uid, r, a.get("page", 0))
    p = a.get("page", 0)
    rows = []
    if run["n"] > 5:
        rows.append(
            [("⬅️ Oldingi 5 ta" if p else "Keyingi 5 ta ➡️", dict(a, page=1 - p))]
        )
    if admin:
        rows.append(back(a["back"]))
    else:
        if wrong:
            rows.append(
                [
                    b(
                        "🔁 Xatolarimni qayta ishlash",
                        "start",
                        source=r,
                        cat=run["cat"],
                        lvl=run["lvl"],
                    )
                ]
            )
        rows.extend(
            [
                [b("▶️ Yana 10 ta", "start", cat=run["cat"], lvl=run["lvl"])],
                [
                    b("🎚 Darajani tanlash", "levels", cat=run["cat"]),
                    b("🏠 Bosh menyu", "home"),
                ],
            ]
        )
    return View(blocks, rows)


def display(db, uid, r):
    run, q, ans = game.screen(db, uid, r)
    pos = run["pos"]
    if run["state"] == "done":
        return results(db, uid, go("result", r=r))
    text, labels = question(q)
    title = f"{CATS[q['category']]} · {LEVELS[q['level']]}\nSavol {pos}/{run['n']}\n\n"
    if ans:
        return view(
            title + q["text"] + "\n\n" + game.review(q, ans),
            [
                [b("➡️ Keyingi savol", "next", r=r, pos=pos)],
                [b("🏠 Bosh menyu", "home")],
            ],
        )
    rows = [
        [b(label, "answer", r=r, pos=pos, q=q["id"], i=i)]
        for i, label in enumerate(labels)
    ]
    if all(len(s) == 1 for s in labels):
        rows = [[x[0] for x in rows]]
    return view(title + text, rows + [[b("🏠 Bosh menyu", "home")]])


async def route(db, uid, a, bot):
    name = a["name"]
    if name != "tutor":
        with suppress(Exception):
            db.write("DELETE FROM tutor_state WHERE uid=?", (uid,))

    if name == "home":
        return home(db, uid)

    if name == "duel_menu":
        rows = [
            [b(f"⚔️ {title}", "duel_pick_lvl", cat=cat) for cat, title in list(CATS.items())[:2]],
            [b(f"⚔️ {title}", "duel_pick_lvl", cat=cat) for cat, title in list(CATS.items())[2:]],
            [b("🏠 Bosh menyu", "home")],
        ]
        return view(
            "⚔️ 1v1 Duel\n\nYo‘nalishni tanlang. Do‘stingizga maxsus havola yuborasiz — ikkalangiz bir xil savollarni vaqtga qarshi ishlaysiz!",
            rows,
        )

    if name == "duel_pick_lvl":
        cat = a["cat"]
        rows = [
            [b(lname, "duel_create", cat=cat, lvl=lvl)]
            for lvl, lname in LEVELS.items()
        ] + [[b("⬅️ Orqaga", "duel_menu"), b("🏠 Bosh menyu", "home")]]
        return view(f"⚔️ {CATS[cat]}\n\nDuel darajasini tanlang:", rows)

    if name == "duel_create":
        ok, info, d_info = duel_svc.create_duel(db, uid, a["cat"], a["lvl"])
        if not ok or not d_info:
            return view(info, [[b("⚔️ 1v1 Duel", "duel_menu")], [b("🏠 Bosh menyu", "home")]])
        me = await bot.get_me()
        invite_link = f"https://t.me/{me.username}?start=duel_{d_info['id']}"
        return view(
            f"⚔️ Duel yaratildi! ({d_info['n']} ta savol)\n\n"
            f"Do‘stingizga shu havolani yuboring:\n{invite_link}\n\n"
            "Do‘stingiz kirgach yoki hozirning o‘zidayoq duelni boshlashingiz mumkin:",
            [
                [b("▶️ Duelni boshlash", "duel_screen", did=d_info["id"])],
                [b("🔄 Holatni tekshirish", "duel_screen", did=d_info["id"])],
                [b("🏠 Bosh menyu", "home")],
            ],
        )

    if name == "duel_screen":
        did = str(a["did"])
        scr = duel_svc.current_screen(db, did, uid)
        if scr["status"] == "finished_user":
            summary = duel_svc.format_summary(db, did)
            return view(
                summary,
                [
                    [b("🔄 Yangilash", "duel_screen", did=did)],
                    [b("⚔️ Yangi duel", "duel_menu"), b("🏠 Bosh menyu", "home")],
                ],
            )
        q = scr["question"]
        pos = scr["prog"]["pos"]
        total_q = scr["total_q"]
        opts = q.get("options") or []
        lines = [
            f"⚔️ 1v1 Duel · Savol {pos}/{total_q}",
            f"⏱ To‘g‘ri javoblar: {scr['prog']['correct_count']} · Vaqt: {scr['prog']['total_ms']/1000:.1f}s",
            "",
            q["text"],
            "",
        ]
        btn_rows = []
        for idx, opt in enumerate(opts):
            letter = chr(65 + idx)
            lines.append(f"{letter}) {opt['text']}")
            btn_rows.append([b(f"{letter}", "duel_ans", did=did, pos=pos, i=idx)])
        if len(btn_rows) == 4:
            btn_rows = [[r[0] for r in btn_rows]]
        btn_rows.append([b("🏠 Bosh menyu", "home")])
        return view("\n".join(lines), btn_rows)

    if name == "duel_ans":
        did = str(a["did"])
        pos = int(a["pos"])
        choice = int(a["i"])
        res = duel_svc.submit_answer(db, did, uid, pos, choice)
        if not res.get("accepted"):
            return await route(db, uid, {"name": "duel_screen", "did": did}, bot)

        sec = res["elapsed_ms"] / 1000.0
        verdict = (
            f"{'✅ To‘g‘ri!' if res['ok'] else '❌ Xato!'}\n"
            f"⏱ Sarflangan vaqt: {sec:.2f}s\n"
            f"To‘g‘ri javob: {res['correct_option']}"
            + (f"\nIzoh: {res['explanation']}" if res.get("explanation") else "")
        )

        if res["both_done"]:
            summary = duel_svc.format_summary(db, did)
            p1 = res["duel"]["inviter"]
            p2 = res["duel"]["invitee"]
            other_uid = p2 if uid == p1 else p1
            if other_uid:
                with suppress(Exception):
                    await bot.send_message(
                        other_uid,
                        "⚔️ 1v1 Duel yakunlandi!\n\n" + summary,
                    )
            return view(
                verdict + "\n\n" + summary,
                [[b("⚔️ Yangi duel", "duel_menu"), b("🏠 Bosh menyu", "home")]],
            )

        if res["user_finished"]:
            return view(
                verdict + "\n\n✅ Siz barcha savollarni tugatdingiz! Raqibingiz natijasi kutilmoqda.",
                [
                    [b("🔄 Natijani yangilash", "duel_screen", did=did)],
                    [b("🏠 Bosh menyu", "home")],
                ],
            )

        return view(
            verdict,
            [
                [b("➡️ Keyingi savol", "duel_screen", did=did)],
                [b("🏠 Bosh menyu", "home")],
            ],
        )

    if name == "daily":
        done = feat.daily(db, uid)
        if done:
            return view(
                f"🔥 Bugungi vazifani bajargansiz!\nSeriya: {feat.streak(db,uid)} kun",
                [[b("📊 Statistika", "stats")], [b("🏠 Bosh menyu", "home")]],
            )
        candidates = []
        for pref in data.prefs(db, uid):
            if (pref["cat"], pref["lvl"]) not in candidates:
                candidates.append((pref["cat"], pref["lvl"]))
        candidates.extend(
            (cat, lvl) for cat in CATS for lvl in LEVELS if (cat, lvl) not in candidates
        )
        status, r = "short", 0
        for cat, lvl in candidates:
            allowed_lvls, _ = feat.unlocked_levels(db, uid, cat)
            if lvl not in allowed_lvls:
                continue
            status, r = game.start(db, uid, cat, lvl, repeat=True)
            if status in ("ok", "conflict"):
                break
        if status != "ok":
            return view(
                "Kunlik aralash vazifa uchun faol quizni tugating yoki keyinroq urinib ko‘ring.",
                [[b("🏠 Bosh menyu", "home")]],
            )
        feat.set_daily(db, uid, r)
        return display(db, uid, r)
    if name == "stats":
        return view(
            feat.stats_text(db, uid),
            [[b("🏅 Medallar", "badges")], [b("🏠 Bosh menyu", "home")]],
        )
    if name == "badges":
        return view(
            "🏅 Sizning medallaringiz\n\n" + feat.badge_text(db, uid),
            [[b("📊 Statistika", "stats")], [b("🏠 Bosh menyu", "home")]],
        )
    if name == "learning_path":
        return view(
            feat.path_text(db, uid),
            [[b("🎚 Yo‘nalish tanlash", "levels", cat="cybersecurity")], [b("🏠 Bosh menyu", "home")]],
        )
    if name == "tournament":
        return view(
            feat.tournament_text(db),
            [
                [b("➕ Turnirga qo‘shilish", "tournament_join")],
                [b("🔄 Yangilash", "tournament")],
                [b("🏠 Bosh menyu", "home")],
            ],
        )
    if name == "tournament_join":
        week = feat.join_tournament(db, uid)
        return view(
            "✅ Turnirga qo‘shildingiz: "
            + week
            + "\nEndi oddiy quizlarda olgan ballaringiz turnir hisobiga qo‘shiladi.",
            [[b("🏆 Turnir jadvali", "tournament")], [b("🏠 Bosh menyu", "home")]],
        )
    if name == "referral":
        me = await bot.get_me()
        count = feat.referral_count(db, uid)
        link = f"https://t.me/{me.username}?start=ref_{uid}"
        return view(
            f"👥 Do‘stlaringizni taklif qiling!\n\nShaxsiy havolangiz:\n{link}\n\nTaklif qilganlar: {count}\n3 ta do‘st taklif qilsangiz medal olasiz.",
            [[b("🏠 Bosh menyu", "home")]],
        )
    if name == "tutor":
        db.write("INSERT OR REPLACE INTO tutor_state VALUES(?,1)", (uid,))
        return view(
            "🤖 AI ustoz\n\nSavolingizni yozing. IT, dasturlash va kiberxavfsizlik mavzularini xavfsiz ta’lim doirasida tushuntiraman. Chiqish uchun /cancel.",
            [[b("🏠 Bosh menyu", "home")]],
        )
    if name == "levels":
        cat = a["cat"]
        prefs = {x["cat"]: x["lvl"] for x in data.prefs(db, uid)}
        allowed_lvls, passed_lvls = feat.unlocked_levels(db, uid, cat)
        desc = [
            "mavzuni endi boshlayapman.",
            "asoslarni bilaman, amalda sinab ko‘raman.",
            "murakkab vaziyatlarni tahlil qilaman.",
        ]
        text = (
            CATS[cat]
            + "\n(Keyingi daraja uchun kamida 70% natija kerak)\n\n"
            + "\n".join(f"{title} — {d}" for title, d in zip(LEVELS.values(), desc))
        )
        rows = []
        for l, t in LEVELS.items():
            mark = "✅ " if l in passed_lvls else ("🔓 " if l in allowed_lvls else "🔒 ")
            mark += "✓ " if prefs.get(cat) == l else ""
            rows.append([b(mark + t, "start", cat=cat, lvl=l)])
        return view(text, rows + [[b("🏠 Bosh menyu", "home")]])
    if name in ("start", "screen", "answer", "next"):
        sub = db.subscription(CHANNEL, JOIN, REQUIRE)
        if sub["enabled"]:
            if not sub["channel"] or not sub["url"]:
                raise ValueError(
                    "Obuna uchun CHANNEL_ID va kanal havolasi sozlanishi kerak."
                )
            try:
                member = await bot.get_chat_member(sub["channel"], uid)
                allowed = member.status in ("member", "administrator", "creator") or (
                    member.status == "restricted" and member.is_member
                )
            except Exception:
                return view(
                    "A’zolikni tekshirib bo‘lmadi. Birozdan keyin qayta tekshiring.",
                    [[("✅ Tekshirish", a)], [b("🏠 Bosh menyu", "home")]],
                )
            if not allowed:
                return view(
                    "Quizni boshlash uchun kanalga qo‘shiling.",
                    [
                        [("📢 Kanalga qo‘shilish", {"url": sub["url"]})],
                        [("✅ Tekshirish", a)],
                        [b("🏠 Bosh menyu", "home")],
                    ],
                )
    if name == "start":
        if not a.get("source") and not a.get("topic"):
            ok, msg = feat.can_enter_level(db, uid, a["cat"], a["lvl"])
            if not ok:
                return view(
                    msg,
                    [
                        [b("🎓 O‘quv yo‘li", "learning_path")],
                        [b("📚 Boshqa daraja", "levels", cat=a["cat"])],
                        [b("🏠 Bosh menyu", "home")],
                    ],
                )
        status, r = game.start(db, uid, **{k: v for k, v in a.items() if k != "name"})
        if status == "ok":
            return display(db, uid, r)
        other = [b("📚 Boshqa daraja", "levels", cat=a["cat"])]
        if status == "repeat":
            return view(
                "Bu to‘plamni ko‘rib chiqdingiz.",
                [[("🔁 Takrorlash", dict(a, repeat=True))], other],
            )
        if status == "short":
            return view("Faol savollar 10 tadan kam. Boshqa darajani tanlang.", [other])
        return view(
            "Faol quiz bor. Qaysi birini davom ettirasiz?",
            [
                [b("▶️ Avvalgi quiz", "screen", r=r)],
                [("Avvalgisini yopib yangisini boshlash", dict(a, replace=r))],
            ],
        )
    if name == "answer":
        game.answer(db, uid, a["r"], a["pos"], a["q"], a["i"], admins=ADMINS)
        run_now = db.rows("SELECT state FROM runs WHERE r=?", (a["r"],))
        if run_now and run_now[0]["state"] == "done":
            feat.award_badges(db, uid)
            inviter = feat.confirm_referral(db, uid)
            if inviter:
                with suppress(Exception):
                    await bot.send_message(
                        inviter,
                        "🎉 Taklifingiz tasdiqlandi! Do‘stingiz birinchi quizini yakunladi. Referal mukofoti va progress hisoblandi.",
                    )
                with suppress(Exception):
                    await bot.send_message(
                        uid,
                        "🎁 Birinchi quiz uchun referal bonusingiz faollashtirildi!",
                    )
        res = display(db, uid, a["r"])
        run, q, ans = game.screen(db, uid, a["r"])
        if run["state"] == "done" and a["pos"] == run["n"]:
            res.blocks.insert(
                0, f"{run['pos']}-savol · {q['text']}\n" + game.review(q, ans)
            )
        return res
    if name == "next":
        game.advance(db, uid, a["r"], a["pos"])
    if name in ("next", "screen"):
        return display(db, uid, a["r"])
    if name == "result":
        return results(db, uid, a)
    if name == "profile":
        return view(
            "👤 Profilim\n" + rep.profile(db, uid),
            [
                [b("📋 Natijalarim", "history"), b("🔁 Xatolarim", "topics")],
                [b("🏠 Bosh menyu", "home")],
            ],
        )
    if name == "topics":
        rows, total, p, n = rep.topics(db, uid, a.get("page", 0))
        return view(
            "Mashq uchun mavzu · " + total,
            [
                [
                    b(
                        x["topic"],
                        "start",
                        topic=x["topic"],
                        cat="cybersecurity",
                        lvl="beginner",
                    )
                ]
                for x in rows
            ]
            + page_rows(a, p, n)
            + [back(go("profile"))],
        )
    if name == "history":
        rows, total, p, n = rep.history(db, uid, a.get("page", 0))
        return view(
            "Natijalarim · " + total,
            [[b(history_label(x), "result", r=x["r"])] for x in rows]
            + page_rows(a, p, n)
            + [back(go("profile"))],
        )
    if name == "board":
        cat = a.get("cat", "")
        board = rep.board(db, cat)
        lines = [f"🏆 {CATS.get(cat,'Umumiy')} · haftalik top-10"]
        for x in board[:10]:
            lines.append(f"{x['place']}. {x['name'] or 'O‘quvchi'} · {x['pts']} ball")
        mine = next((x for x in board if x["uid"] == uid), {})
        lines.append(
            f"Sizning o‘rningiz: {mine.get('place','—')} · {mine.get('pts',0)} ball"
        )
        return view(
            "\n".join(lines),
            [[b(t, "board", cat=c)] for c, t in {"": "Umumiy", **CATS}.items()]
            + [back(go("home"))],
        )
    raise ValueError("Tugma eskirgan")


def history_label(x):
    return (
        f"{x['created'][:16].replace('T',' ')} · {CATS[x['cat']]} / {LEVELS[x['lvl']]} · "
        + ("Mashq" if x["mode"] == "practice" else "Quiz")
    )