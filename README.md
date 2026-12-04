# Cybersecurit Quiz

O‘zbek tilidagi Telegram quiz boti. To‘rtta yo‘nalish, uchta daraja va 120 ta tahrirlanadigan savol (500+ bank kengaytmasi keyingi kontent bosqichida) bor. Dastur Python 3.11+, aiogram 3 va SQLite bilan ishlaydi. ZIP ichidagi baza boshlang‘ich savollar bilan tayyorlangan.

## Windows CMD orqali ishga tushirish

Arxivni oching. **Cybersecurit-Quiz** papkasini (ichida main.py bor) Explorer’da oching, manzil qatoriga **cmd** yozib Enter bosing. Python 3.11 yoki yangiroq o‘rnatilgan bo‘lishi kerak.

~~~bat
py -3 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
copy .env.example .env
~~~

Birinchi tekshiruvlar uchun bot tokeni ham, Ollama ham talab qilinmaydi.

~~~bat
python main.py check
python main.py init
python -m unittest discover -v
~~~

**check** JSON bankining tarkibi va 12 × 10 taqsimotini tekshiradi. **init** kerakli jadvallarni hamda yetishmayotgan boshlang‘ich savollarni yaratadi. Qayta ishga tushirilganda mavjud ID, tahrir, arxiv holati va o‘quvchi natijalari saqlanadi. Testlar vaqtinchalik alohida bazalarda bajariladi.

~~~bat
notepad .env
~~~

BotFather bergan tokenni BOT_TOKEN qatoriga, adminlarning raqamli Telegram foydalanuvchi ID’larini ADMIN_IDS qatoriga yozing. Quyidagi ID’lar misol. .env.example dagi qolgan sozlamalarni ehtiyojingizga qarab to‘ldiring. Windows uchun vaqt zonasi ma’lumotlari requirements.txt orqali o‘rnatiladi.

~~~dotenv
BOT_TOKEN=
ADMIN_IDS=123456789,987654321
DB_PATH=data/quiz.db
~~~

~~~bat
python main.py run
~~~

Birinchi ishga tushishda baza avtomatik tayyorlanadi. Bitta token uchun bitta polling jarayonini ishlating. To‘xtatish uchun Ctrl+C bosing. .env ni o‘zgartirgach botni qayta ishga tushiring.

## Yangi funksiyalar (2026-12)

Ushbu versiyada mavjud savollar banki, quiz urinishlari va natijalarini o‘chirmaydigan SQLite kengaytmalari qo‘shildi. `Store()` ishga tushganda yangi jadvallar avtomatik yaratiladi.

- **Kunlik vazifa va Streak:** har kuni foydalanuvchining so‘nggi tanlovi va ochilgan darajasiga mos, yo‘nalishlar bo‘ylab aralash 10 savolli quiz. Kun faqat quiz tugatilgandan keyin seriyaga qo‘shiladi.
- **Medallar:** birinchi quiz, 10 quiz, 100 javob, 80% aniqlik, 7 kunlik seriya va 3 ta taklif uchun yutuqlar.
- **Kengaytirilgan statistika:** javoblar aniqligi, ball, tugallangan quizlar va ko‘p xato qilinayotgan mavzular.
- **O‘quv yo‘li:** Beginner → Junior → Senior. Keyingi daraja faqat oldingi darajadagi quizlardan kamida bittasi 70% yoki undan yuqori natija bilan yakunlangach ochiladi.
- **AI ustoz:** foydalanuvchi savollariga mahalliy Ollama modeli orqali o‘zbekcha tushuntirish. Faqat ta’limiy va himoyaviy mavzular bo‘yicha.
- **Haftalik turnir:** haftalik ballar asosida Top-10 jadvali; mavjud reyting ballaridan foydalanadi.
- **Referal:** `/start ref_<Telegram_ID>` havolasi orqali takliflarni hisoblash; taklif etilgan foydalanuvchi kamida bitta 10 savolli oddiy quizni tugatgandan keyingina tasdiqlanadi; pending takliflar mukofot hisobiga kirmaydi.
- **Admin Dashboard:** jami o‘quvchilar, bugungi faollik, quizlar, referallar, medallar va savollar banki ko‘rsatkichlari.

AI ustoz uchun `.env` dagi `OLLAMA_BASE_URL` va `OLLAMA_MODEL` sozlamalari to‘g‘ri bo‘lishi, Ollama serveri ishlashi kerak. Referal link har bir foydalanuvchiga bot username orqali avtomatik tuziladi. Kunlik vazifa, turnir va referal uchun alohida tashqi servis talab qilinmaydi.

## O‘quvchi uchun

1. Botga shaxsiy chatda /start yoki salom yozing. Yo‘nalish va darajani bosing. Har yo‘nalish o‘zining oxirgi tanlovini eslab qoladi.
2. Har javobdan keyin to‘g‘ri variant, izoh va ball chiqadi. Bosh menyuga o‘tsangiz, **Davom etish** aynan joriy savol yoki javob ekranini tiklaydi.
3. Yakunda 1–5 va 6–10 savollarning shaxsiy tahlilini ko‘ring. Asl natijani **Profilim → Natijalarim** orqali oching. Natijadagi mashq faqat o‘sha urinishdagi xatolardan tuziladi. **Profilim → Xatolarim** turli quizlardagi xato savollarni tanlangan mavzu bo‘yicha qaytaradi.
4. Bir savolga haftadagi birinchi oddiy javob to‘g‘ri bo‘lsa +10 ball. Birinchi javob xato bo‘lsa, hafta davomida shu savoldan ball olinmaydi. Mashqdan ball berilmaydi. Hafta Toshkent vaqti bilan dushanba 00:00 da boshlanadi. Reyting teng ballda teng o‘rin beradi. Profil aniqligi barcha oddiy javoblarni hisoblaydi, shu jumladan tugallanmagan urinishdagilarni.

## Admin boshqaruvi

Shaxsiy chatda **/admin** yozing. Ham matn, ham fayl, ham tugma adminning raqamli ID’si orqali tekshiriladi. **/cancel** faol kiritish jarayonini yopadi.

- **Savol qo‘shish** ikki usulda ishlaydi. Bosqichma-bosqich variantda javoblarni alohida qatorlarda yuboring. Tez usulda ko‘rsatilgan namunani to‘ldiring. Saqlashdan oldin kalit, izoh va ko‘rinishni tekshiring.
- **Savollar banki** savolni ID yoki matndan topadi. Savol kartasidan tahrirlash, arxivlash yoki javoblarni ochish mumkin. Har tahrir yangi versiya yaratadi. Ishlanayotgan quizda avvalgi versiya qoladi.
- **Javoblarni ko‘rish** oxirgi javoblar lentasini ochadi. Savol kartasidagi **Shu savolga javoblar → O‘quvchilar** tanlangan davr va rejimdagi har bir odamning oxirgi javobini ko‘rsatadi. **Barcha urinishlar** qayta javoblarni ham chiqaradi. Natija filtri oxirgi javob aniqlangandan keyin qo‘llanadi.
- Javob kartasida javob berilgan paytdagi ism, @username, ID, savol versiyasi, variantlar tartibi, tanlov, kalit, izoh, vaqt va ball bor. Profil kartasi hozirgi Telegram ismini ishlatadi. **O‘quvchilar** bo‘limida ID yoki @username bo‘yicha qidiring.
- **Bildirishnomalar** har admin uchun alohida. Dastlab o‘chiq. Xabarlar saqlangan javoblardan alohida ishchi orqali jo‘natiladi. Yetkazish xatosida javob hisobotda qoladi.
- **JSON import** bo‘limida namuna faylini yuklab oling. JSON massividagi har bir obyekt id, category, level, topic, text, options, correct, explanation maydonlariga ega. Har variantda id va text bo‘ladi. correct variant ID’siga teng. ID yoki savol matni takrorlansa o‘tkazib yuboriladi. Bironta xato yozuv bo‘lsa butun import to‘xtaydi. Toza import tasdiqdan keyin bajariladi.
- **Xabar yuborish** matn va qabul qiluvchilar sonini ko‘rsatadi. Tasdiqlangach shaxsiy chatlarga yuboriladi. To‘silgan foydalanuvchilar yetkazilmaganlar soniga kiradi.
- **Statistika** kunlik va haftalik faol o‘quvchilar, boshlangan/tugagan oddiy quizlar hamda eng ko‘p xato qilingan savollarni chiqaradi.

## Kanal va ixtiyoriy obuna

Botni kanal administratori qiling va post yuborish huquqini bering. So‘ng .env ni sozlang. CHANNEL_ID uchun kanalning haqiqiy raqamli ID’si yoki ommaviy @username ishlatiladi. Ommaviy kanal uchun CHANNEL_USERNAME yozilsa, qo‘shilish havolasi avtomatik tuziladi. Yopiq kanal uchun CHANNEL_JOIN_URL ga taklif havolasini yozing.

~~~dotenv
CHANNEL_ID=@kanalingiz
CHANNEL_USERNAME=kanalingiz
CHANNEL_JOIN_URL=
REQUIRE_SUBSCRIPTION=false
~~~

**Kanalga chiqarish → yo‘nalish → savol** orqali namunani ko‘ring, so‘ng tasdiqlang. Post tugmasi botdagi o‘sha yo‘nalish darajalarini ochadi. Majburiy a’zolik uchun REQUIRE_SUBSCRIPTION=true qiling. Bot administrator huquqi bilan a’zolikni tekshiradi. A’zo bo‘lgach **Tekshirish** tugmasi avval tanlangan quizni ochadi.

## Mahalliy Ollama va kunlik qoralamalar

Ollama’ni o‘rnating. Windows’da Ollama ilovasini oching. Modelni tayyorlash va mahalliy ro‘yxatni ko‘rish uchun CMD’da bajaring:

~~~bat
ollama pull qwen3:8b
ollama list
~~~

Agar xizmat ilova orqali hali ishlamayotgan bo‘lsa, alohida CMD oynasida ishga tushiring:

~~~bat
ollama serve
~~~

~~~dotenv
AI_ENABLED=true
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen3:8b
AI_GENERATION_TIME=07:00
~~~

Bot jarayoni ishlayotganida rejalashtiruvchi Toshkent vaqti bilan har kuni belgilangan vaqtdan boshlab o‘sha kunning 12 to‘plamini tekshiradi. Bot kechroq ishga tushsa ham bugungi tugallanmagan ishni oladi. Modelga faqat yo‘nalish, daraja, mavzular va savol shakli beriladi. Har to‘plam uchun uchtagacha urinish mavjud. Xizmat uzilishi oddiy quizni to‘xtatmaydi.

**/admin → AI savollar** orqali bugungi holatni ko‘ring. **Yangi savollar yaratish** tugallanmagan to‘plamlarni ishga tushiradi. Qoralamani ochib tahrirlash, rad etish, qayta yaratish yoki tasdiqlash mumkin. Beginner uchun uzunlik va jumla tekshiruvi bor. Mazmun, daraja va javob kalitini admin tekshirib tasdiqlaydi. Aniq takror rad etiladi, matn jihatdan yaqin savol belgilanadi. Faqat tasdiqlangan qoralama faol bankka kiradi.

## Fayllar va tekshirish

- main.py — Telegram xabar va callback qabul qilish, polling va fon vazifalari.
- config.py va database.py — sozlamalar, jadvallar, JSON import va savol versiyalari.
- handlers/ — o‘quvchi, admin va savol muharriri ekranlari.
- services/ — quiz tranzaksiyalari, hisobotlar, generator va admin ma’lumotlari.
- data/questions.json — boshlang‘ich 120 savol. data/questions_sample.json — import namunasi. Mavjud savolni yangilash uchun admin tahriridan foydalaning.
- data/quiz.db — foydalanuvchi yozuvlarisiz tayyorlangan boshlang‘ich baza. Ishlayotgan nusxada shaxsiy natijalar ham shu yerda saqlanadi. Zaxira olishda jarayonni to‘xtatib baza faylidan nusxa oling. .env ni yoki ishlatilgan bazani ochiq tarqatmang.
- tests/ — vaqtinchalik SQLite bazalari, test Telegram sessiyasi va test AI modeli bilan avtomatik tekshiruvlar.

Jonli o‘rnatishda Telegram mobil/desktop ko‘rinishi, kanalga post, haqiqiy a’zolik, admin bildirishnomasi va tanlangan Ollama modeli yaratgan savol sifatini alohida sinang. Kanalga jo‘natish tasdig‘i tarmoqda yo‘qolsa, yangi postni tasdiqlashdan oldin kanaldagi oxirgi xabarni tekshiring.

Texnik manbalar: [aiogram Dispatcher](https://docs.aiogram.dev/en/latest/dispatcher/dispatcher.html), [Telegram Bot API](https://core.telegram.org/bots/api), [Ollama Generate API](https://docs.ollama.com/api/generate).


### Admin menyusidan majburiy kanalni sozlash

Botni kanalda administrator qiling. Shaxsiy chatda **/admin → 📢 Majburiy obuna → ➕ Kanal qo‘shish** orqali ommaviy kanalning @username manzilini yoki yopiq kanalning -100 bilan boshlanuvchi ID raqamini yuboring. Yopiq kanal uchun zarur bo‘lsa botga taklif havolasi yaratish ruxsatini bering. Kanal nomini tekshirib **✅ Yoqish** tugmasini bosing. Shu oynadan kanalni almashtirish yoki tekshiruvni o‘chirish mumkin. Tanlov SQLite bazasida saqlanadi va darhol kuchga kiradi. Post chiqarish kanali alohida CHANNEL_ID sozlamasidan foydalanadi.

**Avvalgi versiyadan yangilash**: botni Ctrl+C bilan to‘xtating. ZIP’ni boshqa papkaga oching. Eski .env va ishlatilgan bazani (odatda data/quiz.db) yangi papkaga nusxalang. Yangi nusxani ishga tushirganda qo‘shimcha jadval avtomatik yaratiladi. Eski papkani zaxira sifatida saqlang.


## Xavfsizlik va migratsiya (audit yangilanishi)

- SQLite WAL, `busy_timeout`, read-only SELECT ulanishlari, tugma tokenlarining 7 kunlik TTL va eski tokenlarni opportunistik tozalash yoqilgan. Eski SQLite bazasi ishga tushganda ustun/jadvallar idempotent migratsiya qilinadi.
- AI ustoz har 60 soniyada 8 so‘rov bilan cheklanadi; o‘quvchi matni alohida ishonchsiz ma'lumot sifatida chegaralanadi, boshqaruv belgilaridan tozalanadi va 1000 belgigacha qisqartiriladi. `qwen3` chaqiruvida `think:false`. Har qanday menyu callback’i tutor rejimini o‘chiradi; AI ustoz tugmasi qayta yoqadi.
- Referral yozuvi dastlab `pending`; kamida 10 ta javobli oddiy quiz tugagach `confirmed` bo‘ladi. Faqat tasdiqlangan takliflar medal hisobiga kiradi.
- Turnir jadvali `tournament_entries`dan olinadi; haftalik reyting bilan aralashtirilmaydi.
- `spaced_repetition`, `duels`, `certificates`, `user_prefs`, `daily_reminders`, `streak_freezes`, `bonus_points` va `tutor_limits` jadvallari qo‘shimcha funksiyalar uchun migratsiyada yaratiladi. `services/advanced.py` da freeze, due review, locale preference, duel state va CSV export servis poydevorlari mavjud; to‘liq Telegram UX/scheduler integratsiyasi hali alohida sozlanishi kerak.

> Eslatma: til tanlash (UZ-Lotin/UZ-Kirill/RU), duelning to‘liq taklif/javob oqimi, PDF/PNG sertifikat renderi, Telegram quiz-poll scheduler, Blitz/timer UI, interaktiv ssenariylar, admin CSV/XLSX eksport va re-engagement jo‘natish ushbu arxivda to‘liq yakunlangan deb hisoblanmaydi. Jadvallar va ayrim servis poydevorlari qo‘shilgan, ammo real botda ishga tushirishdan oldin keyingi iteratsiyada UI, scheduler va integratsiya testlari talab qilinadi.
