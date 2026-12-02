import json
from config import TZ, CATS, LEVELS
from datetime import datetime
from services.quiz import review


def user(db, uid):
    rows = db.rows("SELECT * FROM users WHERE uid=?", (uid,))
    if not rows:
        raise ValueError("O‘quvchi topilmadi")
    return rows[0]


def identity(row):
    return " · ".join(
        x
        for x in (
            row["name"] or "Ismsiz",
            "@" + row["username"] if row["username"] else "",
            f"ID: {row['uid']}",
        )
        if x
    )


def card(db, a):
    rows = db.rows(
        """SELECT a.*,i.body,i.v,r.mode FROM answers a JOIN items i USING(r,pos)
    JOIN runs r USING(r) WHERE a=?""",
        (a,),
    )
    if not rows:
        raise ValueError("Javob topilmadi")
    x = rows[0]
    q = json.loads(x["body"])
    stamp = datetime.fromisoformat(x["stamp"]).astimezone(TZ).strftime("%d.%m.%Y %H:%M")
    opts = "\n".join(f"{chr(65+i)} · {o['text']}" for i, o in enumerate(q["options"]))
    text = f"{identity(x)}\n{stamp} · Toshkent\n{CATS[q['category']]} / {LEVELS[q['level']]} · #{x['q']} v{x['v']}" f"\nMavzu: {q['topic']}\n{q['text']}\n{opts}\n" + review(
        q, x
    ) + "\n" + (
        "Oddiy quiz" if x["mode"] == "normal" else "Xatolar mashqi"
    )
    return x, text


def prefs(db, uid):
    return db.rows("SELECT * FROM pref WHERE uid=? ORDER BY stamp DESC", (uid,))


def archive(db, id, v):
    if not db.write("UPDATE bank SET active=0 WHERE id=? AND v=?", (id, v)):
        raise ValueError("Savol o‘zgargan")


def notification(db, uid, mode=None):
    if mode in ("off", "all", "right", "wrong"):
        db.write("INSERT OR REPLACE INTO settings VALUES(?,?)", (uid, mode))
    rows = db.rows("SELECT mode FROM settings WHERE uid=?", (uid,))
    return rows[0]["mode"] if rows else "off"


def claim_notice(db):
    with db.tx() as c:
        row = c.execute("SELECT a,uid FROM notices ORDER BY a,uid LIMIT 1").fetchone()
        if row:
            c.execute("DELETE FROM notices WHERE a=? AND uid=?", tuple(row))
            return tuple(row)


def recipients(db):
    return [x["uid"] for x in db.rows("SELECT uid FROM users ORDER BY uid")]


def claim(db, key):
    return bool(db.write("INSERT OR IGNORE INTO effects VALUES(?,'sending')", (key,)))


def finish(db, key, status):
    db.write("UPDATE effects SET status=? WHERE token=?", (status, key))
