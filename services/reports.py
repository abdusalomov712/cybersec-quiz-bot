from config import CATS, now, periods


def board(db, cat="", moment=None):
    return db.rows(
        """WITH totals AS (SELECT a.uid,sum(points) pts FROM answers a JOIN runs r USING(r)
    WHERE week=? AND mode='normal' AND (?='' OR cat=?) GROUP BY a.uid)
    SELECT *,rank() OVER (ORDER BY pts DESC) place FROM totals JOIN users USING(uid) ORDER BY pts DESC,uid""",
        (periods(moment or now())[1], cat, cat),
    )


def profile(db, uid):
    lines = []
    for cat, title in CATS.items():
        done = db.rows(
            "SELECT count(*) n FROM runs WHERE uid=? AND cat=? AND mode='normal' AND state='done'",
            (uid, cat),
        )[0]["n"]
        row = db.rows(
            """SELECT count(*) n,coalesce(sum(ok),0) good,coalesce(sum(points),0) pts FROM answers a
        JOIN runs r USING(r) WHERE a.uid=? AND r.cat=? AND mode='normal'""",
            (uid, cat),
        )[0]
        n, good = row["n"], row["good"]
        lines.append(
            f"{title} · {done} quiz · {good}/{n} · {(100*good/n if n else 0):.0f}% · {row['pts']} ball"
        )
    streak = db.rows(
        """SELECT count(*) n FROM answers JOIN runs USING(r) WHERE answers.uid=? AND mode='normal'
    AND a>(SELECT coalesce(max(a),0) FROM answers JOIN runs USING(r) WHERE answers.uid=? AND mode='normal' AND ok=0)""",
        (uid, uid),
    )[0]["n"]
    rank = next((x for x in board(db) if x["uid"] == uid), {})
    return "\n".join(
        lines
        + [
            f"Haftalik: {rank.get('pts',0)} ball · O‘rin: {rank.get('place','—')} · Seriya: {streak}"
        ]
    )


def report(
    db, q="", uid=0, period="all", mode="normal", outcome="all", unique=False, page=0
):
    day, week = periods(now())
    args = [q, q, uid, uid, mode, {"day": day, "week": week, "all": ""}[period]]
    base = """WITH pool AS (SELECT a.*,i.body,i.v,r.cat,r.lvl,r.mode,
    row_number() OVER(PARTITION BY a.uid ORDER BY a.a DESC) seq
    FROM answers a JOIN items i USING(r,pos) JOIN runs r USING(r)
    WHERE (?='' OR a.q=?) AND (?=0 OR a.uid=?) AND r.mode=? AND a.stamp>=?)
    SELECT * FROM pool WHERE (?=0 OR seq=1) AND (?='all' OR ok=?)"""
    args.extend([int(unique), outcome, int(outcome == "right")])
    return paginate(db, base, args, "a DESC", page)


def paginate(db, sql, args, order, page):
    total = db.rows("SELECT count(*) n FROM (" + sql + ")", args)[0]["n"]
    pages = max(1, (total + 9) // 10)
    page = max(0, min(page, pages - 1))
    rows = db.rows(
        sql + " ORDER BY " + order + " LIMIT 10 OFFSET ?", [*args, page * 10]
    )
    return rows, f"{total} ta · {page+1}/{pages}-sahifa", page, pages


def banklist(db, cat="", lvl="", status="all", search="", page=0):
    return paginate(
        db,
        """SELECT * FROM bank WHERE (?='' OR cat=?) AND (?='' OR lvl=?)
    AND (?='all' OR active=?) AND (instr(lower(title),lower(?))>0 OR instr(lower(id),lower(?))>0)""",
        [cat, cat, lvl, lvl, status, int(status == "active"), search, search],
        "id",
        page,
    )


def students(db, search="", page=0):
    return paginate(
        db,
        "SELECT * FROM users WHERE ?='' OR cast(uid as text)=? OR lower(username)=lower(?)",
        [search, search, search.lstrip("@")],
        "uid",
        page,
    )


def history(db, uid, page=0):
    return paginate(
        db, "SELECT * FROM runs WHERE uid=? AND state='done'", [uid], "r DESC", page
    )


def topics(db, uid, page=0):
    return paginate(
        db,
        """SELECT DISTINCT json_extract(body,'$.topic') topic FROM answers a JOIN items USING(r,pos)
    JOIN runs USING(r) WHERE a.uid=? AND ok=0 AND mode='normal'""",
        [uid],
        "topic",
        page,
    )


def stats(db):
    day, week = periods(now())
    scalar = lambda sql, args=(): next(iter(db.rows(sql, args)[0].values()))
    lines = [f"O‘quvchilar: {scalar('SELECT count(*) FROM users')}"]
    for label, cut in [("Bugun", day), ("Shu hafta", week)]:
        lines.append(
            f"{label} faol: {scalar('SELECT count(DISTINCT uid) FROM answers WHERE stamp>=?',(cut,))}"
        )
    for c, title in CATS.items():
        row = db.rows(
            "SELECT count(*) n,coalesce(sum(state='done'),0) done FROM runs WHERE mode='normal' AND cat=?",
            (c,),
        )[0]
        lines.append(f"{title}: {row['n']} boshlangan · {row['done']} tugagan")
    totals = db.rows(
        "SELECT count(*) n,coalesce(sum(state='done'),0) done FROM runs WHERE mode='normal'"
    )[0]
    lines.append(f"Jami quiz: {totals['n']} boshlangan · {totals['done']} tugagan")
    counts = db.rows(
        "SELECT sum(active) active,count(*)-sum(active) archived FROM bank"
    )[0]
    lines.append(f"Savollar: {counts['active']} faol · {counts['archived']} arxiv")
    problems = db.rows(
        """SELECT q,count(*) total,sum(1-ok) wrong FROM answers JOIN runs USING(r)
    WHERE mode='normal' GROUP BY q HAVING sum(1-ok)>0 ORDER BY wrong DESC,q LIMIT 10"""
    )
    return "\n".join(lines), problems
