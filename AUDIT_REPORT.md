# Audit va bajarilgan ishlar

## Muhim: qamrov holati

Bu arxiv mavjud loyihaga mos ravishda xavfsizlik/barqarorlik tuzatishlari va ayrim yangi servislarni qo‘shadi. Talab qilingan barcha mahsulot funksiyalari hali tugallangan deb da’vo qilinmaydi. Xususan, 500+ sifat nazoratidan o‘tgan yangi savol matnlari, to‘liq ko‘p tilli UI/savol tarjimalari, 1v1 duelning to‘liq Telegram oqimi, PDF/PNG sertifikat, kanal quiz-poll scheduler, streak reminder UI/scheduler, Blitz/timer UI, kiberxavfsizlik mini-senariylari va re-engagement kampaniyasi hali ishlab chiqilishi kerak.

## Ushbu arxivda bajarilgan

1. SQLite WAL va `busy_timeout`; `Store.rows()` read-only SQLite ulanishidan foydalanadi. Eski bazalar uchun idempotent schema migratsiyasi qo‘shildi.
2. Callback tokenlariga 7 kunlik TTL, opportunistik eskirgan token tozalash va 50 000 qatorlik yuqori chegara qo‘shildi.
3. O‘quv yo‘li daraja ochilishi 70% threshold bilan tekshiriladi.
4. Quiz savol tanlovi ko‘rilgan savollarni kuzatadi; yangi savollarni ustuvor tanlaydi.
5. Referal yozuvlari `pending/confirmed` holatiga ajratildi; faqat 10 javobli yakunlangan oddiy quizdan keyin tasdiqlanadi. Tasdiqda inviterga va inviteega xabar, har ikkala tomonga 50 bonus ball ledger yozuvi qo‘shiladi.
6. Turnir `tournament_entries`dan alohida hisoblanadi; foydalanuvchi turnirga qo‘shilgach oddiy quiz ballari turnir hisobiga yoziladi.
7. AI ustozda 60 soniyada 8 so‘rov limit, matn uzunligi/control-character sanitizatsiyasi, learner-data kontekst ajratilishi va `think:false` qo‘shildi. Callback navigatsiyasi tutor rejimini o‘chiradi.
8. `main.py` da rotating file logging, global dispatcher error handler, callback answer xatolarini ushlash qo‘shildi.
9. Kunlik vazifa foydalanuvchi tanlovi asosida yo‘nalish/darajalar bo‘ylab aralash tanlaydi.
10. AI qoralamalarini ommaviy approve/reject qilish servisi va admin tugmalari qo‘shildi.
11. Topic normalization migratsiyasi: har yo‘nalishga 10 ta umumiy mavzu, savol versiyasini oshirgan holda eski bankni yangilaydi. Seed JSON ham moslashtiriladi.
12. Admin statistikasida eng qiyin/oson savollar to‘g‘ri javob foizi va CSV eksport qo‘shildi.
13. `services/advanced.py`: streak freeze, due spaced repetition retrieval, locale preference, duel state service primitives, admin CSV va inactive-user query.

## Hali bajarilmagan / cheklovlar

- Bank hozircha 120 ta sifatli mavjud savoldan iborat. 500+ ga yetkazish uchun har bir savolning faktik to‘g‘riligi va takrorlanmasligi tekshirilgan yangi kontent kerak; avtomatik ko‘paytirib soxta savollar yaratilmadi.
- Topic normalization 120 seed savol va bankdagi versiyalarni o‘zgartiradi; admin report va xatolar bo‘limidagi barcha eski yozuvlar tarixiy snapshot sifatida qoladi.
- Spaced repetition jadvali xatolarni navbatga qo‘yadi va due query bor; foydalanuvchi menyusidagi alohida takrorlash UX hali yo‘q.
- Streak freeze va locale saqlash servis poydevori bor, lekin sozlamalar menyusi va reminder scheduler yo‘q.
- Duel service primitives bor, lekin deep-link handler, parallel timer, tugash/notification UX yo‘q.
- Sertifikat jadvali bor, lekin PDF/PNG render va Telegram document delivery yo‘q.
- Kanal poll/haftalik g‘olib scheduler, Blitz/timer, mini-scenario va re-engagement yuborish oqimlari yo‘q.
- Referral bonus ledger mavjud; mavjud umumiy reyting/profil hisoblariga bonusni qo‘shish UX hali yo‘q.
- Rus/Kirill tarjima katalogi va to‘liq savol tarjimalari yo‘q; faqat locale saqlash servisi qo‘shilgan.

## Tekshiruv

- `python -m compileall -q .` — muvaffaqiyatli.
- `python -m unittest tests.test_channel_admin tests.test_audit_features tests.test_quiz tests.test_navigation tests.test_ai -q` — 34 test muvaffaqiyatli.
- `tests.test_channel_admin` ichidagi daraja tekshiruvi 70% talabiga moslab Beginner oqimiga yangilandi.
- `tests.test_telegram` ushbu build muhitida aiogram kutubxonasi o‘rnatilmaganligi sababli ishga tushirilmadi; tarmoq cheklovi tufayli `pip install -r requirements.txt` ham bajarilmadi. Deploy muhitida requirements o‘rnatilgach Telegram integration testlarini ishga tushiring.
