"""One-time, idempotent topic normalization. Run: python migrations/normalize_topics.py"""
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from database import Store, dump

# Explicit taxonomy: exactly ten stable, learner-facing topics per direction.
GROUPS={
'cybersecurity':[
('Hisob va autentifikatsiya',['Parol','Ikkinchi omil','Hisobni tiklash']),
('Fishing va ijtimoiy muhandislik',['Fishing','Domen','Tasdiqlash kanali']),
('Maxfiylik va shaxsiy ma’lumotlar',['Maxfiylik','Shaxsiy ma’lumot','Metadata']),
('Ruxsat va kirishni boshqarish',['Ruxsat','Kirish so‘rovi','Vakolat muddati']),
('Qurilma va seans xavfsizligi',['Ekran qulfi','Umumiy kompyuter','Seanslar']),
('Zaxiralash va tiklash',['Zaxira','Zaxira izolyatsiyasi','Tiklash nuqtasi']),
('Xavfsiz dastur va yangilanish',['Ilova manbasi','Yangilanish','Xizmat siri']),
('Ma’lumot almashish va saqlash',['Ulashish','Ma’lumotni kamaytirish','O‘chirish muddati']),
('Audit va hodisaga javob',['Audit','Dalillar','Javob tartibi']),
('Jurnal va kuzatuv',['Jurnal maxfiyligi','Nusxani sinash','Tiklash kodi'])],
'kali_linux':[
('Terminal va buyruqlar',['Terminal','Qo‘llanma','Standart yo‘l']),('Fayl va kataloglar',['Fayl','Papka','Yashirin fayllar']),
('Fayl nomi va mazmuni',['Fayl nomi','Fayl oxiri','Yaratish']),('Ruxsatlar va foydalanuvchilar',['Ruxsatlar','Katalog ruxsati','Umask']),
('Hisob va guruhlar',['Hisob','Guruhlar','Uy katalogi']),('Jarayon va signallar',['Jarayonlar','Signal','O‘tish']),
('Disk va fayl tizimi',['Disk','Disk inode','Ochiq fayl']),('Tarmoq va DNS',['DNS','Interfeys','Vaqt']),
('Paket va xizmatlar',['Paketlar','Paket kelib chiqishi','Avtoyuklash']),('Jurnal va texnik xizmat',['Jurnallar','Xizmat jurnali','Tozalash'])],
'frontend':[
('HTML va semantika',['HTML','Yorliq','Havola']),('CSS va joylashuv',['CSS','Flex','Kataklar']),('Moslashuvchan dizayn',['Moslashuv','Bo‘shliq','Siljish']),
('JavaScript asoslari',['JavaScript','Massiv','Asosiy oqim']),('DOM va hodisalar',['DOM','Hodisalar','Standart amal']),('Forma va validatsiya',['Forma','Majburiy maydon','Fokusni tiklash']),
('Interfeys va tugmalar',['Tugma','Klaviatura','Jonli xabar']),('Rasm va media',['Rasm','Rasm tanlash','Rasm yuklash']),
('Animatsiya va samaradorlik',['Animatsiya','Uzun ro‘yxat','Ro‘yxat']),('Xatolar va holat',['Xatoni bog‘lash','Poyga holati','Matn chiqarish'])],
'backend':[
('API va HTTP',['API','HTTP','Holat kodi']),('Autentifikatsiya va ruxsat',['Autentifikatsiya','Avtorizatsiya','Kalit']),('Ma’lumotlar bazasi',['Baza','Indeks','Noyob qiymat']),
('Tranzaksiya va yaxlitlik',['Tranzaksiya','Jurnal','Yo‘qolgan tahrir']),('Validatsiya va parametrlar',['Validatsiya','Parametr','Satr filtri']),
('JSON va kontent',['JSON','Kontent turi','Yaratish']),('Keshlash va samaradorlik',['Kesh','Kesh kaliti','Ortiqcha yuk']),
('Bog‘lanish va vaqt',['Bog‘lanish','Vaqt tugashi','Barqaror sahifa']),('API dizayni va sahifalash',['Idempotentlik','Sahifalash','Chegara']),
('Navbat va monitoring',['Xabar navbati','Korrelyatsiya','Ombor qoldig‘i'])]}

mapping={cat:{old:new for new,olds in groups for old in olds} for cat,groups in GROUPS.items()}

def migrate(db):
    changed=0
    with db.tx() as c:
        rows=c.execute("SELECT b.id,b.v,v.body FROM bank b JOIN versions v USING(id,v)").fetchall()
        for row in rows:
            q=json.loads(row['body']); new=mapping.get(q['category'],{}).get(q['topic'])
            if new and q['topic']!=new:
                q['topic']=new
                db.put(c,q,row['v'])
                changed+=1
    # Keep seed source aligned so fresh installations get the normalized taxonomy.
    path=ROOT/'data/questions.json'; questions=json.loads(path.read_text('utf-8'))
    for q in questions:
        q['topic']=mapping.get(q['category'],{}).get(q['topic'],q['topic'])
    path.write_text(json.dumps(questions,ensure_ascii=False,indent=2)+'\n','utf-8')
    (ROOT/'data/topic_groups.json').write_text(json.dumps({c:[n for n,_ in gs] for c,gs in GROUPS.items()},ensure_ascii=False,indent=2)+'\n','utf-8')
    return changed

if __name__=='__main__':
    db=Store(); print(f"Topic normalization complete: {migrate(db)} bank revisions updated.")
