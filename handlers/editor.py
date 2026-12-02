from uuid import uuid4
from keyboards import go, button as b, view, back
from config import CATS, LEVELS
from services.bank import quick, validate
from services import generator as ai
from handlers.user import question

FIELDS = {
    "topic": "Mavzu",
    "text": "Savol",
    "options": "Variantlar",
    "correct": "To‘g‘ri javob",
    "explanation": "Izoh",
}
TEMPLATE = "Mavzu: Terminal\nSavol: Joriy papka manzilini qaysi buyruq chiqaradi?\nA) ls\nB) pwd\nC) cd\nTo‘g‘ri: B\nIzoh: pwd joriy ish katalogi manzilini chiqaradi."


def template(q):
    if all(k in q for k in FIELDS):
        opt = "\n".join(f"{chr(65+i)}) {x['text']}" for i, x in enumerate(q["options"]))
        key = next(
            (
                chr(65 + i)
                for i, x in enumerate(q["options"])
                if x["id"] == q["correct"]
            ),
            "A",
        )
        return f"Mavzu: {q['topic']}\nSavol: {q['text']}\n{opt}\nTo‘g‘ri: {key}\nIzoh: {q['explanation']}"
    return TEMPLATE.replace(
        "To‘g‘ri:", ("" if q["level"] == "beginner" else "D) date\n") + "To‘g‘ri:"
    )


def new(db, uid, q, step, origin, **extra):
    f = dict(kind="editor", session=uuid4().hex, step=step, q=q, back=origin, **extra)
    return show(db, uid, f)


def show(db, uid, f):
    db.form(uid, f)
    q = f["q"]
    step = f["step"]

    def action(label, cmd, **kwargs):
        return b(label, "ad_editor", cmd=cmd, session=f["session"], **kwargs)

    rows = []
    if step == "quick":
        msg = "Quyidagi shaklni nusxalab to‘ldiring:\n\n" + f.get("raw", template(q))
    elif step == "fix":
        msg = "Qaysi maydonni tuzatasiz?"
        rows = [[action(s, "field", field=k)] for k, s in FIELDS.items()]
    elif step == "correct":
        msg = "To‘g‘ri variantni tanlang."
        rows = [
            [action(chr(65 + i) + " · " + o["text"], "key", key=o["id"])]
            for i, o in enumerate(q["options"])
        ]
    elif step == "preview":
        validate(q)
        text, labels = question(q)
        msg = f"{CATS[q['category']]} · {LEVELS[q['level']]}\n\n{text}"
        if any(len(x) > 1 for x in labels):
            msg += "\n" + "\n".join(labels)
        key = next(i for i, o in enumerate(q["options"]) if o["id"] == q["correct"])
        msg += f"\n\nAdmin uchun · To‘g‘ri: {chr(65+key)} — {q['options'][key]['text']}\nIzoh: {q['explanation']}"
        rows = [[action("✅ Saqlash", "save"), action("✏️ Maydonni tuzatish", "fix")]]
    else:
        msg = FIELDS[step] + " yuboring."
        if step == "options":
            msg += " Har bir variant alohida qatorda."
        if step == "options" and f.get("raw"):
            msg += "\nOldingi matn:\n" + f["raw"]
        if isinstance(q.get(step), str):
            msg += "\nHozirgi qiymat: " + q[step]
    return view(msg, rows + [back(f["back"]), [b("❌ Bekor qilish", "ad_cancel")]])


def progress(db, uid, f):
    for k in FIELDS:
        if k not in f["q"]:
            f["step"] = k
            return show(db, uid, f)
    f["step"] = "preview"
    try:
        return show(db, uid, f)
    except ValueError as e:
        f["step"] = "fix"
        v = show(db, uid, f)
        v.blocks.insert(0, str(e))
        return v


def editor_text(db, uid, f, text):
    q = f["q"]
    step = f["step"]
    if step == "quick":
        f["raw"] = text
        try:
            f["q"] = quick(q, text)
        except ValueError as e:
            v = show(db, uid, f)
            v.blocks.insert(0, str(e))
            return v
    elif step == "options":
        opts = [x.strip() for x in text.splitlines()]
        # Validate variants before replacing an existing answer key.
        candidate = dict(
            q,
            options=[dict(id=chr(65 + i), text=x) for i, x in enumerate(opts)],
            correct="A",
        )
        validate(dict({"topic": "x", "text": "x", "explanation": "x"}, **candidate))
        q["options"] = candidate["options"]
        q.pop("correct", None)
    elif step in ("topic", "text", "explanation"):
        maximum = {"topic": 80, "text": 700, "explanation": 400}[step]
        if not 0 < len(text.strip()) <= maximum:
            raise ValueError(f"{FIELDS[step]}: 1–{maximum} belgi kerak")
        q[step] = text.strip()
    else:
        raise ValueError("Tugmadan foydalaning")
    return progress(db, uid, f)


def editor_click(db, uid, a):
    f = db.form(uid)
    if f.get("session") != a["session"] or f.get("kind") != "editor":
        raise ValueError("Tahrir oynasi eskirgan")
    cmd = a["cmd"]
    if cmd == "save" and f["step"] == "preview":
        q = f["q"]
        if "job" in f:
            ai.decision(db, f["job"], "edit", q, f["expected"])
        else:
            with db.tx() as c:
                db.put(c, q, f.get("version"))
        db.form(uid, {})
        return view(
            "✅ Saqlandi.",
            [
                [
                    b(
                        "➕ Shu yo‘nalishga yana qo‘shish",
                        "ad_begin",
                        cat=q["category"],
                        lvl=q["level"],
                        method="step",
                    )
                ],
                back(f["back"]),
            ],
        )
    if cmd == "key" and f["step"] == "correct":
        f["q"]["correct"] = a["key"]
        return progress(db, uid, f)
    if cmd == "field" and a["field"] in FIELDS:
        f["step"] = a["field"]
    elif cmd == "fix":
        f["step"] = "fix"
    else:
        raise ValueError("Tugma eskirgan")
    return show(db, uid, f)
