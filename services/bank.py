import json
import re
from collections import Counter
from config import CATS, LEVELS, ROOT


def norm(s):
    return " ".join(s.casefold().replace("’", "'").replace("‘", "'").split())


def validate(q):
    if not isinstance(q, dict):
        raise ValueError("yozuv: obyekt kerak")
    for key, limit in dict(id=48, topic=80, text=700, explanation=400).items():
        if not isinstance(q.get(key), str) or not 0 < len(q[key].strip()) <= limit:
            raise ValueError(f"{key}: 1–{limit} belgi kerak")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", q["id"]):
        raise ValueError("id: lotin harfi, raqam, - yoki _ kerak")
    for key, choices in [("category", CATS), ("level", LEVELS)]:
        if not isinstance(q.get(key), str) or q[key] not in choices:
            raise ValueError(f"{key}: noma’lum qiymat")
    count = 3 if q["level"] == "beginner" else 4
    opts = q.get("options")
    if not isinstance(opts, list) or len(opts) != count:
        raise ValueError(f"options: {count} ta variant kerak")
    seen, ids = {}, set()
    for i, opt in enumerate(opts):
        letter = chr(65 + i)
        if (
            not isinstance(opt, dict)
            or not isinstance(opt.get("id"), str)
            or not opt["id"].strip()
            or opt["id"] in ids
        ):
            raise ValueError(f"options.{letter}.id: noyob ID kerak")
        val = opt.get("text")
        if not isinstance(val, str) or not 0 < len(val.strip()) <= 220:
            raise ValueError(f"options.{letter}: 1–220 belgi kerak")
        if norm(val) in seen:
            raise ValueError(f"{letter} varianti {seen[norm(val)]} bilan bir xil")
        seen[norm(val)] = letter
        ids.add(opt["id"])
    if not isinstance(q.get("correct"), str) or q["correct"] not in ids:
        raise ValueError("correct: mavjud variantni tanlang")
    return q


def seed_bank():
    rows = json.loads((ROOT / "data/questions.json").read_text("utf-8"))
    for q in rows:
        validate(q)
    if (
        Counter((q["category"], q["level"]) for q in rows)
        != {(c, l): 10 for c in CATS for l in LEVELS}
        or len({q["id"] for q in rows}) != 120
        or len({norm(q["text"]) for q in rows}) != 120
    ):
        raise ValueError("Bank: 12 to‘plam, noyob ID va matnlar talab qilinadi")
    return rows


def quick(q, text):
    fields = {}
    for line in text.strip().splitlines():
        m = re.fullmatch(
            r"(Mavzu:|Savol:|[A-D]\)|To[‘’']g[‘’']ri:|Izoh:)\s*(.+)", line.strip(), re.I
        )
        if not m:
            raise ValueError("Satr shakli xato: " + line[:80])
        k = norm(m[1]).rstrip(":)")
        if k in fields:
            raise ValueError(k + ": takroriy maydon")
        fields[k] = m[2].strip()
    letters = "abc" if q["level"] == "beginner" else "abcd"
    required = {"mavzu", "savol", "to'g'ri", "izoh", *letters}
    extra = fields.keys() - required
    if extra:
        raise ValueError("Ortiqcha maydon: " + ", ".join(sorted(extra)))
    parsed = dict(q)
    for key, target in [("mavzu", "topic"), ("savol", "text"), ("izoh", "explanation")]:
        if key in fields:
            parsed[target] = fields[key]
    if all(l in fields for l in letters):
        parsed["options"] = [dict(id=l.upper(), text=fields[l]) for l in letters]
    if "to'g'ri" in fields:
        parsed["correct"] = fields["to'g'ri"].upper()
    return parsed
