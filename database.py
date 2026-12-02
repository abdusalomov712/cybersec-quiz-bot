import sqlite3
import json
import secrets
from contextlib import contextmanager
from config import PATH
from services.bank import seed_bank, validate, norm


def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


SCHEMA = """
CREATE TABLE IF NOT EXISTS subscription(singleton INTEGER PRIMARY KEY CHECK(singleton=1),channel TEXT,url TEXT,title TEXT,enabled INTEGER);
CREATE TABLE IF NOT EXISTS users(uid INTEGER PRIMARY KEY,name TEXT,username TEXT);
CREATE TABLE IF NOT EXISTS pref(uid INTEGER,cat TEXT,lvl TEXT, stamp INTEGER,PRIMARY KEY(uid,cat));
CREATE TABLE IF NOT EXISTS bank(id TEXT PRIMARY KEY,cat TEXT,lvl TEXT,topic TEXT,title TEXT,norm TEXT UNIQUE,v INTEGER,active INTEGER);
CREATE TABLE IF NOT EXISTS versions(id TEXT,v INTEGER,body TEXT,PRIMARY KEY(id,v));
CREATE TABLE IF NOT EXISTS runs(r INTEGER PRIMARY KEY,uid INTEGER,cat TEXT,lvl TEXT,mode TEXT,state TEXT,pos INTEGER,n INTEGER,created TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS one_active ON runs(uid) WHERE state IN ('ask','feedback');
CREATE TABLE IF NOT EXISTS items(r INTEGER,pos INTEGER,q TEXT,v INTEGER,body TEXT,shown TEXT,PRIMARY KEY(r,pos));
CREATE INDEX IF NOT EXISTS seen ON items(q,shown);
CREATE TABLE IF NOT EXISTS answers(a INTEGER PRIMARY KEY,r INTEGER,pos INTEGER,uid INTEGER,q TEXT,choice INTEGER,ok INTEGER,points INTEGER,stamp TEXT,week TEXT,name TEXT,username TEXT,UNIQUE(r,pos));
CREATE INDEX IF NOT EXISTS report ON answers(q,uid,a);
CREATE TABLE IF NOT EXISTS chances(uid INTEGER,q TEXT,week TEXT,PRIMARY KEY(uid,q,week));
CREATE TABLE IF NOT EXISTS settings(uid INTEGER PRIMARY KEY,mode TEXT);
CREATE TABLE IF NOT EXISTS notices(a INTEGER,uid INTEGER,PRIMARY KEY(a,uid));
CREATE TABLE IF NOT EXISTS buttons(token TEXT PRIMARY KEY,uid INTEGER,action TEXT,UNIQUE(uid,action));
CREATE TABLE IF NOT EXISTS forms(uid INTEGER PRIMARY KEY,body TEXT);
CREATE TABLE IF NOT EXISTS panels(uid INTEGER,last INTEGER,ids TEXT,PRIMARY KEY(uid,last));
CREATE TABLE IF NOT EXISTS effects(token TEXT PRIMARY KEY,status TEXT);
CREATE TABLE IF NOT EXISTS jobs(day TEXT,cat TEXT,lvl TEXT,status TEXT,tries INTEGER,lease TEXT,body TEXT,note TEXT,PRIMARY KEY(day,cat,lvl));
CREATE TABLE IF NOT EXISTS daily(uid INTEGER,day TEXT,run INTEGER,PRIMARY KEY(uid,day));
CREATE TABLE IF NOT EXISTS achievements(uid INTEGER,badge TEXT,earned TEXT,PRIMARY KEY(uid,badge));
CREATE TABLE IF NOT EXISTS referrals(inviter INTEGER,invitee INTEGER UNIQUE,stamp TEXT,PRIMARY KEY(inviter,invitee));
CREATE TABLE IF NOT EXISTS tutor_state(uid INTEGER PRIMARY KEY,active INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS tournament_entries(uid INTEGER,week TEXT,points INTEGER DEFAULT 0,PRIMARY KEY(uid,week));
"""


class Store:
    def __init__(self, path=PATH):
        from pathlib import Path

        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.tx() as c:
            c.executescript(SCHEMA)
        with self.tx() as c:
            for q in seed_bank():
                if not c.execute(
                    "SELECT 1 FROM bank WHERE id=?", (q["id"],)
                ).fetchone():
                    self.put(c, q)

    @contextmanager
    def tx(self):
        c = sqlite3.connect(self.path, timeout=15)
        c.row_factory = sqlite3.Row
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def rows(self, sql, args=()):
        with self.tx() as c:
            return [dict(x) for x in c.execute(sql, args)]

    def write(self, sql, args=()):
        with self.tx() as c:
            return c.execute(sql, args).rowcount

    def put(self, c, q, version=None):
        validate(q)
        old = c.execute("SELECT v FROM bank WHERE id=?", (q["id"],)).fetchone()
        if (old and old["v"] != version) or (not old and version is not None):
            raise ValueError("ID mavjud yoki versiya o‘zgargan. Kartani yangilang.")
        v = version + 1 if version else 1
        other = c.execute(
            "SELECT id FROM bank WHERE norm=? AND id<>?", (norm(q["text"]), q["id"])
        ).fetchone()
        if other:
            raise ValueError("text: bu savol bankda bor")
        c.execute(
            """INSERT INTO bank VALUES(?,?,?,?,?,?,?,1) ON CONFLICT(id) DO UPDATE SET
        cat=excluded.cat,lvl=excluded.lvl,topic=excluded.topic,title=excluded.title,norm=excluded.norm,v=excluded.v""",
            (
                q["id"],
                q["category"],
                q["level"],
                q["topic"],
                q["text"],
                norm(q["text"]),
                v,
            ),
        )
        c.execute("INSERT INTO versions VALUES(?,?,?)", (q["id"], v, dump(q)))

    def question(self, id):
        row = self.rows(
            "SELECT body,v,active FROM bank JOIN versions USING(id,v) WHERE id=?", (id,)
        )
        if not row:
            raise ValueError("Savol topilmadi")
        return json.loads(row[0]["body"]), row[0]["v"], row[0]["active"]

    def identify(self, uid, name, username):
        with self.tx() as c:
            first = not c.execute("SELECT 1 FROM users WHERE uid=?", (uid,)).fetchone()
            c.execute(
                "INSERT OR REPLACE INTO users VALUES(?,?,?)", (uid, name, username)
            )
            return first

    def token(self, uid, action):
        body = dump(action)
        with self.tx() as c:
            row = c.execute(
                "SELECT token FROM buttons WHERE uid=? AND action=?", (uid, body)
            ).fetchone()
            if row:
                return row[0]
            key = secrets.token_urlsafe(9)
            c.execute("INSERT INTO buttons VALUES(?,?,?)", (key, uid, body))
            return key

    def resolve(self, uid, key):
        rows = self.rows(
            "SELECT action FROM buttons WHERE uid=? AND token=?", (uid, key)
        )
        if not rows:
            raise ValueError("Bu tugma sizga tegishli emas yoki eskirgan.")
        return json.loads(rows[0]["action"])

    def form(self, uid, body=None):
        if body is not None:
            self.write("INSERT OR REPLACE INTO forms VALUES(?,?)", (uid, dump(body)))
            return body
        row = self.rows("SELECT body FROM forms WHERE uid=?", (uid,))
        return json.loads(row[0]["body"]) if row else {}

    def importing(self, rows, save=False):
        if not isinstance(rows, list) or not rows:
            raise ValueError("Faylda savollar massivi bo‘lishi kerak")
        errors, fresh, dup = [], [], 0
        with self.tx() as c:
            ids = {x[0] for x in c.execute("SELECT id FROM bank")}
            texts = {x[0] for x in c.execute("SELECT norm FROM bank")}
            for i, q in enumerate(rows, 1):
                try:
                    validate(q)
                    if q["id"] in ids or norm(q["text"]) in texts:
                        dup += 1
                    else:
                        fresh.append(q)
                        ids.add(q["id"])
                        texts.add(norm(q["text"]))
                except ValueError as e:
                    errors.append(f"{i}-yozuv · {e}")
            if save and not errors:
                for q in fresh:
                    self.put(c, q)
        return len(fresh), dup, errors

    def panel(self, uid, last):
        rows = self.rows("SELECT ids FROM panels WHERE uid=? AND last=?", (uid, last))
        return json.loads(rows[0]["ids"]) if rows else [last]

    def save_panel(self, uid, ids):
        if len(ids) > 1:
            self.write(
                "INSERT OR REPLACE INTO panels VALUES(?,?,?)", (uid, ids[-1], dump(ids))
            )

    def subscription(self, channel, url, enabled):
        rows = self.rows(
            "SELECT channel,url,title,enabled FROM subscription WHERE singleton=1"
        )
        return (
            rows[0]
            if rows
            else dict(channel=channel, url=url, title=channel, enabled=enabled)
        )

    def set_subscription(self, channel, url, title, enabled):
        self.write(
            "INSERT OR REPLACE INTO subscription VALUES(1,?,?,?,?)",
            (channel, url, title, int(enabled)),
        )
