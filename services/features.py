"""Gamification, learning paths, referrals, tournament and safe AI tutor."""
import json
import os
from datetime import timedelta
from urllib.request import Request, urlopen
from config import CATS, LEVELS, OLLAMA, MODEL, now, periods
from database import dump

BADGES = [
    ("first_quiz", "🎯 Birinchi qadam", "Birinchi quizni tugating"),
    ("ten_quizzes", "📚 Bilimdon", "10 ta quizni tugating"),
    ("hundred_answers", "💯 Yuztalik", "100 ta savolga javob bering"),
    ("accuracy_80", "🧠 Aniqlik ustasi", "Kamida 20 javobda 80% aniqlikka erishing"),
    ("daily_7", "🔥 7 kunlik seriya", "7 kun ketma-ket kunlik vazifa"),
    ("referral_3", "🤝 Ustoz-elchi", "3 do‘st taklif qiling"),
]


def today():
    return now().date().isoformat()


def record_referral(db, inviter, invitee):
    if inviter and inviter != invitee and db.rows("SELECT 1 FROM users WHERE uid=?", (inviter,)):
        db.write("INSERT OR IGNORE INTO referrals VALUES(?,?,?)", (inviter, invitee, now().isoformat()))


def referral_count(db, uid):
    return db.rows("SELECT count(*) n FROM referrals WHERE inviter=?", (uid,))[0]["n"]


def daily(db, uid):
    day = today()
    row = db.rows(
        "SELECT d.run FROM daily d JOIN runs r ON r.r=d.run WHERE d.uid=? AND d.day=? AND r.state='done'",
        (uid, day),
    )
    return row[0]["run"] if row else 0


def set_daily(db, uid, run):
    db.write("INSERT OR REPLACE INTO daily VALUES(?,?,?)", (uid, today(), run))


def streak(db, uid):
    days = {
        x["day"]
        for x in db.rows(
            "SELECT d.day FROM daily d JOIN runs r ON r.r=d.run WHERE d.uid=? AND r.state='done'",
            (uid,),
        )
    }
    d = now().date()
    count = 0
    if d.isoformat() not in days:
        d -= timedelta(days=1)
    while d.isoformat() in days:
        count += 1
        d -= timedelta(days=1)
    return count


def award_badges(db, uid):
    stats = db.rows(
        """SELECT count(DISTINCT r.r) quizzes,count(a.a) answers,coalesce(sum(a.ok),0) good
      FROM runs r LEFT JOIN answers a ON a.r=r.r WHERE r.uid=? AND r.mode='normal' AND r.state='done'""",
        (uid,),
    )[0]
    checks = {
        "first_quiz": stats["quizzes"] >= 1,
        "ten_quizzes": stats["quizzes"] >= 10,
        "hundred_answers": stats["answers"] >= 100,
        "accuracy_80": stats["answers"] >= 20 and stats["good"] / stats["answers"] >= 0.8,
        "daily_7": streak(db, uid) >= 7,
        "referral_3": referral_count(db, uid) >= 3,
    }
    have = {x["badge"] for x in db.rows("SELECT badge FROM achievements WHERE uid=?", (uid,))}
    for key, ok in checks.items():
        if ok and key not in have:
            db.write("INSERT OR IGNORE INTO achievements VALUES(?,?,?)", (uid, key, now().isoformat()))
    return db.rows("SELECT badge,earned FROM achievements WHERE uid=? ORDER BY earned", (uid,))


def badge_text(db, uid):
    earned = award_badges(db, uid)
    names = {k: (n, d) for k, n, d in BADGES}
    if not earned:
        return "Hali medal yo‘q. Quiz va kunlik vazifalarni bajaring!"
    return "\n".join(names[x["badge"]][0] + " · " + names[x["badge"]][1] for x in earned)


def stats_text(db, uid):
    row = db.rows(
        """SELECT count(*) n,coalesce(sum(ok),0) good,coalesce(sum(points),0) pts,
      count(DISTINCT r) quizzes FROM answers a JOIN runs r USING(r) WHERE a.uid=? AND r.mode='normal'""",
        (uid,),
    )[0]
    accuracy = 100 * row["good"] / row["n"] if row["n"] else 0
    weak = db.rows(
        """SELECT json_extract(i.body,'$.topic') topic,count(*) wrong FROM answers a JOIN items i USING(r,pos)
      JOIN runs r USING(r) WHERE a.uid=? AND r.mode='normal' AND a.ok=0 GROUP BY topic ORDER BY wrong DESC LIMIT 3""",
        (uid,),
    )
    return (
        f"📊 Umumiy statistika\nTugallangan quiz: {row['quizzes']}\nJavoblar: {row['good']}/{row['n']} to‘g‘ri ({accuracy:.1f}%)\n"
        f"To‘plangan ball: {row['pts']}\nKunlik seriya: {streak(db, uid)} kun\n\nQayta o‘rganish kerak bo‘lgan mavzular:\n"
        + ("\n".join(f"• {x['topic']} — {x['wrong']} xato" for x in weak) if weak else "Hozircha xato mavzu yo‘q")
    )


def path_text(db, uid):
    out = ["🎓 O‘quv yo‘li", "Har yo‘nalishda Beginner → Junior → Senior tartibida o‘ting."]
    for cat, title in CATS.items():
        completed = {
            x["lvl"]
            for x in db.rows(
                "SELECT lvl FROM runs WHERE uid=? AND cat=? AND mode='normal' AND state='done' GROUP BY lvl",
                (uid, cat),
            )
        }
        unlocked = "beginner"
        if "beginner" in completed:
            unlocked = "junior"
        if "junior" in completed:
            unlocked = "senior"
        out.append("\n" + title)
        for lvl, lname in LEVELS.items():
            out.append(("✅ " if lvl in completed else "🔓 " if lvl == unlocked else "🔒 ") + lname)
    return "\n".join(out)


def tournament_text(db):
    week = periods(now())[1]
    rows = db.rows(
        """SELECT a.uid,u.name,sum(a.points) pts,count(*) answers FROM answers a JOIN users u USING(uid)
      JOIN runs r USING(r) WHERE a.week=? AND r.mode='normal' GROUP BY a.uid ORDER BY pts DESC,a.uid LIMIT 10""",
        (week,),
    )
    if not rows:
        return "🏆 Haftalik turnir\nHozircha ishtirokchilar yo‘q. Birinchi bo‘lib quiz boshlang!"
    return "🏆 Haftalik turnir · " + week + "\n\n" + "\n".join(
        f"{i}. {x['name'] or 'O‘quvchi'} — {x['pts']} ball" for i, x in enumerate(rows, 1)
    )


def admin_dashboard(db):
    q = lambda sql, args=(): db.rows(sql, args)[0]
    users = q("SELECT count(*) n FROM users")["n"]
    today_active = q("SELECT count(DISTINCT uid) n FROM answers WHERE stamp>=?", (today(),))["n"]
    runs = q("SELECT count(*) n FROM runs")["n"]
    done = q("SELECT count(*) n FROM runs WHERE state='done'")["n"]
    referrals = q("SELECT count(*) n FROM referrals")["n"]
    badges = q("SELECT count(*) n FROM achievements")["n"]
    return (
        "🖥 ADMIN DASHBOARD\n\n"
        + f"👥 Jami o‘quvchilar: {users}\n⚡ Bugun faol: {today_active}\n"
        + f"📝 Quizlar: {done}/{runs} tugallangan\n🤝 Takliflar: {referrals}\n🏅 Olingan medallar: {badges}\n"
        + f"📚 Savollar banki: {q('SELECT count(*) n FROM bank WHERE active=1')['n']} faol savol"
    )


def _post_json(url, payload, headers=None, timeout=20):
    req_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    }
    if headers:
        req_headers.update(headers)
    req = Request(url, data=dump(payload).encode(), headers=req_headers)
    with urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _ask_ollama(prompt):
    if not OLLAMA:
        return None
    data = _post_json(
        OLLAMA.rstrip("/") + "/api/generate",
        {"model": MODEL, "prompt": prompt, "stream": False},
        timeout=25,
    )
    return data.get("response")


def _ask_openai_compatible(base_url, api_key, model, prompt):
    if not base_url or not api_key or not model:
        return None
    url = base_url.rstrip("/") + "/chat/completions"
    data = _post_json(
        url,
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.4,
        },
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=20,
    )
    choices = data.get("choices") or []
    if not choices:
        return None
    return (choices[0].get("message") or {}).get("content")


def tutor_answer(question):
    if not question or not question.strip():
        return "Savolingizni yozing."

    prompt = (
        "Siz o‘zbek tilida tushuntiradigan IT ustozisiz. Mavzular: kiberxavfsizlik, dasturlash va raqamli gigiyena. "
        "Faqat himoyaviy va qonuniy ta'lim doirasida javob bering; tizimga buzib kirish, zararli kod yoki hujum amaliyotini ko‘rsatmang. "
        "Tushunarli, qisqa ta'rif va xavfsiz misol bering.\nO‘quvchi savoli: "
        + question.strip()[:1000]
    )

    providers = [
        lambda: _ask_openai_compatible(
            os.getenv("AI_API_1_URL", "").strip(),
            os.getenv("AI_API_1_KEY", "").strip(),
            os.getenv("AI_API_1_MODEL", "").strip(),
            prompt,
        ),
        lambda: _ask_openai_compatible(
            os.getenv("AI_API_2_URL", "").strip(),
            os.getenv("AI_API_2_KEY", "").strip(),
            os.getenv("AI_API_2_MODEL", "").strip(),
            prompt,
        ),
        lambda: _ask_openai_compatible(
            os.getenv("AI_API_3_URL", "").strip(),
            os.getenv("AI_API_3_KEY", "").strip(),
            os.getenv("AI_API_3_MODEL", "").strip(),
            prompt,
        ),
        lambda: _ask_ollama(prompt),
    ]

    for idx, call_provider in enumerate(providers, 1):
        try:
            ans = call_provider()
            if ans and str(ans).strip():
                return str(ans).strip()[:3500]
        except Exception as e:
            print(f"[AI_TUTOR] Provider {idx} error: {e}", flush=True)
            continue

    return "AI ustoz hozir ulanmayapti. API kalitlari/URL manzillari yoki Ollama sozlamalarini tekshiring."