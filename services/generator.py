import json
import re
import uuid
from datetime import timedelta
from difflib import SequenceMatcher
from urllib.request import Request, urlopen
from config import CATS, LEVELS, OLLAMA, MODEL, now
from database import dump
from services.bank import validate, norm


def ollama(cat, lvl, topics):
    count = 3 if lvl == "beginner" else 4
    shape = {
        "topic": "mavzu",
        "text": "savol",
        "options": [{"id": chr(65 + i), "text": "variant"} for i in range(count)],
        "correct": "A",
        "explanation": "izoh",
    }
    guide = {
        "beginner": "Faqat bitta sodda savol jumlasi, bitta tushuncha va juda qisqa variantlar.",
        "junior": "Kichik amaliy vaziyat va bitta vazifa.",
        "senior": "Aniq maqsad va cheklovli vaziyat, to‘rtta ishonarli variant, yagona eng yaxshi yechim.",
    }
    prompt = dump(
        {
            "yo‘nalish": cat,
            "daraja": lvl,
            "oldingi_mavzular": topics,
            "talab": "O‘zbekcha yangi savol. Faqat himoyaviy boshqaruv, dasturlash yoki raqamli gigiyena. "
            + guide[lvl],
            "shakl": shape,
        }
    )
    req = Request(
        OLLAMA + "/api/generate",
        data=dump(
            dict(model=MODEL, prompt=prompt, format="json", stream=False, think=False)
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=90) as resp:
        return json.loads(json.load(resp)["response"])


def generate(db, day, cat, lvl, model=ollama):
    key = (day, cat, lvl)
    lease = (now() + timedelta(minutes=3)).isoformat()
    with db.tx() as c:
        c.execute(
            "INSERT OR IGNORE INTO jobs VALUES(?,?,?,'pending',0,'',NULL,'')", key
        )
        changed = c.execute(
            """UPDATE jobs SET status='running',tries=tries+1,lease=? WHERE day=? AND cat=? AND lvl=?
        AND (status IN ('pending','error') OR (status='running' AND lease<?)) AND tries<3""",
            (lease, *key, now().isoformat()),
        ).rowcount
        if not changed:
            c.execute(
                """UPDATE jobs SET status='error',note='Urinishlar tugadi' WHERE day=? AND cat=? AND lvl=?
            AND status='running' AND tries>=3 AND lease<?""",
                (*key, now().isoformat()),
            )
            return
    try:
        topics = [
            x["topic"]
            for x in db.rows(
                "SELECT DISTINCT topic FROM bank WHERE cat=? AND lvl=?", (cat, lvl)
            )
        ]
        obj = model(cat, lvl, topics)
        if not isinstance(obj, dict):
            raise ValueError("JSON obyekt kerak")
        q = dict(obj, id=f"AI-{day}-{cat}-{lvl}", category=cat, level=lvl)
        validate(q)
        if lvl == "beginner" and (
            len(q["text"].split()) > 20
            or len(re.findall(r"[?!.](?:\s|$)", q["text"])) > 1
            or any(len(o["text"].split()) > 6 for o in q["options"])
        ):
            raise ValueError("Beginner: qisqa bitta jumla va sodda variantlar kerak")
        with db.tx() as c:
            known = [
                r[0]
                for r in c.execute(
                    "SELECT norm FROM bank UNION ALL SELECT json_extract(body,'$.text') FROM jobs WHERE status='draft'"
                )
            ]
            new = norm(q["text"])
            similarity = max(
                (SequenceMatcher(None, new, norm(x)).ratio() for x in known), default=0
            )
            if similarity == 1:
                raise ValueError("Aniq takror")
            note = "⚠️ O‘xshash savol mavjud" if similarity >= 0.78 else ""
            c.execute(
                "UPDATE jobs SET status='draft',body=?,note=? WHERE day=? AND cat=? AND lvl=? AND lease=?",
                (dump(q), note, *key, lease),
            )
    except Exception as e:
        msg = (
            str(e)[:180]
            if isinstance(e, ValueError)
            else "Ollama xizmatiga ulanib bo‘lmadi"
        )
        db.write(
            "UPDATE jobs SET status='error',note=? WHERE day=? AND cat=? AND lvl=? AND lease=?",
            (msg, *key, lease),
        )


def batch(db, day, model=ollama):
    for cat in CATS:
        for lvl in LEVELS:
            generate(db, day, cat, lvl, model)


def jobs(db, day):
    return db.rows("SELECT * FROM jobs WHERE day=? ORDER BY cat,lvl", (day,))


def decision(db, key, action, q=None, expected=None):
    with db.tx() as c:
        row = c.execute(
            "SELECT * FROM jobs WHERE day=? AND cat=? AND lvl=?", key
        ).fetchone()
        if not row or (expected and row["body"] != expected):
            raise ValueError("Qoralama yangilangan. Qayta oching.")
        if action == "redo" and row["status"] in ("draft", "error", "rejected"):
            c.execute(
                "UPDATE jobs SET status='pending',tries=0,note='',body=NULL WHERE day=? AND cat=? AND lvl=?",
                key,
            )
            return
        if row["status"] != "draft":
            raise ValueError("Bu qoralama allaqachon ko‘rib chiqilgan")
        if action == "edit":
            validate(q)
            c.execute(
                "UPDATE jobs SET body=? WHERE day=? AND cat=? AND lvl=?",
                (dump(q), *key),
            )
        else:
            if action == "approve":
                db.put(c, json.loads(row["body"]))
            c.execute(
                "UPDATE jobs SET status=? WHERE day=? AND cat=? AND lvl=?",
                ("approved" if action == "approve" else "rejected", *key),
            )


def bulk_decision(db, day, action="approve", categories=None, levels=None):
    """Atomically approve/reject all eligible drafts selected by category/level."""
    cats=set(categories or CATS); lvls=set(levels or LEVELS)
    changed=[]
    with db.tx() as c:
        rows=c.execute("SELECT * FROM jobs WHERE day=? AND status='draft' ORDER BY cat,lvl",(day,)).fetchall()
        for row in rows:
            if row['cat'] not in cats or row['lvl'] not in lvls: continue
            if action == "approve":
                q=json.loads(row['body']); validate(q); db.put(c,q)
                status='approved'
            elif action == "reject": status='rejected'
            else: raise ValueError("Bulk action approve yoki reject bo‘lishi kerak")
            c.execute("UPDATE jobs SET status=? WHERE day=? AND cat=? AND lvl=? AND status='draft'",(status,day,row['cat'],row['lvl']))
            changed.append((row['cat'],row['lvl']))
    return changed
