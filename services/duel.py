"""1v1 Duel mode: invite via link, shared question set, time-based tie-breaker."""
from datetime import datetime
import json
import random
import secrets
from config import CATS, LEVELS, TZ, now


def _parse_iso(ts_str: str | None) -> datetime | None:
    if not ts_str:
        return None
    try:
        dt = datetime.fromisoformat(ts_str)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=TZ)
        return dt.astimezone(TZ)
    except Exception:
        return None


def _pick_questions(db, cat: str, lvl: str, limit: int = 10) -> list[dict]:
    with db.read() as c:
        rows = c.execute(
            """SELECT v.body FROM bank b
               JOIN versions v USING(id, v)
               WHERE b.active = 1 AND b.cat = ? AND b.lvl = ?
               ORDER BY random() LIMIT ?""",
            (cat, lvl, limit),
        ).fetchall()
    items = []
    for row in rows:
        q = json.loads(row["body"])
        opts = list(q.get("options") or [])
        random.shuffle(opts)
        q["options"] = opts
        items.append(q)
    return items


def create_duel(db, uid: int, cat: str, lvl: str) -> tuple[bool, str, dict | None]:
    if cat not in CATS or lvl not in LEVELS:
        return False, "Yo‘nalish yoki daraja noto‘g‘ri.", None
    questions = _pick_questions(db, cat, lvl, limit=10)
    if len(questions) < 5:
        return False, "Duel uchun bazada yetarli savol topilmadi.", None

    stamp = now().astimezone(TZ).isoformat()
    duel_id = secrets.token_urlsafe(7)
    with db.tx() as c:
        c.execute(
            """INSERT INTO duels(id, inviter, invitee, questions, state, created, ends, winner)
               VALUES(?, ?, NULL, ?, 'waiting', ?, NULL, NULL)""",
            (duel_id, uid, json.dumps(questions, ensure_ascii=False), stamp),
        )
        c.execute(
            """INSERT INTO duel_progress(duel_id, uid, pos, correct_count, total_ms, last_shown_at, finished)
               VALUES(?, ?, 1, 0, 0, ?, 0)""",
            (duel_id, uid, stamp),
        )
    return True, "ok", {"id": duel_id, "cat": cat, "lvl": lvl, "n": len(questions)}


def join_duel(db, duel_id: str, uid: int) -> tuple[bool, str, dict | None]:
    stamp = now().astimezone(TZ).isoformat()
    with db.tx() as c:
        duel = c.execute("SELECT * FROM duels WHERE id = ?", (duel_id,)).fetchone()
        if not duel:
            return False, "Duel havolasi topilmadi yoki eskirgan.", None
        if duel["state"] == "finished":
            return False, "Bu duel allaqachon yakunlangan.", dict(duel)
        if duel["inviter"] == uid:
            return True, "already_in", dict(duel)
        if duel["invitee"] and duel["invitee"] != uid:
            return False, "Bu duelda allaqachon 2 ta ishtirokchi bor.", dict(duel)

        c.execute(
            "UPDATE duels SET invitee = ?, state = 'active' WHERE id = ?",
            (uid, duel_id),
        )
        c.execute(
            """INSERT OR IGNORE INTO duel_progress(duel_id, uid, pos, correct_count, total_ms, last_shown_at, finished)
               VALUES(?, ?, 1, 0, 0, ?, 0)""",
            (duel_id, uid, stamp),
        )
        updated = c.execute("SELECT * FROM duels WHERE id = ?", (duel_id,)).fetchone()
        return True, "joined", dict(updated)


def get_duel_for_user(db, duel_id: str, uid: int) -> dict | None:
    with db.read() as c:
        duel = c.execute("SELECT * FROM duels WHERE id = ?", (duel_id,)).fetchone()
        if not duel:
            return None
        if uid not in (duel["inviter"], duel["invitee"]):
            return None
        return dict(duel)


def current_screen(db, duel_id: str, uid: int) -> dict:
    stamp = now().astimezone(TZ).isoformat()
    with db.tx() as c:
        duel = c.execute("SELECT * FROM duels WHERE id = ?", (duel_id,)).fetchone()
        if not duel:
            raise ValueError("Duel topilmadi")
        prog = c.execute(
            "SELECT * FROM duel_progress WHERE duel_id = ? AND uid = ?",
            (duel_id, uid),
        ).fetchone()
        if not prog:
            raise ValueError("Duel ishtirokchisi topilmadi")

        questions = json.loads(duel["questions"])
        total_q = len(questions)
        if prog["finished"] or prog["pos"] > total_q:
            return {
                "status": "finished_user",
                "duel": dict(duel),
                "prog": dict(prog),
                "total_q": total_q,
            }

        if not prog["last_shown_at"]:
            c.execute(
                "UPDATE duel_progress SET last_shown_at = ? WHERE duel_id = ? AND uid = ?",
                (stamp, duel_id, uid),
            )
            prog = c.execute(
                "SELECT * FROM duel_progress WHERE duel_id = ? AND uid = ?",
                (duel_id, uid),
            ).fetchone()

        q = questions[prog["pos"] - 1]
        return {
            "status": "playing",
            "duel": dict(duel),
            "prog": dict(prog),
            "question": q,
            "total_q": total_q,
        }


def submit_answer(db, duel_id: str, uid: int, pos: int, choice: int) -> dict:
    moment = now().astimezone(TZ)
    stamp = moment.isoformat()
    with db.tx() as c:
        duel = c.execute("SELECT * FROM duels WHERE id = ?", (duel_id,)).fetchone()
        if not duel:
            raise ValueError("Duel topilmadi")
        prog = c.execute(
            "SELECT * FROM duel_progress WHERE duel_id = ? AND uid = ?",
            (duel_id, uid),
        ).fetchone()
        if not prog or prog["finished"] or prog["pos"] != pos:
            return {"accepted": False, "reason": "stale"}

        questions = json.loads(duel["questions"])
        if not (1 <= pos <= len(questions)):
            return {"accepted": False, "reason": "bad_pos"}
        q = questions[pos - 1]
        opts = q.get("options") or []
        if not (0 <= choice < len(opts)):
            raise ValueError("Variant noto‘g‘ri")

        shown_dt = _parse_iso(prog["last_shown_at"]) or moment
        elapsed_ms = max(100, int((moment - shown_dt).total_seconds() * 1000))
        ok = int(opts[choice]["id"] == q["correct"])

        c.execute(
            """INSERT OR REPLACE INTO duel_answers(duel, uid, pos, choice, ok, stamp)
               VALUES(?, ?, ?, ?, ?, ?)""",
            (duel_id, uid, pos, choice, ok, stamp),
        )

        next_pos = pos + 1
        is_done = next_pos > len(questions)
        next_stamp = None if is_done else stamp

        c.execute(
            """UPDATE duel_progress
               SET pos = ?,
                   correct_count = correct_count + ?,
                   total_ms = total_ms + ?,
                   last_shown_at = ?,
                   finished = ?
               WHERE duel_id = ? AND uid = ?""",
            (next_pos, ok, elapsed_ms, next_stamp, int(is_done), duel_id, uid),
        )

        progs = c.execute(
            "SELECT * FROM duel_progress WHERE duel_id = ?", (duel_id,)
        ).fetchall()
        p1 = duel["inviter"]
        p2 = duel["invitee"]
        map_p = {row["uid"]: dict(row) for row in progs}

        both_done = (
            p2 is not None
            and p1 in map_p
            and p2 in map_p
            and map_p[p1]["finished"] == 1
            and map_p[p2]["finished"] == 1
        )
        winner_id = None
        if both_done:
            a, b = map_p[p1], map_p[p2]
            if a["correct_count"] > b["correct_count"]:
                winner_id = p1
            elif b["correct_count"] > a["correct_count"]:
                winner_id = p2
            else:
                if a["total_ms"] < b["total_ms"]:
                    winner_id = p1
                elif b["total_ms"] < a["total_ms"]:
                    winner_id = p2
                else:
                    winner_id = 0
            c.execute(
                "UPDATE duels SET state = 'finished', ends = ?, winner = ? WHERE id = ?",
                (stamp, winner_id, duel_id),
            )

        return {
            "accepted": True,
            "ok": bool(ok),
            "elapsed_ms": elapsed_ms,
            "correct_option": q["correct"],
            "explanation": q.get("explanation", ""),
            "user_finished": is_done,
            "both_done": both_done,
            "winner_id": winner_id,
            "duel": dict(duel),
            "progress_map": map_p,
        }


def format_summary(db, duel_id: str) -> str:
    with db.read() as c:
        duel = c.execute("SELECT * FROM duels WHERE id = ?", (duel_id,)).fetchone()
        if not duel:
            return "Duel ma’lumoti topilmadi."
        progs = {
            r["uid"]: dict(r)
            for r in c.execute(
                "SELECT * FROM duel_progress WHERE duel_id = ?", (duel_id,)
            ).fetchall()
        }
        users = {}
        for uid in [duel["inviter"], duel["invitee"]]:
            if uid:
                u = c.execute("SELECT name, username FROM users WHERE uid = ?", (uid,)).fetchone()
                users[uid] = (u["name"] if u and u["name"] else f"ID {uid}")

    q_list = json.loads(duel["questions"])
    cat_name = CATS.get(q_list[0]["category"], q_list[0]["category"]) if q_list else "Duel"
    lvl_name = LEVELS.get(q_list[0]["level"], q_list[0]["level"]) if q_list else ""

    lines = [f"⚔️ 1v1 Duel · {cat_name} / {lvl_name}".strip(" /"), ""]
    for uid in [duel["inviter"], duel["invitee"]]:
        if not uid:
            continue
        pr = progs.get(uid, {})
        sec = (pr.get("total_ms", 0) or 0) / 1000.0
        status_txt = "✅ Tugatdi" if pr.get("finished") else f"⏳ {pr.get('pos', 1)}-savolda"
        lines.append(
            f"• {users.get(uid, str(uid))}: {pr.get('correct_count', 0)} to‘g‘ri · {sec:.1f}s ({status_txt})"
        )

    if duel["state"] == "finished":
        w = duel["winner"]
        if w == 0:
            lines.append("\n🤝 Natija: Durrang! (Ball va vaqt teng)")
        elif w in users:
            lines.append(f"\n🏆 G‘olib: {users[w]}!")
    else:
        lines.append("\nRaqib javoblarini yakunlashi kutilmoqda...")
    return "\n".join(lines)