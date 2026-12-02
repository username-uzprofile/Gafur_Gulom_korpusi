# -*- coding: utf-8 -*-
"""Ğafur Ğulom haqidagi doimiy ma’lumotlar (saytda körsatiladi).

Ma’lumotlar ochiq manbalardan (Vikipediya, Kun.uz, Yuz.uz, Ziyouz) olingan.
Yangi ma’lumot qöşiş uçun şu fayldagi röyxatlarni tahrir qiling.
"""

AUTHOR_NAME = "Ğafur Ğulom"
AUTHOR_YEARS = "1903–1966"

# (sarlavha, qiymat)
FACTS = [
    ("Tuğilgan", "1903-yil 10-may, Toşkent (Qörğontegi mahallasi)"),
    ("Vafot etgan", "1966-yil 10-iyul, Toşkent (63 yoşda)"),
    ("Kasbi", "Şoir, yozuvçi, publitsist, tarjimon"),
    ("Ta’limi", "Madrasa, jadidlar maktabi, öqituvçilar kurslari"),
    ("Unvonlari", "Özbekiston Fanlar akademiyasi akademigi (1943), Özbekiston xalq şoiri (1963)"),
]

# (belgi, sarlavha, matn)
TIMELINE = [
    ("1903", "Toşkentda tuğildi",
     "10-mayda Toşkent şahridagi Qörğontegi mahallasida kambağal oilada dunyoga keldi. "
     "Otasi ruscha bilgan, şe’riyatni sevgan kişi edi."),
    ("Bolalik", "Otadan erta ayrildi",
     "Ğafur Ğulom töqqiz yoşlarida otasidan ayrildi. Dastlab madrasada, keyin jadidlar maktabida ta’lim oldi."),
    ("Yoşlik", "Ustoz va tahririyat xodimi",
     "Öqituvçilar kurslarida örganib, bir müddat ustozlik qildi, tahririyatlarda işladi. "
     "Tahririyatlardagi iş oddiy xalq hayotini yaqindan bilişga imkon berdi."),
    ("1930-yillar", "Qissa va hikoyalar davri",
     "Köplab hikoya, oçerk va hajviy maqolalar bilan birga “Netay” (1930), “Hiylai şar’iy” (1930), "
     "“Tirilgan murda” kabi asarlarni yozdi."),
    ("1936", "“Şum bola” va “Yodgor”",
     "Bolalik xotiralariga asoslangan “Şum bola” qissasi hamda “Yodgor” qissasi yozildi. "
     "“Şum bola” keyinroq töldirilib qayta naşr etilgan."),
    ("1943", "Akademik",
     "Özbekiston Fanlar akademiyasi tuzilganda ilk akademiklardan biri etib saylandi."),
    ("1963", "Xalq şoiri",
     "Özbekiston xalq şoiri unvoniga sazovor böldi."),
    ("1966", "Vafoti",
     "10-iyulda Toşkentda kasallikdan vafot etdi. Asarlari 12 jildlik töplam holida naşr etilgan "
     "(Toşkent, “Fan”, 1970–1978)."),
]

# Guruhlangan asosiy asarlar (ochiq manbalarda eng köp tilga olinadiganlari)
WORK_GROUPS = [
    ("Qissalar", ["Netay", "Yodgor", "Şum bola", "Tirilgan murda"]),
    ("Hikoyalar", ["Mening öğriğina bolam", "Hiylai şar’iy", "Afandi ölmaydigan böldi"]),
    ("She’r va dostonlar", ["Sen yetim emassan", "Qöqon-batrak", "Yöldoş", "Men yahudiyman"]),
    ("Tarjimalar", ["Bomarşe — “Figaroning uylanişi”", "Şekspir — “Otello”", "Sa’diy — “Guliston”"]),
]

# Korpusdagi asarlar haqida qisqa ma’lumot. Kalit: asar nomi (kiçik harflarda).
WORK_INFO = {
    "şum_bola": {
        "year_note": "1936 (keyinroq töldirilgan)",
        "about": "Muallifning bolalik xotiralariga asoslangan avtobiografik qissa. Asr boşidagi Toşkent "
                 "mahallalari, bozor, madrasa va oddiy odamlarning hayoti bola nigohida hazil va ğussa bilan "
                 "tasvirlanadi.",
        "facts": [
            "1977-yilda şu nomli badiiy film suratga olingan.",
            "2023-yilda BBC tuzgan «eng yaxşi 100 ta bolalar kitobi» röyxatiga kiritilgan.",
            "Korpusdagi matn Toşkentda, 2018-yilda “Yoşlar naşriyot uyi” çop etgan naşrdan olingan.",
        ],
        "themes": ["bolalik", "Toşkent hayoti", "hajv", "yetimlik", "xalq latifalari"],
    },
    "afandi_ölmaydigan_böldi": {
        "year_note": "",
        "about": "Nasriddin Afandi obrazi asosiy qahramon bölgan hajviy hikoya. Afandi xalq latifalaridagi "
                 "ziyrak va hazilkaş qiyofasida tasvirlanadi.",
        "facts": [
            "Ğafur Ğulom Afandi obraziga bir neça asarida murojaat qilgan.",
        ],
        "themes": ["Afandi", "hajv", "xalq öğzaki ijodi"],
    },
    "mening_öğriğina_bolam": {
        "year_note": "1960-yillar",
        "about": "Matn boşida «voqeiy hikoya» deb belgilangan asar. Ota-onasidan ayrilgan oila va yetim "
                 "qolgan bolalarning taqdiri hikoya qilinadi.",
        "facts": [
            "Yozuvçining bolalar va yetimlar mavzusidagi asarlari qatoriga kiradi.",
        ],
        "themes": ["yetimlik", "oila", "mehr-oqibat"],
    },
}


def info_for(work):
    """Asar nomi böyiça ma’lumotni qaytaradi (topilmasa — böş lüğat)."""
    return WORK_INFO.get((work.title or "").strip().lower(), {})
