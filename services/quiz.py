import json
import random
from collections import Counter
from datetime import timedelta
from config import now, periods, CATS, LEVELS, TZ
from database import dump


def active(db, uid):
    rows = db.rows(
        "SELECT * FROM runs WHERE uid=? AND state IN ('ask','feedback')", (uid,)
    )
    return rows[0] if rows else None


def owned(c, uid, r):
    row = c.execute("SELECT * FROM runs WHERE uid=? AND r=?", (uid, r)).fetchone()
    if not row:
        raise ValueError("Urinish topilmadi")
    return row


def start(db, uid, cat, lvl, *, repeat=False, replace=0, source=0, topic=None):
    stamp = now().isoformat()
    with db.tx() as c:
        current = c.execute(
            "SELECT r FROM runs WHERE uid=? AND state IN ('ask','feedback')", (uid,)
        ).fetchone()
        mode = "practice" if source or topic is not None else "normal"
        if mode == "normal":
            if cat not in CATS or lvl not in LEVELS:
                raise ValueError("To‘plam topilmadi")
            rows = c.execute(
                """SELECT b.id,b.v,v.body,
                coalesce((SELECT last_seen FROM quiz_seen s WHERE s.uid=? AND s.q=b.id),
                  (SELECT MAX(i.shown) FROM items i JOIN runs r USING(r) WHERE r.uid=? AND i.q=b.id)) AS last,
                CASE WHEN EXISTS(SELECT 1 FROM quiz_seen s WHERE s.uid=? AND s.q=b.id)
                     OR EXISTS(SELECT 1 FROM items i JOIN runs r USING(r) WHERE r.uid=? AND i.q=b.id)
                THEN 1 ELSE 0 END seen
                FROM bank b JOIN versions v USING(id,v)
                WHERE b.active=1 AND b.cat=? AND b.lvl=?
                ORDER BY seen ASC, last IS NOT NULL ASC, last ASC, random() LIMIT 10""",
                (uid, uid, uid, uid, cat, lvl),
            ).fetchall()
            if len(rows) < 10:
                return "short", 0
            # Faqat barcha savollar allaqachon ko'rilgan bo'lsa va repeat=False bo'lsa qayta so'raymiz
            all_seen = all(r["seen"] == 1 for r in rows)
            if all_seen and not repeat:
                return "repeat", 0
        elif source:
            old = owned(c, uid, source)
            if old["state"] != "done":
                raise ValueError("Urinish tugallanmagan")
            cat, lvl = old["cat"], old["lvl"]
            rows = c.execute(
                """SELECT i.q id,i.v,i.body FROM items i JOIN answers a USING(r,pos)
            WHERE i.r=? AND a.ok=0 ORDER BY i.pos""",
                (source,),
            ).fetchall()
        else:
            rows = c.execute(
                """WITH errors AS (SELECT i.q id,i.v,i.body,
            row_number() OVER(PARTITION BY i.q ORDER BY a.a DESC) seq FROM answers a JOIN items i USING(r,pos)
            JOIN runs u USING(r) WHERE a.uid=? AND u.mode='normal' AND a.ok=0)
            SELECT * FROM errors WHERE seq=1 AND json_extract(body,'$.topic')=? ORDER BY random() LIMIT 10""",
                (uid, topic),
            ).fetchall()
            if rows:
                q = json.loads(rows[0]["body"])
                cat, lvl = q["category"], q["level"]
        if not rows:
            raise ValueError("Mashq uchun xato yo‘q")
        if current and current[0] != replace:
            return "conflict", current[0]
        if current:
            c.execute("UPDATE runs SET state='closed' WHERE r=?", (replace,))
        r = c.execute(
            "INSERT INTO runs(uid,cat,lvl,mode,state,pos,n,created) VALUES(?,?,?,?,'ask',1,?,?)",
            (uid, cat, lvl, mode, len(rows), stamp),
        ).lastrowid
        if mode == "normal":
            c.execute("INSERT OR REPLACE INTO pref VALUES(?,?,?,?)", (uid, cat, lvl, r))
        for i, row in enumerate(rows, 1):
            q = json.loads(row["body"])
            random.shuffle(q["options"])
            c.execute(
                "INSERT INTO items VALUES(?,?,?,?,?,?)",
                (r, i, row["id"], row["v"], dump(q), stamp if i == 1 else None),
            )

        return "ok", r


def screen(db, uid, r):
    with db.read() as c:
        run = dict(owned(c, uid, r))
        if run["state"] == "closed":
            raise ValueError("Bu quiz yopilgan")
        item = c.execute(
            "SELECT body FROM items WHERE r=? AND pos=?", (r, run["pos"])
        ).fetchone()
        ans = c.execute(
            "SELECT * FROM answers WHERE r=? AND pos=?", (r, run["pos"])
        ).fetchone()
        return run, json.loads(item[0]), dict(ans) if ans else None


def answer(db, uid, r, pos, qid, choice, moment=None, admins=()):
    moment = (moment or now()).astimezone(TZ)
    stamp = moment.isoformat()
    week = periods(moment)[1]
    with db.tx() as c:
        run = owned(c, uid, r)
        if run["state"] != "ask" or run["pos"] != pos:
            return False
        item = c.execute("SELECT * FROM items WHERE r=? AND pos=?", (r, pos)).fetchone()
        q = json.loads(item["body"])
        if (
            qid != item["q"]
            or not isinstance(choice, int)
            or not 0 <= choice < len(q["options"])
        ):
            raise ValueError("Noto‘g‘ri savol yoki variant")
        ok = int(q["options"][choice]["id"] == q["correct"])
        c.execute(
            "INSERT INTO quiz_seen(uid,q,last_seen,seen_count) VALUES(?,?,?,1) "
            "ON CONFLICT(uid,q) DO UPDATE SET last_seen=excluded.last_seen,seen_count=seen_count+1",
            (uid, qid, stamp),
        )
        pts = 0
        if run["mode"] == "normal":
            fresh = c.execute(
                "INSERT OR IGNORE INTO chances VALUES(?,?,?)", (uid, qid, week)
            ).rowcount
            pts = fresh * ok * 10
        user = c.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
        a = c.execute(
            "INSERT INTO answers(r,pos,uid,q,choice,ok,points,stamp,week,name,username) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                r,
                pos,
                uid,
                qid,
                choice,
                ok,
                pts,
                stamp,
                week,
                user["name"],
                user["username"],
            ),
        ).lastrowid
        c.execute(
            "UPDATE runs SET state=? WHERE r=?",
            ("done" if pos == run["n"] else "feedback", r),
        )
        if run["mode"] == "normal":
            if not ok:
                due_day = (moment.date() + timedelta(days=1)).isoformat()
                c.execute(
                    "INSERT INTO spaced_repetition(uid,q,due,interval) VALUES(?,?,?,1) "
                    "ON CONFLICT(uid,q) DO UPDATE SET due=excluded.due,interval=1",
                    (uid, qid, due_day),
                )
            else:
                c.execute("DELETE FROM spaced_repetition WHERE uid=? AND q=?", (uid, qid))
            c.execute(
                "UPDATE tournament_entries SET points=points+? WHERE uid=? AND week=?",
                (pts, uid, week),
            )
        for admin in admins:
            s = c.execute("SELECT mode FROM settings WHERE uid=?", (admin,)).fetchone()
            if s and s[0] in ("all", "right" if ok else "wrong"):
                c.execute("INSERT INTO notices VALUES(?,?)", (a, admin))
        return True


def advance(db, uid, r, pos):
    with db.tx() as c:
        run = owned(c, uid, r)
        if run["state"] == "feedback" and run["pos"] == pos:
            c.execute("UPDATE runs SET pos=pos+1,state='ask' WHERE r=?", (r,))
            c.execute(
                "UPDATE items SET shown=? WHERE r=? AND pos=?",
                (now().isoformat(), r, pos + 1),
            )


def label(q, i):
    return f"{chr(65+i)} — {q['options'][i]['text']}"


def review(q, a):
    key = next(i for i, o in enumerate(q["options"]) if o["id"] == q["correct"])
    return (
        f"{'✅ To‘g‘ri' if a['ok'] else '❌ Xato'} · +{a['points']} ball\n"
        f"Sizning javobingiz: {label(q,a['choice'])}\nTo‘g‘ri javob: {label(q,key)}\nIzoh: {q['explanation']}"
    )


def result(db, uid, r, page):
    with db.read() as c:
        run = owned(c, uid, r)
        if run["state"] != "done" or page not in range((run["n"] + 4) // 5):
            raise ValueError("Natija sahifasi topilmadi")
        rows = c.execute(
            "SELECT a.*,i.body FROM answers a JOIN items i USING(r,pos) WHERE r=? ORDER BY pos",
            (r,),
        ).fetchall()
    good = sum(x["ok"] for x in rows)
    n = len(rows)
    missed = Counter(json.loads(x["body"])["topic"] for x in rows if not x["ok"])
    title = (
        f"🎯 Natija: {good}/{n} · {good*100/n:.0f}%\n✅ To‘g‘ri: {good} ta · ❌ Xato: {n-good} ta\n"
        f"🏅 Bu {'mashqda' if run['mode']=='practice' else 'quizda'}: +{sum(x['points'] for x in rows)} ball\n"
        + (
            "📚 Takrorlash kerak: " + ", ".join(t for t, _ in missed.most_common())
            if missed
            else "🎉 Barcha javoblaringiz to‘g‘ri!"
        )
    )
    blocks = [title]
    for x in rows[page * 5 : page * 5 + 5]:
        q = json.loads(x["body"])
        blocks.append(f"{x['pos']}. {q['text']}\n" + review(q, x))
    return dict(run), n - good, blocks