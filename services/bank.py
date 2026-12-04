import json, re
from collections import Counter
from config import CATS, LEVELS, ROOT

def norm(s):
    return " ".join(s.casefold().replace('’', ''').replace('‘', ''').split())

def validate(q):
    if not isinstance(q, dict): raise ValueError("yozuv: obyekt kerak")
    for k, lim in dict(id=48, topic=80, text=700, explanation=400).items():
        if not isinstance(q.get(k), str) or not 0 < len(q[k].strip()) <= lim: raise ValueError(f"{k}: 1-{lim} belgi kerak")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", q["id"]): raise ValueError("id: lotin harfi, raqam, - yoki _ kerak")
    for k, ch in [("category", CATS), ("level", LEVELS)]:
        if not isinstance(q.get(k), str) or q[k] not in ch: raise ValueError(f"{k}: nomalum qiymat")
    opts = q.get("options")
    if not isinstance(opts, list) or len(opts) != 4: raise ValueError("options: 4 ta variant kerak")
    seen, ids = {}, set()
    for i, opt in enumerate(opts):
        lt = chr(65 + i)
        if not isinstance(opt, dict) or not isinstance(opt.get("id"), str) or not opt["id"].strip() or opt["id"] in ids: raise ValueError(f"options.{lt}.id: noyob ID kerak")
        val = opt.get("text")
        if not isinstance(val, str) or not 0 < len(val.strip()) <= 220: raise ValueError(f"options.{lt}: 1-220 belgi kerak")
        if norm(val) in seen: raise ValueError(f"{lt} varianti {seen[norm(val)]} bilan bir xil")
        seen[norm(val)] = lt; ids.add(opt["id"])
    if not isinstance(q.get("correct"), str) or q["correct"] not in ids: raise ValueError("correct: mavjud variantni tanlang")
    return q

def seed_bank():
    rows = json.loads((ROOT / "data/questions.json").read_text("utf-8"))
    for q in rows: validate(q)
    counts = Counter((q["category"], q["level"]) for q in rows)
    if any(counts[(cat, lvl)] < 10 for cat in CATS for lvl in LEVELS) or len({q["id"] for q in rows}) != len(rows) or len({norm(q["text"]) for q in rows}) != len(rows):
        raise ValueError("Bank" + c + " har toplamlarda kamida 10 ta savol, noyob ID va matnlar kerak")
    return rows

def quick(q, text):
    fields = {}
    keys = ["mavzu", "savol", "a)", "b)", "c)", "d)", "togri", "izoh"]
    for line in text.strip().splitlines():
        ln = line.strip()
        low = norm(ln)
        hit = next((k for k in keys if low.startswith(k + c)), None)
        if not hit:
            raise ValueError("Satr shakli xato" + c + " " + ln[:80])
        val = ln[len(hit) + 1:].strip()
        if not val:
            raise ValueError("Bosh qiymat" + c + " " + hit)
        k = hit.rstrip(")")
        if k in fields:
            raise ValueError(k + c + " takroriy maydon")
        fields[k] = val
    letters = "abcd"
    parsed = dict(q)
    for key, target in [("mavzu", "topic"), ("savol", "text"), ("izoh", "explanation")]:
        if key in fields: parsed[target] = fields[key]
    if all(l in fields for l in letters): parsed["options"] = [dict(id=l.upper(), text=fields[l]) for l in letters]
    if "togri" in fields: parsed["correct"] = fields["togri"].upper()
    return parsed
