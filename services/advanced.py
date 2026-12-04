"""Reusable service primitives for optional gamification and admin workflows.

Telegram presentation is intentionally kept in handlers; all state mutations are transactional.
"""
import csv, io, json, secrets
from datetime import timedelta
from config import now, periods
from database import dump


def freeze_streak(db, uid):
    """Consume one freeze to bridge yesterday when today is still uncompleted."""
    day=now().date(); yesterday=(day-timedelta(days=1)).isoformat()
    if db.rows("SELECT 1 FROM daily WHERE uid=? AND day=?",(uid,day.isoformat())): return False
    with db.tx() as c:
        c.execute("INSERT OR IGNORE INTO user_prefs(uid) VALUES(?)",(uid,))
        row=c.execute("SELECT freeze_count FROM user_prefs WHERE uid=?",(uid,)).fetchone()
        if not row or row['freeze_count']<=0: return False
        # Freeze is only valid if a completed day exists yesterday.
        if not c.execute("SELECT 1 FROM daily d JOIN runs r ON r.r=d.run WHERE d.uid=? AND d.day=? AND r.state='done'",(uid,yesterday)).fetchone(): return False
        c.execute("UPDATE user_prefs SET freeze_count=freeze_count-1 WHERE uid=?",(uid,))
        c.execute("INSERT OR IGNORE INTO streak_freezes(uid,day) VALUES(?,?)",(uid,day.isoformat()))
        return True


def due_reviews(db, uid, limit=10):
    return db.rows("SELECT s.q,s.due,s.interval,v.body FROM spaced_repetition s JOIN bank b ON b.id=s.q JOIN versions v ON v.id=b.id AND v.v=b.v WHERE s.uid=? AND s.due<=? ORDER BY s.due LIMIT ?",(uid,now().date().isoformat(),limit))


def set_language(db, uid, language):
    if language not in ('uz-Latn','uz-Cyrl','ru'): raise ValueError('Unsupported locale')
    db.write("INSERT INTO user_prefs(uid,language) VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET language=excluded.language",(uid,language))


def create_duel(db, inviter, questions, ttl_minutes=30):
    if not 1<=len(questions)<=10: raise ValueError('Duel requires 1–10 questions')
    key=secrets.token_urlsafe(8); end=now()+timedelta(minutes=ttl_minutes)
    db.write("INSERT INTO duels(id,inviter,questions,state,created,ends) VALUES(?,?,?,'open',?,?)",(key,inviter,dump(questions),now().isoformat(),end.isoformat()))
    return key


def join_duel(db, key, invitee):
    with db.tx() as c:
        row=c.execute("SELECT * FROM duels WHERE id=?",(key,)).fetchone()
        if not row or row['state']!='open' or row['inviter']==invitee or row['ends']<now().isoformat(): raise ValueError('Duel link is invalid or expired')
        c.execute("UPDATE duels SET invitee=?,state='active' WHERE id=? AND state='open'",(invitee,key))
        return json.loads(row['questions'])


def duel_answer(db,key,uid,pos,choice,correct):
    with db.tx() as c:
        duel=c.execute("SELECT * FROM duels WHERE id=? AND state='active'",(key,)).fetchone()
        if not duel or uid not in (duel['inviter'],duel['invitee']): raise ValueError('Duel not available to this user')
        if not 0<=pos<len(json.loads(duel['questions'])): raise ValueError('Invalid question')
        c.execute("INSERT OR IGNORE INTO duel_answers VALUES(?,?,?,?,?,?)",(key,uid,pos,choice,int(choice==correct),now().isoformat()))
        return c.execute("SELECT coalesce(sum(ok),0) n FROM duel_answers WHERE duel=? AND uid=?",(key,uid)).fetchone()['n']


def duel_result(db,key):
    rows=db.rows("SELECT uid,sum(ok) score,count(*) answered FROM duel_answers WHERE duel=? GROUP BY uid ORDER BY score DESC,uid",(key,))
    return rows


def admin_question_csv(db):
    rows=db.rows("SELECT b.id,b.cat,b.lvl,b.topic,b.title,b.v,coalesce(sum(a.ok),0) correct,count(a.a) attempts FROM bank b LEFT JOIN answers a ON a.q=b.id GROUP BY b.id ORDER BY b.cat,b.lvl,b.id")
    out=io.StringIO(); w=csv.DictWriter(out,fieldnames=list(rows[0]) if rows else ['id','cat','lvl','topic','title','v','correct','attempts']); w.writeheader(); w.writerows(rows)
    return out.getvalue()


def inactive_users(db, days=30):
    cutoff=(now()-timedelta(days=days)).isoformat()
    return db.rows("SELECT u.uid,u.name,u.username,max(a.stamp) last_seen FROM users u LEFT JOIN answers a ON a.uid=u.uid GROUP BY u.uid HAVING last_seen IS NULL OR last_seen<?",(cutoff,))
