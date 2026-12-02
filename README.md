# Ğafur Ğulom korpusi (Django)

G‘afur G‘ulom ijodiga bag‘ishlangan elektron korpus. Django asosida ishlaydi.

## Ishga tushirish (Windows 10/11)
1. Python 3.10+ o‘rnatilgan bo‘lishi kerak.
2. `run.bat` faylini ikki marta bosing. Virtual muhit va kerakli kutubxonalar o‘rnatiladi.
3. Dastur bazani tayyorlaydi, uchta asar matnini yuklaydi va tokenlarni qayta tahlil qiladi.
4. Brauzerning manzil qatoriga http://gafur-gulom.localhost:8002/ deb kiriting.
5. Admin panel: `python manage.py createsuperuser`, keyin http://gafur-gulom.localhost:8002/admin/

## Korpusga joylangan asarlar
- `Şum_bola` — Qissa
- `Afandi_ölmaydigan_böldi` — Hikoya
- `Mening_öğriğina_bolam` — Hikoya

Asar matnlari `data/works/` papkasida alohida UTF-8 `.txt` fayllarda saqlangan. `run.bat` ishga tushganda ular ma’lumotlar bazasiga import qilinadi va konkordans tokenlari qayta tuziladi.

## Asar qo‘shish yoki yangilash
`data/works/` papkasiga `.txt` fayl joylashtiring. Fayl boshida quyidagi metama’lumotlar bo‘lishi mumkin:
```
#title: Asar_nomi
#genre: Hikoya
#year: 1965

Asar matni...
```
So‘ng `python manage.py import_works` va `python manage.py reanalyze` buyruqlarini bajaring.

## Qo‘shimcha imkoniyatlar
- Foydalanuvchi akkaunti: `/account/register/`, `/account/login/` va shaxsiy kabinet `/account/`.
- Asarlarni saqlash va shaxsiy qidiruv tarixi kabinetda ko‘rinadi.
- Asar matnining qatoriga bog‘langan shaxsiy izohlar: asar sahifasidagi “Shaxsiy izohlar”.
- O‘qish joyini qator raqami bilan saqlash va kabinetdan shu qatorga qaytish; shaxsiy muhim-qator belgilari.
- Asarlarga 1–5 baho va sharh yuborish; sharhlar admin panelda tasdiqlangandan keyin ommaga ko‘rinadi.
- Kabinetdagi tavsiyalar o‘qish joylari va sevimli asarlar janrlariga, shuningdek asarlardagi token soniga qarab tartiblanadi.
- Korpus statistikasi: `/analytics/`; asar parchalaridan tuziladigan, natijasi akkauntga yoziladigan viktorina: `/quiz/`.
- Matn tahlili: `/text-analysis/` sahifasida eng ko‘p uchraydigan ikki/uch so‘zli ketma-ketliklar va ikki asar so‘z shakllarining Jaccard o‘xshashligi.
- N-grammalarni CSV yoki XLSX formatida yuklab olish mumkin.
- Faqat o‘qish uchun JSON API: `GET /api/works/`, `GET /api/analytics/`, `GET /api/concordance/?q=...&mode=exact`.
  Asarlar ro‘yxatida `limit` (1–100) va `offset` parametrlarini ishlatish mumkin. Konkordans uchun `mode`
  qiymatlari `exact`, `prefix` yoki `contains`; natija 100 token bilan cheklanadi.
- API ochiq va ma’lumotni o‘zgartirmaydi. Izohlar, saqlangan asarlar va qidiruv tarixi akkaunt egasigagina tegishli.

Yangi modellar uchun migratsiyalarni `python manage.py migrate` orqali qo‘llang. Birinchi marta
akkaunt yaratish ochiq; serverni ommaga chiqarishdan avval `SECRET_KEY`, `DEBUG` va `ALLOWED_HOSTS`
sozlamalarini xavfsiz muhit o‘zgaruvchilariga moslang.

## Eslatma
Matnlar foydalanuvchi taqdim etgan fayllardan olindi. Sayt interfeysi va matnlar siz so‘ragan maxsus yozuvga (ğ, ç, ş, ö) moslashtirildi.
