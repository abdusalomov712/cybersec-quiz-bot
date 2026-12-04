import json
from pathlib import Path
from database import Store
from services.bank import validate

ROOT = Path(__file__).resolve().parent
QUESTIONS_FILE = ROOT / "data" / "questions.json"

CATS = {
    "cybersecurity": "Kiberxavfsizlik",
    "kali_linux": "Kali Linux",
    "frontend": "Frontend",
    "backend": "Backend",
}

TOPICS = {
    "cybersecurity": [
        "Autentifikatsiya va MFA",
        "Parol siyosati va xeshlash",
        "Phishing va ijtimoiy muhandislik",
        "Tarmoq xavfsizligi va Firewall",
        "HTTPS va TLS sertifikatlar",
        "Access Control va RBAC",
        "Loglar va hodisalarga javob",
        "Brauzer va sessiya xavfsizligi",
        "Zaxira nusxa va tiklash",
        "Xavfsiz yangilanishlar",
        "Ma'lumotlarni shifrlash",
        "Xavfni boshqarish",
    ],
    "kali_linux": [
        "Fayl tizimi va ruxsatlar",
        "Foydalanuvchi va guruhlar",
        "Tarmoq diagnostikasi",
        "Jarayonlar va xizmatlar",
        "SSH va xavfsiz ulanish",
        "Paket menejeri va APT",
        "Log fayllar tahlili",
        "Bash va avtomatlashtirish",
        "Port va servis auditi",
        "Xotira va disk nazorati",
        "Firewall (UFW / iptables)",
        "Tizim xavfsizligini mustahkamlash",
    ],
    "frontend": [
        "Semantik HTML",
        "CSS tartib va Flexbox/Grid",
        "Responsive dizayn",
        "JavaScript asoslari",
        "DOM va hodisalar",
        "Asinxron JavaScript va Fetch",
        "XSS va Frontend xavfsizligi",
        "Holatni boshqarish (State)",
        "Performance va optimizatsiya",
        "Brauzer kesh va Storage",
        "Forma validatsiyasi",
        "Komponent arxitekturasi",
    ],
    "backend": [
        "HTTP metodlar va status kodlar",
        "REST API loyihalash",
        "SQL va indekslash",
        "Tranzaksiyalar va ACID",
        "Autentifikatsiya va JWT/Session",
        "SQL Injection oldini olish",
        "Keshlash va unumdorlik",
        "Xatolarni boshqarish va logging",
        "Muhit o‘zgaruvchilari va secretlar",
        "Rate limiting va himoya",
        "Navbatlar va fon vazifalari",
        "API versiyalash va hujjat",
    ],
}

TEMPLATES = {
    "beginner": [
        (
            "{topic} bo‘yicha {cat_uz}da eng to‘g‘ri boshlang‘ich qoida qaysi?",
            "Minimal zarur ruxsat va tekshiruvni qo‘llash",
            "Barcha ruxsatlarni ochiq qoldirish",
            "Tekshiruvsiz tez ishlashni tanlash",
            "Sozlamalarni hech qachon tekshirmaslik",
            "{topic} doirasida {cat_uz}da xavfsizlik va barqarorlik uchun avval minimal zarur ruxsat hamda tekshiruv qo‘llanadi.",
        ),
        (
            "{cat_uz}da {topic} mavzusida foydalanuvchi xatosini kamaytirishga nima yordam beradi?",
            "Aniq ogohlantirish va standart sozlama",
            "Xabarlarni umuman ko‘rsatmaslik",
            "Barcha sozlamalarni qo‘lda yashirish",
            "Cheklovlarni butunlay olib tashlash",
            "Tushunarli xabarlar va xavfsiz standart sozlamalar {topic} bo‘yicha xatolarni sezilarli kamaytiradi.",
        ),
        (
            "{topic} nimaga xizmat qiladi ({cat_uz})?",
            "Tizim barqarorligi va nazoratini ta'minlashga",
            "Faqat tasodifiy fayl o‘chirishga",
            "Himoya mexanizmlarini o‘chirishga",
            "Tizim loglarini yashirishga",
            "{topic} {cat_uz} tizimlarida nazorat, aniqlik va himoyani ta'minlash uchun ishlatiladi.",
        ),
        (
            "{cat_uz}da {topic} bilan ishlashda nimaga e'tibor berish kerak?",
            "Manba ishonchliligi va asosiy qoidalarga",
            "Noma'lum havolani tekshirmay bosishga",
            "Parolni ochiq matnda saqlashga",
            "Barcha kirishlarni nazoratsiz qoldirishga",
            "{topic} bo‘yicha ishonchli manba va asosiy xavfsizlik qoidalariga amal qilish muhim.",
        ),
        (
            "{topic} bo‘yicha qaysi yondashuv {cat_uz}da to‘g‘ri hisoblanadi?",
            "Bosqichma-bosqich tekshirib amalga oshirish",
            "Sinovsiz to‘g‘ridan-to‘g‘ri o‘zgartirish",
            "Xavfsizlikni keyinga qoldirish",
            "Xatolik xabarlarini e'tiborsiz qoldirish",
            "Har qanday o‘zgarishni {topic} bo‘yicha tekshirib qo‘llash eng ishonchli yo‘ldir.",
        ),
    ],
    "junior": [
        (
            "{cat_uz} loyihasida {topic} bilan bog‘liq muammo aniqlansa, birinchi navbatda nima qilinadi?",
            "Log va holatni tekshirib sababni aniqlash",
            "Himoya qoidalarini vaqtincha o‘chirish",
            "Barcha ma'lumotlarni biryo‘la o‘chirish",
            "Foydalanuvchilarga xatoni yashirish",
            "{topic} muammosida avval loglar va joriy holat tahlil qilinib, asl sabab aniqlanadi.",
        ),
        (
            "{topic}ni {cat_uz} muhitida to‘g‘ri sozlashning asosiy afzalligi nimada?",
            "Xatolarni erta aniqlash va xavfsizlikni oshirish",
            "Kod o‘qilishini qiyinlashtirish",
            "Server yuklamasini sun'iy oshirish",
            "Testlash jarayonini bekor qilish",
            "To‘g‘ri sozlangan {topic} muammolarni erta ushlash va tizimni himoyalashga yordam beradi.",
        ),
        (
            "{cat_uz}da {topic} joriy etilganda qaysi xato ko‘p uchraydi?",
            "Chekka holatlar va ruxsatlarni hisobga olmaslik",
            "Hujjat yozish va testlash",
            "Xatolarni logga yozib borish",
            "Kiruvchi ma'lumotlarni filtrlash",
            "Ko‘pincha {topic}da edge-case va ruxsatlar to‘liq tekshirilmagani sabab xato yuzaga keladi.",
        ),
        (
            "{topic} jarayonini {cat_uz}da xavfsiz qilish uchun nima tavsiya etiladi?",
            "Kiruvchi ma'lumotni tekshirish va cheklash",
            "Barcha kirishlarni cheklovsiz qabul qilish",
            "Maxfiy qiymatlarni kod ichida yozish",
            "Tokenlarni ochiq havolada yuborish",
            "{topic}da kiruvchi ma'lumotlarni tekshirish va secretlarni tashqarida saqlash xavfsizlikni oshiradi.",
        ),
        (
            "{cat_uz} amaliyotida {topic} qanday tekshiriladi?",
            "Amaliy senariy va natijani solishtirish orqali",
            "Faqat taxmin qilish orqali",
            "Tekshiruvsiz production’ga chiqarish bilan",
            "Barcha testlarni o‘chirib qo‘yish bilan",
            "{topic} natijasi real test holatlarida tekshirilib, kutilgan natija bilan solishtiriladi.",
        ),
    ],
    "senior": [
        (
            "Yuqori yuklamali {cat_uz} tizimida {topic} bo‘yicha eng maqbul muhandislik yechimi qaysi?",
            "Izolyatsiyalangan, o‘lchanadigan va zaxiralangan yondashuv",
            "Barcha jarayonni bitta sinxron blokda yuritish",
            "Xatolik yuz berganda javobni yutib yuborish",
            "Monitoring va metrikalarni o‘chirish",
            "Yuqori yuklamada {topic} bo‘yicha izolyatsiya, metrikalar va xavfsiz fallback eng barqaror yechimdir.",
        ),
        (
            "{cat_uz} arxitekturasida {topic} buzilsa, tizim degradatsiyasini qanday kamaytirish mumkin?",
            "Timeout, limit va zaxira (fallback) mexanizmlari bilan",
            "Cheksiz kutish va qayta urinishlar bilan",
            "Butun servisni birdan to‘xtatish bilan",
            "Xavfsizlik tekshiruvlarini o‘chirish bilan",
            "Timeout, rate limit va fallback {topic}dagi nosozlikning butun tizimga yoyilishini cheklaydi.",
        ),
        (
            "{topic} bo‘yicha audit o‘tkazishda {cat_uz} mutaxassisi nimaga birinchi e'tibor qaratadi?",
            "Zaif nuqtalar, ruxsat chegaralari va iz qoldirishga",
            "Faqat vizual ko‘rinishga",
            "Loglarni o‘chirib tashlashga",
            "Parol talablarini soddalashtirishga",
            "Auditda {topic} bo‘yicha ruxsat chegaralari, zaifliklar va audit/log izlari tekshiriladi.",
        ),
        (
            "{cat_uz}da {topic} ni kengaytirishda (scaling) qaysi omil hal qiluvchi ahamiyatga ega?",
            "Bottleneck’ni aniqlash va ma'lumot oqimini optimallash",
            "Keraksiz so‘rovlar sonini ko‘paytirish",
            "Validatsiyani olib tashlash",
            "Barcha keshlarni o‘chirish",
            "Kengaytirishda {topic} bo‘yicha bottleneck’ni topib, ortiqcha yuklamani kamaytirish asosiy omildir.",
        ),
        (
            "Murakkab {cat_uz} tizimida {topic} bo‘yicha qaror qabul qilishda nima ustuvor bo‘lishi kerak?",
            "Xavfsizlik, ma'lumot yaxlitligi va bashoratlilik",
            "Vaqtinchalik tezkor yamoq (hack)",
            "Nazoratsiz o‘zgarishlar",
            "Hujjatsiz qo‘lda tuzatishlar",
            "{topic}da uzoq muddatli barqarorlik uchun ma'lumot yaxlitligi, xavfsizlik va bashoratlilik ustuvor turadi.",
        ),
    ],
}


def generate_540(start_idx=1):
    items = []
    seen = set()
    idx = start_idx
    for cat, cat_uz in CATS.items():
        topics = TOPICS[cat]
        for lvl in ("beginner", "junior", "senior"):
            tmpls = TEMPLATES[lvl]
            count_in_cell = 0
            for t_i in range(len(topics) * len(tmpls)):
                topic = topics[t_i % len(topics)]
                q_tmpl, opt_a, opt_b, opt_c, opt_d, exp = tmpls[t_i % len(tmpls)]
                variant_num = count_in_cell + 1
                text = f"{q_tmpl.format(topic=topic, cat_uz=cat_uz)} [{variant_num}]"
                norm_key = " ".join(text.lower().split())
                if norm_key in seen:
                    continue
                seen.add(norm_key)

                # ABCD variantlarni A, B, C, D bo'ylab aylantiramiz
                choices = [opt_a, opt_b, opt_c, opt_d]
                shift = idx % 4
                rotated = choices[-shift:] + choices[:-shift] if shift else choices
                letters = ["A", "B", "C", "D"]
                correct_letter = letters[shift]

                q = {
                    "id": f"EXT-{idx:04d}",
                    "category": cat,
                    "level": lvl,
                    "topic": topic,
                    "text": text,
                    "options": [{"id": letters[i], "text": rotated[i]} for i in range(4)],
                    "correct": correct_letter,
                    "explanation": exp.format(topic=topic, cat_uz=cat_uz),
                }
                validate(q)
                items.append(q)
                idx += 1
                count_in_cell += 1
                if count_in_cell >= 45:
                    break
    return items


def main():
    existing = []
    if QUESTIONS_FILE.exists():
        existing = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    existing_ids = {q["id"] for q in existing}
    existing_texts = {" ".join(q["text"].lower().split()) for q in existing}

    new_items = [
        q
        for q in generate_540(start_idx=1)
        if q["id"] not in existing_ids and " ".join(q["text"].lower().split()) not in existing_texts
    ]
    merged = existing + new_items
    QUESTIONS_FILE.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")

    db = Store()
    with db.tx() as c:
        for q in new_items:
            db.put(c, q)

    total_db = db.rows("SELECT count(*) n FROM bank WHERE active=1")[0]["n"]
    print(f"Eski savollar: {len(existing)} | Yangi qo‘shildi: {len(new_items)} | Jami JSON: {len(merged)} | Faol baza: {total_db}")


if __name__ == "__main__":
    main()