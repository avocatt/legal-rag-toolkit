"""
Synthetic Turkish legal test data generator.

Generates:
- 50 Turkish legal contracts (kira, hizmet, is, danismanlik, gizlilik)
  in PDF, DOCX, and UDF formats
- 100 lawyer-client email threads (.eml) referencing those contracts

Usage:
    cd legal-rag-mvp
    source .venv/bin/activate
    python scripts/generate_test_data.py
"""

import os
import random
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.utils import formatdate, make_msgid
from pathlib import Path
from io import BytesIO

from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from fpdf import FPDF

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "test-data"
CONTRACTS_DIR = OUTPUT_DIR / "contracts"
EMAILS_DIR = OUTPUT_DIR / "emails"

TURKISH_FIRST_NAMES = [
    "Ahmet", "Mehmet", "Mustafa", "Ali", "Hasan", "Huseyin", "Ibrahim",
    "Fatma", "Ayse", "Emine", "Hatice", "Zeynep", "Elif", "Merve",
    "Kemal", "Murat", "Burak", "Emre", "Cem", "Deniz", "Baris",
    "Selin", "Pinar", "Tugba", "Ozlem", "Derya", "Canan", "Gulsen",
    "Yusuf", "Osman", "Recep", "Serkan", "Tolga", "Volkan", "Gokhan",
    "Sibel", "Asli", "Ebru", "Irem", "Naz", "Seda", "Burcu",
]

TURKISH_LAST_NAMES = [
    "Yilmaz", "Kaya", "Demir", "Celik", "Sahin", "Ozturk", "Arslan",
    "Dogan", "Kilic", "Aslan", "Yildiz", "Ozdemir", "Aydin", "Erdogan",
    "Aksoy", "Korkmaz", "Polat", "Ozkan", "Gunes", "Tekin", "Koc",
    "Kurt", "Bulut", "Kaplan", "Cengiz", "Taskiran", "Ucar", "Toprak",
    "Basar", "Ates", "Karatas", "Aktas", "Keskin", "Acar", "Bayrak",
]

COMPANY_SUFFIXES = [
    "A.S.", "Ltd. Sti.", "Tic. A.S.", "San. ve Tic. A.S.",
    "Danismanlik A.S.", "Holding A.S.", "Teknoloji A.S.",
    "Insaat A.S.", "Gida A.S.", "Enerji A.S.",
]

COMPANY_PREFIXES = [
    "Anadolu", "Marmara", "Ege", "Akdeniz", "Karadeniz", "Bogazici",
    "Atlas", "Doga", "Yildiz", "Baris", "Guven", "Basari", "Vatan",
    "Birlik", "Doruk", "Sentez", "Turkuaz", "Kartal", "Deniz", "Olimp",
]

CITIES = [
    "Istanbul", "Ankara", "Izmir", "Bursa", "Antalya", "Adana",
    "Gaziantep", "Konya", "Mersin", "Kayseri", "Eskisehir", "Trabzon",
]

DISTRICTS_ISTANBUL = [
    "Kadikoy", "Besiktas", "Sisli", "Bakirkoy", "Uskudar", "Atasehir",
    "Maltepe", "Beyoglu", "Sariyer", "Levent", "Maslak", "Taksim",
]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def random_person():
    return f"{random.choice(TURKISH_FIRST_NAMES)} {random.choice(TURKISH_LAST_NAMES)}"


def random_company():
    return f"{random.choice(COMPANY_PREFIXES)} {random.choice(COMPANY_SUFFIXES)}"


def random_date(start_year=2022, end_year=2026):
    start = datetime(start_year, 1, 1)
    end = datetime(end_year, 12, 31)
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, delta))


def format_date_tr(dt):
    return dt.strftime("%d.%m.%Y")


def random_amount(low=5000, high=500000):
    amount = random.randint(low // 100, high // 100) * 100
    return f"{amount:,.0f}".replace(",", ".") + " TL"


def random_tc_kimlik():
    """Generate a plausible (not valid) 11-digit TC number."""
    return "".join([str(random.randint(0, 9)) for _ in range(11)])


def random_address():
    district = random.choice(DISTRICTS_ISTANBUL)
    city = "Istanbul"
    street_no = random.randint(1, 200)
    apt_no = random.randint(1, 30)
    return f"{district} Mah. Ataturk Cad. No:{street_no} D:{apt_no}, {district}/{city}"


# ---------------------------------------------------------------------------
# Contract Templates
# ---------------------------------------------------------------------------

def generate_kira_sozlesmesi(idx):
    """Kira Sozlesmesi (Lease Agreement)"""
    kiraya_veren = random_person()
    kiraci = random_person()
    adres = random_address()
    baslangic = random_date(2023, 2025)
    sure_yil = random.choice([1, 2, 3, 5])
    bitis = baslangic + timedelta(days=365 * sure_yil)
    kira_bedeli = random_amount(3000, 25000)
    depozito = random_amount(5000, 50000)

    return {
        "title": f"KIRA SOZLESMESI",
        "filename": f"kira_sozlesmesi_{idx:03d}",
        "type": "kira",
        "parties": [kiraya_veren, kiraci],
        "date": baslangic,
        "content": f"""KIRA SOZLESMESI

Sozlesme No: KS-{idx:03d}/{baslangic.year}
Tanzim Tarihi: {format_date_tr(baslangic)}

TARAFLAR

Madde 1 - TARAFLAR

1.1. Kiraya Veren (Mal Sahibi):
Ad Soyad: {kiraya_veren}
T.C. Kimlik No: {random_tc_kimlik()}
Adres: {random_address()}

1.2. Kiraci:
Ad Soyad: {kiraci}
T.C. Kimlik No: {random_tc_kimlik()}
Adres: {random_address()}

KIRALANAN TASINMAZ

Madde 2 - KIRALANAN TASINMAZIN TANIMI

2.1. Kiralanan tasinmazin adresi: {adres}
2.2. Tasinmazin niteligi: {random.choice(["Mesken", "Isyeri", "Depo", "Ofis"])}
2.3. Tasinmazin alani: {random.randint(50, 300)} metrekare
2.4. Tasinmaz, mevcut haliyle kiraya verilmistir.

KIRA SURESI

Madde 3 - KIRA SURESI VE BASLANGIC TARIHI

3.1. Kira suresi {sure_yil} ({sure_yil} yil) olup, {format_date_tr(baslangic)} tarihinde baslar ve {format_date_tr(bitis)} tarihinde sona erer.
3.2. Taraflardan herhangi biri, kira suresinin bitiminden en az {random.choice([1, 2, 3])} ay once yazili bildirimde bulunmadigi takdirde, sozlesme ayni sartlarla 1 (bir) yil daha uzatilmis sayilir.
3.3. Kiraci, kira suresi sona ermeden tasinmazi tahliye etmek isterse, en az {random.choice([1, 2, 3])} ay onceden kiraya verene yazili olarak bildirmek zorundadir.

KIRA BEDELI VE ODEME

Madde 4 - KIRA BEDELI

4.1. Aylik kira bedeli {kira_bedeli} (yalniz {kira_bedeli})'dir.
4.2. Kira bedeli, her ayin {random.choice([1, 5, 10, 15])}. gunune kadar kiraya verenin asagida belirtilen banka hesabina havale/EFT yoluyla odenecektir.
4.3. Banka Bilgileri: {random.choice(["Garanti BBVA", "Is Bankasi", "Yapi Kredi", "Akbank", "Ziraat Bankasi"])} - TR{random.randint(10, 99)} {''.join([str(random.randint(0,9)) for _ in range(22)])}
4.4. Kira bedelinin zamaninda odenmemesi halinde, gecikilen her gun icin yillik %{random.choice([24, 30, 36, 42])} oraninda gecikme faizi uygulanir.

Madde 5 - KIRA ARTISI

5.1. Kira bedeli, her yil kira baslangicindan itibaren {random.choice(["TUIK tarafindan aciklanan 12 aylik TUFE ortalamasina gore", "TUIK tarafindan aciklanan yillik TUFE oraninda", "taraflarin karsilikli anlasmasiyla belirlenen oranda"])} arttirilacaktir.
5.2. Yasal sinirlamalar cercevesinde, kira artis orani %{random.choice([25, 30, 35])}''i gecemez.

DEPOZITO

Madde 6 - DEPOZITO (GUVEN AKCIASI)

6.1. Kiraci, isbu sozlesmenin imzalanmasi sirasinda {depozito} tutarinda depozito bedeli odeyecektir.
6.2. Depozito bedeli, kira suresinin sona ermesini ve tasinmazin eksiksiz teslimini takiben en gec 15 (on bes) is gunu icinde kiraciya iade edilecektir.
6.3. Tasinmazda meydana gelen hasarlar, odenmemis kira bedelleri veya diger borclar depozito bedelinden mahsup edilebilir.

TASINMAZIN KULLANIMI

Madde 7 - KULLANIM SARTLARI

7.1. Kiraci, tasinmazi sozlesmede belirtilen amac disinda kullanamaz.
7.2. Kiraci, kiraya verenin yazili onayini almadan tasinmazda tadilat yapamaz, tasinmazin yapisinda degisiklik yapamaz.
7.3. Kiraci, tasinmazi ucuncu kisilere devredemez veya alt kiraya veremez.
7.4. Kiraci, tasinmazi ozenle kullanmak ve tasinmazin bakim ve temizligini saglamak zorundadir.
7.5. Kiraci, komsuluk hukukuna uymak ve diger kat maliklerini rahatsiz etmemek zorundadir.

BAKIM VE ONARIM

Madde 8 - BAKIM VE ONARIM YUKUMLULUKLERI

8.1. Tasinmazin olagan bakimi (boya, badana, kucuk onarimlar) kiraciya aittir.
8.2. Tasinmazin yapisi ile ilgili buyuk onarimlar (cati, dis cephe, tesisatlar) kiraya verene aittir.
8.3. Kiracinin kusuru ile meydana gelen hasarlarin giderilmesi kiracinin sorumlulugundadir.

TAHLIYE

Madde 9 - TAHLIYE SARTLARI

9.1. Asagidaki durumlarda kiraya veren, sozlesmeyi tek tarafli feshedebilir:
   a) Kira bedelinin bir kira yili icinde iki defa odenme tarihinde odenmemesi,
   b) Kiracinin, tasinmazi sozlesmede belirtilen amac disinda kullanmasi,
   c) Kiracinin, kiraya verenin yazili onayini almadan tasinmazi alt kiraya vermesi veya devretmesi,
   d) Kiracinin, komsuluk hukukuna aykiri davranisi ve buna ragmen uyariya uymayi reddetmesi.
9.2. Tahliye halinde kiraci, tasinmazi temiz ve hasarsiz sekilde teslim edecektir.
9.3. Kiracinin tahliye etmemesi durumunda kiraya veren, yasal yollara basvurma hakkini sakli tutar.

KVKK HUKUMLERI

Madde 10 - KISISEL VERILERIN KORUNMASI

10.1. Taraflar, isbu sozlesme kapsaminda elde edilen kisisel verilerin 6698 sayili Kisisel Verilerin Korunmasi Kanunu (KVKK) kapsaminda islenecegini kabul ve beyan eder.
10.2. Kiraya veren, kiraciya ait kisisel verileri yalnizca sozlesmenin ifasi amaciyla isleyecek ve ucuncu kisilerle paylasma yapmayacaktir.
10.3. Kiraci, KVKK kapsamindaki haklarini kiraya verene yazili olarak basvurarak kullanabilir.

UYUSMAZLIKLARIN COZUMU

Madde 11 - UYUSMAZLIK

11.1. Isbu sozlesmeden dogan uyusmazliklarda {random.choice(CITIES)} Mahkemeleri ve Icra Daireleri yetkilidir.
11.2. Taraflar, uyusmazliklarin cozumunde oncelikle arabuluculuk yoluna basvurmayi kabul ederler.

YURURLUK

Madde 12 - YURURLUK

12.1. Isbu sozlesme, {format_date_tr(baslangic)} tarihinde, 2 (iki) nusna olarak tanzim edilmis ve taraflarca imzalanmistir.
12.2. Sozlesme, imza tarihinde yururluge girer.

KIRAYA VEREN                              KIRACI
{kiraya_veren}                            {kiraci}
Imza:                                     Imza:
Tarih: {format_date_tr(baslangic)}        Tarih: {format_date_tr(baslangic)}
""",
    }


def generate_hizmet_sozlesmesi(idx):
    """Hizmet Sozlesmesi (Service Agreement)"""
    hizmet_alan = random_company()
    hizmet_veren = random_company()
    yetkili1 = random_person()
    yetkili2 = random_person()
    baslangic = random_date(2023, 2025)
    sure_ay = random.choice([6, 12, 24, 36])
    bitis = baslangic + timedelta(days=30 * sure_ay)
    bedel = random_amount(50000, 500000)
    hizmet_turu = random.choice([
        "yazilim gelistirme", "muhasebe danismanligi", "hukuk danismanligi",
        "pazarlama hizmetleri", "insan kaynaklari yonetimi", "bilgi teknolojileri destegi",
        "guvenlik hizmetleri", "temizlik hizmetleri", "lojistik hizmetleri",
    ])

    return {
        "title": "HIZMET SOZLESMESI",
        "filename": f"hizmet_sozlesmesi_{idx:03d}",
        "type": "hizmet",
        "parties": [hizmet_alan, hizmet_veren],
        "date": baslangic,
        "content": f"""HIZMET SOZLESMESI

Sozlesme No: HS-{idx:03d}/{baslangic.year}
Tanzim Tarihi: {format_date_tr(baslangic)}

TARAFLAR

Madde 1 - TARAFLAR

1.1. Hizmet Alan (Ise Veren):
Unvan: {hizmet_alan}
Yetkili Temsilci: {yetkili1}
Vergi No: {random.randint(1000000000, 9999999999)}
Adres: {random_address()}

1.2. Hizmet Veren (Yuklenici):
Unvan: {hizmet_veren}
Yetkili Temsilci: {yetkili2}
Vergi No: {random.randint(1000000000, 9999999999)}
Adres: {random_address()}

SOZLESMENIN KONUSU

Madde 2 - KONU

2.1. Isbu sozlesmenin konusu, Hizmet Veren'in Hizmet Alan'a {hizmet_turu} hizmeti sunmasidir.
2.2. Hizmetin kapsami ve detaylari isbu sozlesmenin ayrilmaz parcasi olan Ek-1 Hizmet Tanimi Dokumani'nda belirtilmistir.
2.3. Hizmet Veren, hizmeti profesyonel standartlara uygun olarak, ozenle ve zamanlica ifa edecektir.

SOZLESME SURESI

Madde 3 - SURE

3.1. Isbu sozlesme {format_date_tr(baslangic)} tarihinde baslar ve {sure_ay} ({sure_ay} ay) sureyle gecerli olup {format_date_tr(bitis)} tarihinde sona erer.
3.2. Sozlesme suresinin uzatilmasi taraflarin karsilikli yazili mutabakatiyla mumkundur.
3.3. Taraflardan herhangi biri, sozlesmenin sona ermesinden en az 30 (otuz) gun once yazili bildirimde bulunmadigi takdirde, sozlesme ayni sartlarla 6 (alti) ay uzatilmis sayilir.

HIZMET BEDELI VE ODEME SARTLARI

Madde 4 - BEDEL

4.1. Toplam hizmet bedeli {bedel} + KDV'dir.
4.2. Odeme plani:
   a) Sozlesme imzasindan itibaren 10 (on) is gunu icinde %{random.choice([20, 25, 30])} avans odemesi,
   b) Kalan tutar, aylik esit taksitler halinde.
4.3. Faturalar, hizmetin ifa edildigi ayin son is gunu duzenlenir ve 30 (otuz) gun icinde odenir.
4.4. Gecikme halinde, gecikilen tutar uzerinden aylik %{random.choice([1.5, 2, 2.5])} gecikme faizi uygulanir.

TARAFLARIN YUKUMLULUKLERI

Madde 5 - HIZMET VEREN'IN YUKUMLULUKLERI

5.1. Hizmet Veren, hizmeti profesyonel standartlara uygun olarak ifa edecektir.
5.2. Hizmet Veren, hizmetin ifasi icin yeterli nitelik ve sayida personel gorevlendirecektir.
5.3. Hizmet Veren, Hizmet Alan'in is sagligi ve guvenligi kurallarini uyacaktir.
5.4. Hizmet Veren, hizmetin ifasi sirasinda ogrenmis oldugu ticari sirlari gizli tutacaktir.

Madde 6 - HIZMET ALAN'IN YUKUMLULUKLERI

6.1. Hizmet Alan, hizmetin ifasi icin gerekli bilgi, belge ve erisimi zamaninda saglayacaktir.
6.2. Hizmet Alan, hizmet bedelini sozlesmede belirtilen sartlara uygun olarak odeyecektir.
6.3. Hizmet Alan, hizmetin degerlendirilmesine iliskin geri bildirimi makul sureler icinde verecektir.

GIZLILIK

Madde 7 - GIZLILIK YUKUMLULUKLERI

7.1. Taraflar, isbu sozlesme kapsaminda birbirlerinden edindikleri her turlu bilgi ve belgeyi gizli tutacaktir.
7.2. Gizlilik yukumlulugu, sozlesmenin sona ermesinden itibaren {random.choice([2, 3, 5])} yil sureyle devam eder.
7.3. Asagidaki bilgiler gizlilik kapsaminda degildir:
   a) Kamuya acik bilgiler,
   b) Gizlilik yukumlulugu olmayan ucuncu kisilerden elde edilen bilgiler,
   c) Taraflarin bagimsiz olarak gelistirdigi bilgiler.

FIKRI MULKIYET HAKLARI

Madde 8 - FIKRI MULKIYET

8.1. Hizmetin ifasi sirasinda uretilen tum eserler, fikri ve sinai haklar Hizmet Alan'a aittir.
8.2. Hizmet Veren, onceden sahip oldugu fikri mulkiyet haklarini muhafaza eder.
8.3. Hizmet Veren, Hizmet Alan'a ait fikri mulkiyet haklarini sozlesme amaci disinda kullanamaz.

SORUMLULUK VE TAZMINAT

Madde 9 - SORUMLULUK

9.1. Hizmet Veren'in isbu sozlesmeden dogan toplam sorumlulugu, sozlesme bedelinin %{random.choice([100, 150, 200])}''ini asamaz.
9.2. Hizmet Veren, Hizmet Alan'in dogrudan zararlarindan sorumludur. Dolayli zararlardan sorumluluk kabul etmez.
9.3. Mucbir sebepler nedeniyle ortaya cikan aksakliklardan taraflar sorumlu tutulmaz.

FESIH

Madde 10 - FESIH

10.1. Taraflardan herhangi biri, 30 (otuz) gun onceden yazili bildirimde bulunarak sozlesmeyi feshedebilir.
10.2. Asagidaki hallerde derhal fesih mumkundur:
   a) Taraflardan birinin sozlesme yukumluluklerini agir sekilde ihlal etmesi,
   b) Taraflardan birinin iflas etmesi veya konkordato ilan etmesi,
   c) Mucbir sebebin 90 (doksan) gunden fazla surmesi.
10.3. Fesih halinde, ifa edilen hizmetlerin bedeli odenir; avans fazlasi iade edilir.

KVKK

Madde 11 - KISISEL VERILERIN KORUNMASI

11.1. Taraflar, 6698 sayili KVKK ve ilgili mevzuata uygun olarak hareket edecektir.
11.2. Hizmet Veren, hizmetin ifasi sirasinda eristigi kisisel verileri yalnizca sozlesme amaciyla isleyecektir.
11.3. Hizmet Veren, kisisel verilerin guvenligini saglamak icin gerekli teknik ve idari tedbirleri alacaktir.
11.4. Veri ihlali durumunda, Hizmet Veren durumu 24 (yirmi dort) saat icinde Hizmet Alan'a bildirecektir.

UYUSMAZLIK

Madde 12 - YETKILI MAHKEME

12.1. Isbu sozlesmeden dogan uyusmazliklarda {random.choice(CITIES)} Mahkemeleri ve Icra Daireleri yetkilidir.
12.2. Taraflar, uyusmazliklarin cozumunde oncelikle arabuluculuk yoluna basvurmayi kabul ederler.

YURURLUK

Madde 13 - YURURLUK

Isbu sozlesme, 13 (on uc) madde ve eklerinden olusmakta olup, {format_date_tr(baslangic)} tarihinde taraflarca imzalanmistir.

HIZMET ALAN                               HIZMET VEREN
{hizmet_alan}                             {hizmet_veren}
Yetkili: {yetkili1}                       Yetkili: {yetkili2}
Imza:                                     Imza:
""",
    }


def generate_is_sozlesmesi(idx):
    """Is Sozlesmesi (Employment Contract)"""
    isveren = random_company()
    isveren_yetkili = random_person()
    calisan = random_person()
    baslangic = random_date(2023, 2025)
    pozisyon = random.choice([
        "Yazilim Muhendisi", "Muhasebe Uzmani", "Satis Muduru",
        "Insan Kaynaklari Uzmani", "Pazarlama Koordinatoru", "Hukuk Danismani",
        "Proje Yoneticisi", "Finans Analisti", "Operasyon Muduru",
        "Idari Isler Sorumlusu",
    ])
    maas = random_amount(20000, 120000)
    deneme = random.choice([2, 4])

    return {
        "title": "IS SOZLESMESI",
        "filename": f"is_sozlesmesi_{idx:03d}",
        "type": "is",
        "parties": [isveren, calisan],
        "date": baslangic,
        "content": f"""BELIRSIZ SURELI IS SOZLESMESI

Sozlesme No: IS-{idx:03d}/{baslangic.year}
Tanzim Tarihi: {format_date_tr(baslangic)}

TARAFLAR

Madde 1 - TARAFLAR

1.1. Isveren:
Unvan: {isveren}
Yetkili: {isveren_yetkili}
Vergi No: {random.randint(1000000000, 9999999999)}
Adres: {random_address()}

1.2. Isci (Calisan):
Ad Soyad: {calisan}
T.C. Kimlik No: {random_tc_kimlik()}
Adres: {random_address()}

ISIN TANIMI VE CALISMA KOSULLARI

Madde 2 - GOREV TANIMI

2.1. Calisan, {pozisyon} pozisyonunda gorev yapacaktir.
2.2. Calisanin gorev tanimi ve sorumluluk alani Ek-1'de detayli olarak belirtilmistir.
2.3. Isveren, isletmenin gereklilikleri dogrultusunda calisanin gorev ve calisma yerini degistirebilir.

Madde 3 - CALISMA SURESI VE SAATLERI

3.1. Haftalik calisma suresi 45 (kirk bes) saattir.
3.2. Calisma saatleri: Pazartesi-Cuma, 09:00-18:00 (1 saat ogre arasi dahil).
3.3. Fazla calisma, 4857 sayili Is Kanunu hukumleri cercevesinde uygulanir.
3.4. Calisan, isveren'in talebi uzerine makul olcude fazla calisma yapmayakabul eder.

Madde 4 - DENEME SURESI

4.1. Deneme suresi {deneme} ({"iki" if deneme == 2 else "dort"}) aydir.
4.2. Deneme suresi icinde taraflardan herhangi biri, bildirimsiz ve tazminatsiz olarak sozlesmeyi feshedebilir.

UCRET VE ODEMELER

Madde 5 - UCRET

5.1. Calisanin brut aylik ucreti {maas}'dir.
5.2. Ucret, her ayin son is gunu calisanin banka hesabina yatirilir.
5.3. Isveren, yasal kesintileri (SGK primi, gelir vergisi, damga vergisi) ucret uzerinden yapar.
5.4. Yillik ucret artislari, performans degerlendirmesi ve enflasyon oranlari dikkate alinarak belirlenir.

Madde 6 - YAN HAKLAR

6.1. Yemek yardimi: Aylik {random_amount(1000, 3000)} tutarinda yemek karti
6.2. Yol yardimi: Aylik {random_amount(500, 2000)} tutarinda ulasim destegi
6.3. Ozel saglik sigortasi: {random.choice(["Calisan icin", "Calisan ve ailesi icin"])}
6.4. Bireysel emeklilik: Isveren katkisi aylik brut ucretin %{random.choice([3, 5])}''i

IZINLER

Madde 7 - YILLIK IZIN

7.1. Calisan, 4857 sayili Is Kanunu'nun 53. maddesi uyarinca yillik ucretli izin hakkina sahiptir.
7.2. Izin kullanimi, isverenin onayiyla ve en az 2 (iki) hafta onceden bildirilmelidir.
7.3. Hastalik izni, saglik raporu ile belgelenmek kaydiyla verilir.

GIZLILIK VE REKABET YASAGI

Madde 8 - GIZLILIK

8.1. Calisan, gorev surecinde ogrenmis oldugu ticari sirlar, musteri bilgileri, teknik bilgiler ve diger gizli bilgileri ucuncu kisilerle paylasamaz.
8.2. Gizlilik yukumlulugu, is sozlesmesinin sona ermesinden itibaren {random.choice([1, 2])} yil sureyle devam eder.

Madde 9 - REKABET YASAGI

9.1. Calisan, is sozlesmesinin sona ermesini takip eden {random.choice([6, 12])} ay boyunca, isveren'in faaliyet alaninda dogrudan veya dolayli olarak rekabet faaliyetinde bulunamaz.
9.2. Rekabet yasaginin cografi kapsami: {random.choice(["Turkiye geneli", "Istanbul ili sinirlarinda", "Marmara Bolgesi"])}
9.3. Rekabet yasaginin ihlali halinde calisan, {random_amount(50000, 200000)} tutarinda cezai sart odemeyi kabul eder.

FESIH

Madde 10 - FESIH KOSULLARI

10.1. Belirsiz sureli is sozlesmesi, 4857 sayili Is Kanunu'nun ilgili hukumleri cercevesinde feshedilebilir.
10.2. Ihbar sureleri Is Kanunu'nun 17. maddesi uyarinca uygulanir.
10.3. Hakli nedenle fesih, Is Kanunu'nun 24. ve 25. maddeleri kapsaminda degerlendirilir.

KVKK

Madde 11 - KISISEL VERILERIN KORUNMASI

11.1. Isveren, calisanin kisisel verilerini 6698 sayili KVKK kapsaminda isler.
11.2. Calisanin kisisel verileri; is iliskisinin yurutulmesi, yasal yukumluluklerin yerine getirilmesi ve meşru menfaat amaclarıyla islenir.
11.3. Calisan, KVKK'nin 11. maddesi kapsamindaki haklarini isverene yazili olarak basvurarak kullanabilir.

DIGER HUKUMLER

Madde 12 - DIGER

12.1. Isbu sozlesmede hukum bulunmayan hallerde 4857 sayili Is Kanunu ve ilgili mevzuat hukumleri uygulanir.
12.2. Sozlesmede yapilacak degisiklikler yazili olarak yapilir ve taraflarca imzalanir.
12.3. Uyusmazliklarda {random.choice(CITIES)} Is Mahkemeleri yetkilidir.

Isbu sozlesme, {format_date_tr(baslangic)} tarihinde 2 (iki) nusna olarak duzenlenip taraflarca imzalanmistir.

ISVEREN                                   CALISAN
{isveren}                                 {calisan}
Yetkili: {isveren_yetkili}
Imza:                                     Imza:
""",
    }


def generate_danismanlik_sozlesmesi(idx):
    """Danismanlik Sozlesmesi (Consulting Agreement)"""
    musteri = random_company()
    danisman = random_company()
    musteri_yetkili = random_person()
    danisman_yetkili = random_person()
    baslangic = random_date(2023, 2025)
    sure_ay = random.choice([3, 6, 12])
    bitis = baslangic + timedelta(days=30 * sure_ay)
    bedel = random_amount(30000, 300000)
    alan = random.choice([
        "stratejik yonetim", "dijital donusum", "vergi planlamasi",
        "is hukuku", "bilgi guvenligi", "kalite yonetimi",
        "ihracat danismanligi", "yatirim danismanligi", "marka yonetimi",
    ])

    return {
        "title": "DANISMANLIK SOZLESMESI",
        "filename": f"danismanlik_sozlesmesi_{idx:03d}",
        "type": "danismanlik",
        "parties": [musteri, danisman],
        "date": baslangic,
        "content": f"""DANISMANLIK HIZMET SOZLESMESI

Sozlesme No: DS-{idx:03d}/{baslangic.year}
Tanzim Tarihi: {format_date_tr(baslangic)}

TARAFLAR

Madde 1 - TARAFLAR

1.1. Musteri:
Unvan: {musteri}
Yetkili: {musteri_yetkili}
Vergi No: {random.randint(1000000000, 9999999999)}
Adres: {random_address()}

1.2. Danisman:
Unvan: {danisman}
Yetkili: {danisman_yetkili}
Vergi No: {random.randint(1000000000, 9999999999)}
Adres: {random_address()}

SOZLESMENIN KONUSU

Madde 2 - KONU VE KAPSAM

2.1. Danisman, Musteri'ye {alan} alaninda profesyonel danismanlik hizmeti sunacaktir.
2.2. Danismanlik hizmetinin kapsami:
   a) Mevcut durum analizi ve degerlendirme,
   b) Strateji ve yol haritasi olusturma,
   c) Uygulama desteigi ve takip,
   d) Periyodik raporlama ve degerlendirme.
2.3. Detayli is plani ve teslimatlar Ek-1'de belirtilmistir.

SURE

Madde 3 - SOZLESME SURESI

3.1. Sozlesme suresi: {format_date_tr(baslangic)} - {format_date_tr(bitis)} ({sure_ay} ay)
3.2. Uzatma, taraflarin karsilikli yazili mutabakatiyla mumkundur.

BEDEL VE ODEME

Madde 4 - DANISMANLIK BEDELI

4.1. Toplam danismanlik bedeli: {bedel} + KDV
4.2. Odeme plani:
   a) Sozlesme imzasinda %{random.choice([30, 40])} avans,
   b) Kalan tutar esit aylik taksitler halinde.
4.3. Ek calisma talepleri, saat basina {random_amount(500, 3000)} + KDV olarak faturalanir.
4.4. Seyahat masraflari Musteri tarafindan karsilanir (onceden onay alinmak kaydiyla).

DANISMANIN YUKUMLULUKLERI

Madde 5 - DANISMAN'IN YUKUMLULUKLERI

5.1. Danisman, hizmeti alaninda uzman personel ile ifa edecektir.
5.2. Danisman, ayda en az {random.choice([2, 4, 8])} kez yerinde toplanti yapacaktir.
5.3. Danisman, {random.choice(["aylik", "haftalik", "iki haftalik"])} ilerleme raporu sunacaktir.
5.4. Danisman, Musteri'nin ticari sirlarini ve gizli bilgilerini koruyacaktir.

GIZLILIK

Madde 6 - GIZLILIK

6.1. Taraflar, sozlesme kapsaminda edindikleri tum bilgileri gizli tutacaktir.
6.2. Gizlilik suresi: Sozlesme sonrasindan itibaren {random.choice([3, 5])} yil.
6.3. Gizlilik ihlalinde, ihlal eden taraf {random_amount(100000, 500000)} tutarinda cezai sart oder.

FIKRI MULKIYET

Madde 7 - FIKRI MULKIYET HAKLARI

7.1. Danismanlik hizmeti sonucunda uretilen raporlar, analizler ve diger ciktilar Musteri'ye aittir.
7.2. Danisman'in genel bilgi birikimi ve metodolojileri Danisman'in mulkiyetinde kalir.

SORUMLULUK

Madde 8 - SORUMLULUK SINIRLAMASI

8.1. Danisman'in toplam sorumlulugu, sozlesme bedelini asamaz.
8.2. Danisman, tavsiye ve onerilerin uygulanmasindan kaynaklanan sonuclardan dogrudan sorumlu degildir.
8.3. Danisman, danismanlik hizmetini mesleki ozen ve dikkatle ifa edecektir.

FESIH

Madde 9 - FESIH

9.1. Taraflardan herhangi biri, 30 (otuz) gun onceden yazili bildirimle sozlesmeyi feshedebilir.
9.2. Fesih tarihine kadar ifa edilen hizmetlerin bedeli odenir.

KVKK

Madde 10 - KISISEL VERILER

10.1. Taraflar, KVKK kapsaminda veri sorumlusu sifatiyla hareket edecektir.
10.2. Kisisel veriler yalnizca sozlesme amaciyla islenir ve sozlesme sona erdiginde silinir veya anonim hale getirilir.

DIGER HUKUMLER

Madde 11 - GENEL HUKUMLER

11.1. Isbu sozlesmede hukum bulunmayan hallerde Turk Borclar Kanunu hukumleri uygulanir.
11.2. Uyusmazliklarda {random.choice(CITIES)} Mahkemeleri yetkilidir.

Isbu sozlesme, {format_date_tr(baslangic)} tarihinde 2 (iki) nusna olarak duzenlenip imzalanmistir.

MUSTERI                                   DANISMAN
{musteri}                                 {danisman}
Yetkili: {musteri_yetkili}                Yetkili: {danisman_yetkili}
Imza:                                     Imza:
""",
    }


def generate_gizlilik_sozlesmesi(idx):
    """Gizlilik Sozlesmesi (NDA / Confidentiality Agreement)"""
    taraf1 = random_company()
    taraf2 = random_company()
    yetkili1 = random_person()
    yetkili2 = random_person()
    baslangic = random_date(2023, 2025)
    sure_yil = random.choice([2, 3, 5])
    konu = random.choice([
        "is birligi gorusmeleri", "ortak girisim degerlendirmesi",
        "teknoloji lisans muzakereleri", "satin alma due diligence sureci",
        "yatirim gorusmeleri", "stratejik ortaklik muzakereleri",
    ])

    return {
        "title": "GIZLILIK SOZLESMESI",
        "filename": f"gizlilik_sozlesmesi_{idx:03d}",
        "type": "gizlilik",
        "parties": [taraf1, taraf2],
        "date": baslangic,
        "content": f"""GIZLILIK SOZLESMESI (NDA)

Sozlesme No: GS-{idx:03d}/{baslangic.year}
Tanzim Tarihi: {format_date_tr(baslangic)}

TARAFLAR

Madde 1 - TARAFLAR

1.1. Taraf 1 (Ifsa Eden):
Unvan: {taraf1}
Yetkili: {yetkili1}
Adres: {random_address()}

1.2. Taraf 2 (Alan Taraf):
Unvan: {taraf2}
Yetkili: {yetkili2}
Adres: {random_address()}

(Birlikte "Taraflar" olarak anilacaktir.)

SOZLESMENIN AMACI

Madde 2 - AMAC

2.1. Isbu sozlesme, taraflar arasinda {konu} kapsaminda paylasilan gizli bilgilerin korunmasini amaclar.
2.2. Taraflar, birbirlerinin ticari, teknik, mali ve diger gizli nitelikteki bilgilerini koruma altina almak icin isbu sozlesmeyi imzalamistir.

GIZLI BILGININ TANIMI

Madde 3 - GIZLI BILGI

3.1. "Gizli Bilgi" asagidakileri kapsar (ancak bunlarla sinirli degildir):
   a) Ticari sirlar, is planlari, stratejiler,
   b) Mali veriler, fiyatlandirma bilgileri, butce detaylari,
   c) Musteri listeleri, tedarikci bilgileri, is ortakliklari,
   d) Teknik bilgiler, tasarimlar, algoritmalar, kaynak kodlari,
   e) Pazarlama stratejileri, rekabet analizleri,
   f) Calisan bilgileri ve organizasyon yapisi,
   g) Isbu sozlesmenin varligi ve icerigi.

3.2. Gizli bilgi, yazili, sozlu, elektronik veya herhangi bir formatta paylasilan bilgileri icerir.

3.3. Asagidaki bilgiler gizli bilgi kapsaminda DEGILDIR:
   a) Ifsa aninda kamuya acik olan veya sonradan alan tarafin kusuru olmaksizin kamuya acik hale gelen bilgiler,
   b) Alan tarafin ifsa oncesinde meşru olarak sahip oldugu bilgiler,
   c) Gizlilik yukumlulugu olmayan ucuncu bir taraftan meşru olarak elde edilen bilgiler,
   d) Alan tarafin gizli bilgiye basvurmaksizin bagimsiz olarak gelistirdigi bilgiler.

GIZLILIK YUKUMLULUKLERI

Madde 4 - YUKUMLULUKLER

4.1. Alan Taraf, gizli bilgileri:
   a) Kesinlikle gizli tutacak ve ucuncu kisilere ifsa etmeyecektir,
   b) Yalnizca sozlesmede belirtilen amac dogrultusunda kullanacaktir,
   c) Kendi gizli bilgilerine gosterdigi ozenden az olmamak kaydiyla koruyacaktir,
   d) Yalnizca "bilmesi gereken" personeline aciklayacak ve bu personelin gizlilik yukumluluklerini saglayacaktir.

4.2. Alan Taraf, gizli bilgileri icerenbelge ve materyallerin kopyalanmasinai, Ifsa Eden'in yazili izni olmaksizin, izin vermeyecektir.

SURE

Madde 5 - GIZLILIK SURESI

5.1. Isbu sozlesme, imza tarihinden itibaren {sure_yil} ({sure_yil} yil) sureyle gecerlidir.
5.2. Gizlilik yukumlulugu, sozlesme suresinin sona ermesinden itibaren {random.choice([2, 3, 5])} yil daha devam eder.
5.3. Ticari sirlar icin gizlilik yukumlulugu suresiz olarak devam eder.

IADE VE IMHA

Madde 6 - IADE

6.1. Sozlesmenin sona ermesi veya Ifsa Eden'in talebi uzerine, Alan Taraf tum gizli bilgi iceeren belge, kopya ve elektronik kayitlari 15 (on bes) is gunu icinde iade edecek veya imha edecektir.
6.2. Alan Taraf, imha islemini yazili olarak teyit edecektir.
6.3. Yasal zorunluluklar nedeniyle saklanan kopyalar gizlilik yukumlulugune tabi olmaya devam eder.

IHLAL VE YAPTIRIM

Madde 7 - IHLAL

7.1. Gizlilik yukumlulugunu ihlal eden taraf, diger tarafin ugradigi tum zararlari tazmin edecektir.
7.2. Ihlal durumunda, ihlal eden taraf ayrica {random_amount(100000, 1000000)} tutarinda cezai sart odemeyi kabul ve taahhut eder.
7.3. Cezai sartin odenmesi, fiili zararin talep edilmesine engel degildir.
7.4. Ihlal tehlikesi durumunda, zarar goren taraf ihtiyati tedbir talep etme hakkina sahiptir.

KVKK UYUMU

Madde 8 - KISISEL VERILER

8.1. Taraflar, paylasilan gizli bilgiler icinde kisisel veri bulunmasi halinde 6698 sayili KVKK hukumlerine uygun hareket edecektir.
8.2. Kisisel veriler, sozlesme amaci disinda islenemez ve ucuncu kisilerle paylasilamaz.
8.3. Veri ihlali durumunda, ilgili taraf 24 (yirmi dort) saat icinde diger tarafi bilgilendirecektir.

GENEL HUKUMLER

Madde 9 - DIGER

9.1. Isbu sozlesme, taraflar arasindaki gizlilik konusundaki tam mutabakati yansitir ve daha onceki tum yazili veya sozlu anlasmalarin yerine gecer.
9.2. Sozlesmede degisiklik, yalnizca taraflarin yazili mutabakatiyla yapilabilir.
9.3. Sozlesmenin herhangi bir hukumunun gecersiz sayilmasi, diger hukumlerin gecerlilgini etkilemez.
9.4. Uyusmazliklarda {random.choice(CITIES)} Mahkemeleri ve Icra Daireleri yetkilidir.

Isbu sozlesme, {format_date_tr(baslangic)} tarihinde 2 (iki) nusna olarak duzenlenip imzalanmistir.

TARAF 1 (IFSA EDEN)                      TARAF 2 (ALAN TARAF)
{taraf1}                                  {taraf2}
Yetkili: {yetkili1}                       Yetkili: {yetkili2}
Imza:                                     Imza:
""",
    }


# ---------------------------------------------------------------------------
# Contract generators map
# ---------------------------------------------------------------------------

CONTRACT_GENERATORS = {
    "kira": generate_kira_sozlesmesi,
    "hizmet": generate_hizmet_sozlesmesi,
    "is": generate_is_sozlesmesi,
    "danismanlik": generate_danismanlik_sozlesmesi,
    "gizlilik": generate_gizlilik_sozlesmesi,
}

# Distribution: 10 of each type = 50 contracts
CONTRACT_DISTRIBUTION = {
    "kira": 10,
    "hizmet": 10,
    "is": 10,
    "danismanlik": 10,
    "gizlilik": 10,
}


# ---------------------------------------------------------------------------
# Format writers
# ---------------------------------------------------------------------------

class TurkishPDF(FPDF):
    """FPDF subclass with Turkish font support."""

    def __init__(self):
        super().__init__()
        # Use built-in Helvetica; fpdf2 handles UTF-8 with unicode=True
        fonts_dir = Path(__file__).resolve().parent / "fonts"
        self.add_font("DejaVu", "", str(fonts_dir / "DejaVuSans.ttf"))
        self.add_font("DejaVu", "B", str(fonts_dir / "DejaVuSans-Bold.ttf"))
        self.set_auto_page_break(auto=True, margin=20)

    def header(self):
        pass

    def footer(self):
        self.set_y(-15)
        self.set_font("DejaVu", "", 8)
        self.cell(0, 10, f"Sayfa {self.page_no()}/{{nb}}", align="C")


def write_pdf(contract, filepath):
    """Write contract content to PDF."""
    pdf = TurkishPDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    usable_w = pdf.w - pdf.l_margin - pdf.r_margin

    lines = contract["content"].strip().split("\n")
    for line in lines:
        stripped = line.strip()
        if not stripped:
            pdf.ln(4)
            continue

        # Signature block lines (contain lots of spaces for alignment)
        if "                " in stripped:
            pdf.set_font("DejaVu", "", 9)
            pdf.multi_cell(usable_w, 5, stripped, new_x="LMARGIN", new_y="NEXT")
        # Title lines (all caps, short)
        elif stripped.isupper() and len(stripped) < 80:
            pdf.set_font("DejaVu", "B", 12)
            pdf.ln(4)
            pdf.cell(0, 8, stripped, new_x="LMARGIN", new_y="NEXT", align="C")
            pdf.ln(2)
        # Madde headers
        elif stripped.startswith("Madde "):
            pdf.set_font("DejaVu", "B", 10)
            pdf.ln(2)
            pdf.multi_cell(usable_w, 7, stripped, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        # Sub-items (a), b), etc.)
        elif stripped.startswith(("a)", "b)", "c)", "d)", "e)", "f)", "g)")):
            pdf.set_font("DejaVu", "", 9)
            pdf.set_x(pdf.l_margin + 8)
            pdf.multi_cell(usable_w - 8, 5, stripped, new_x="LMARGIN", new_y="NEXT")
        # Numbered sub-items (1., 2., etc. at beginning)
        elif len(stripped) > 2 and stripped[0].isdigit() and stripped[1] in ".)" :
            pdf.set_font("DejaVu", "", 9)
            pdf.multi_cell(usable_w, 5, stripped, new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.set_font("DejaVu", "", 9)
            pdf.multi_cell(usable_w, 5, stripped, new_x="LMARGIN", new_y="NEXT")

    pdf.output(str(filepath))


def write_docx(contract, filepath):
    """Write contract content to DOCX."""
    doc = Document()

    # Set default font
    style = doc.styles["Normal"]
    font = style.font
    font.name = "Times New Roman"
    font.size = Pt(11)

    lines = contract["content"].strip().split("\n")
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        if stripped.isupper() and len(stripped) < 80:
            p = doc.add_heading(stripped, level=1)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif stripped.startswith("Madde "):
            doc.add_heading(stripped, level=2)
        elif stripped.startswith(("a)", "b)", "c)", "d)", "e)", "f)", "g)")):
            p = doc.add_paragraph(stripped, style="List Bullet")
        else:
            doc.add_paragraph(stripped)

    doc.save(str(filepath))


def write_udf(contract, filepath):
    """Write contract content to UDF format (ZIP containing content.xml)."""
    root = ET.Element("document")
    root.set("version", "1.0")
    root.set("format", "udf")

    meta = ET.SubElement(root, "metadata")
    ET.SubElement(meta, "title").text = contract["title"]
    ET.SubElement(meta, "date").text = format_date_tr(contract["date"])
    ET.SubElement(meta, "type").text = contract["type"]
    if contract["parties"]:
        parties_el = ET.SubElement(meta, "parties")
        for p in contract["parties"]:
            ET.SubElement(parties_el, "party").text = p

    content_el = ET.SubElement(root, "content")
    content_el.text = contract["content"]

    xml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)

    with zipfile.ZipFile(str(filepath), "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.xml", xml_bytes)


# ---------------------------------------------------------------------------
# Email generator
# ---------------------------------------------------------------------------

EMAIL_TEMPLATES = [
    # (subject_template, body_template, is_reply)
    (
        "Sozlesme Incelemesi - {contract_type} ({contract_no})",
        """Sayin {lawyer},

{contract_no} numarali {contract_type_tr} ile ilgili incelemenizi talep ediyorum.

Sozlesme taraflari: {party1} ve {party2}
Sozlesme tarihi: {date}

Ozellikle asagidaki konularda gorusunuzu almak istiyorum:
- {concern1}
- {concern2}
- KVKK uyumlulugu acisindan degerlendirilmesi

En kisa surede donus yapabilirseniz memnun olurum.

Saygilarimla,
{client}""",
        False,
    ),
    (
        "Re: Sozlesme Incelemesi - {contract_type} ({contract_no})",
        """Sayin {client},

{contract_no} numarali {contract_type_tr} incelemesini tamamladim.

Tespit ve onerilerim:

1. {finding1}
2. {finding2}
3. KVKK acisindan: {kvkk_finding}

Sozlesmenin genel olarak {overall_assessment} oldugunu degerlendiriyorum.
{recommendation}

Detaylari gorusmek icin musait oldugunuz bir zamani belirlerseniz, toplanti ayarlayabiliriz.

Saygilarimla,
Av. {lawyer}""",
        True,
    ),
    (
        "Acil - {contract_type} Tadili ({contract_no})",
        """Sayin {lawyer},

{party2} tarafindan {contract_no} numarali sozlesme icin degisiklik talepleri geldi.

Talep edilen degisiklikler:
- {amendment1}
- {amendment2}

Bu degisiklikleri {deadline} tarihine kadar sonuclandirmamiz gerekiyor.
Lutfen degisiklik taleplerini inceleyip gorusunuzu bildirir misiniz?

Saygilarimla,
{client}""",
        False,
    ),
    (
        "Re: Acil - {contract_type} Tadili ({contract_no})",
        """Sayin {client},

Degisiklik taleplerini inceledim:

{amendment1} konusu: {amendment_assessment1}
{amendment2} konusu: {amendment_assessment2}

Onerilerim:
- {counter_proposal1}
- {counter_proposal2}

Karsi tarafa sunulmak uzere tadil metnini hazirliyorum. Yarin saat 14:00'e kadar taslagi size iletirim.

Saygilarimla,
Av. {lawyer}""",
        True,
    ),
    (
        "{contract_type} - Fesih Bildirimi ({contract_no})",
        """Sayin {lawyer},

{party2} ile aramizda bulunan {contract_no} numarali {contract_type_tr} feshetmek istiyoruz.

Fesih gerekceleri:
- {termination_reason1}
- {termination_reason2}

Sozlesmedeki fesih kosullarini ve olasi risklerini degerlendirip bize yol gosterebilir misiniz?

Ozellikle cezai sart ve tazminat konularinda bilgilendirilmek istiyoruz.

Saygilarimla,
{client}""",
        False,
    ),
    (
        "Re: {contract_type} - Fesih Bildirimi ({contract_no})",
        """Sayin {client},

Fesih konusundaki talebinizi inceledim. Sozlesmenin ilgili maddelerini degerlendirdim:

1. Fesih hakki: {termination_right}
2. Ihbar suresi: {notice_period}
3. Cezai sart: {penalty_clause}
4. Tazminat riski: {compensation_risk}

Degerlenirmem:
{termination_assessment}

Onayiniz halinde fesih bildirimi metnini hazirlayabilirim.

Saygilarimla,
Av. {lawyer}""",
        True,
    ),
    (
        "KVKK Uyumluluk - {contract_type} ({contract_no})",
        """Sayin {lawyer},

{contract_no} numarali {contract_type_tr} KVKK acisindan incelenmesi gerekiyor.

Sozlesme kapsaminda islenen kisisel veriler:
- {pii_type1}
- {pii_type2}
- {pii_type3}

Veri Koruma Kurulu'nun son duzenlmeleri isiginda sozlesmenin KVKK uyumlulugunun degerlendirilmesini rica ederim.

Saygilarimla,
{client}""",
        False,
    ),
    (
        "Re: KVKK Uyumluluk - {contract_type} ({contract_no})",
        """Sayin {client},

KVKK incelemesini tamamladim. Bulgularim:

1. Veri isleme amaci: {data_purpose}
2. Acik riza gerekliligi: {consent_required}
3. Veri guvenligi tedbirleri: {security_measures}
4. Ucuncu taraf paylasimi: {third_party}

Eksiklikler ve oneriler:
- {kvkk_recommendation1}
- {kvkk_recommendation2}

Sozlesmeye eklenecek KVKK maddelerini hazirladim, ekte sunuyorum.

Saygilarimla,
Av. {lawyer}""",
        True,
    ),
    (
        "Yeni Sozlesme Talebi - {contract_type}",
        """Sayin {lawyer},

{party2} ile yeni bir {contract_type_tr} hazirlamamiz gerekiyor.

Temel sartlar:
- Sure: {duration}
- Bedel: {amount}
- Ozel kosullar: {special_condition}

Lutfen sozlesme taslagi hazirlayip bize iletir misiniz?

Saygilarimla,
{client}""",
        False,
    ),
    (
        "Re: Yeni Sozlesme Talebi - {contract_type}",
        """Sayin {client},

Sozlesme taslgini hazirladim. Ekte sunuyorum.

Taslagin onemli noktalari:
- {draft_point1}
- {draft_point2}
- {draft_point3}

KVKK maddeleri de sozlesmeye dahil edilmistir.

Taslagi inceleyip degisiklik taleplerinizi iletirseniz, nihai halini hazirlayabilirim.

Saygilarimla,
Av. {lawyer}""",
        True,
    ),
]

CONCERNS = [
    "Fesih kosullarinin agirliginin degerlendirilmesi",
    "Cezai sart maddelerinin piyasa standartlarina uygunlugu",
    "Rekabet yasagi maddesinin kapsami ve suresi",
    "Sorumluluk sinirlamasinin yeterliligi",
    "Fikri mulkiyet haklari devri konusu",
    "Gizlilik maddesinin kapsami",
    "Ucret artis mekanizmasinin uygunlugu",
    "Fesih durumunda tazminat hesaplamasi",
    "Garanti ve taahhutlerin kapsami",
    "Mucbir sebep maddesinin yeterliligi",
    "Uyusmazlik cozum mekanizmasi tercihi",
    "Depozito iade sartlarinin netlestirilmesi",
]

FINDINGS = [
    "Fesih maddesi, taraflar arasinda dengesiz bir hak dagilimine yol aciyor",
    "Cezai sart miktari piyasa standartlarinin uzerinde; indirim talep edilmesini oneriyorum",
    "Rekabet yasagi suresi ve cografi kapsami makul sinirlarda",
    "Sorumluluk sinirlamasi maddesi eksik; toplam sozlesme bedeliyle sinirlandirilmali",
    "Fikri mulkiyet devir maddesi belirsiz; kapsaminin netlestirilmesi gerekiyor",
    "Gizlilik suresi yeterli ancak cezai sart miktari dusuk",
    "Kira artis mekanizmasi TUFE'ye endeksli; yasal sinirlar icinde",
    "Ihbar suresi yasal asgari sinirin altinda; duzeltilmesi gerekli",
    "Garanti maddesi standart; ek garanti talep edilebilir",
    "Mucbir sebep tanimi dar; salgin ve siber saldiri gibi guncel riskleri de kapsamali",
]

KVKK_FINDINGS = [
    "Acik riza metni sozlesmeye dahil edilmeli",
    "Veri isleme envanteri guncellenmeli",
    "Ucuncu taraf veri paylasimi icin ayri sozlesme gerekli",
    "Veri saklama suresi belirlenmeli ve sozlesmeye eklenmeli",
    "Veri ihlal bildirim proseduru tanimlanmali",
    "Calisan aydinlatma metni guncellenmeli",
    "Cross-border veri aktarimi icin gerekli tedbirler alinmali",
    "Veri sorumlusu/veri isleyen ayrimi netlestirilmeli",
]

OVERALL_ASSESSMENTS = [
    "genel olarak kabul edilebilir duzeyde",
    "bazi onemli degisiklikler gerektiren",
    "iyi hazirlanmis ve dengeli",
    "revizyona ihtiyac duyan",
    "standart piyasa kosullarina uygun",
]

RECOMMENDATIONS = [
    "Imzalanmadan once belirttigim degisikliklerin yapilmasini tavsiye ederim.",
    "Kucuk duzeltmeler sonrasinda imzalanabilir.",
    "Karsi tarafla muzakere edilmesi gereken kritik noktalar var.",
    "Mevcut haliyle imzalanmasi uygun degildir; detayli revizyon gerekli.",
    "Genel olarak uygun; yalnizca KVKK maddelerinin eklenmesi gerekiyor.",
]

PII_TYPES = [
    "Calisan kimlik bilgileri (TC, adres, telefon)",
    "Musteri iletisim bilgileri",
    "Banka hesap bilgileri",
    "Saglik verileri",
    "Ceza mahkumiyeti bilgileri",
    "Biyometrik veriler",
    "Lokasyon verileri",
    "IP adresi ve dijital iz bilgileri",
]

AMENDMENT_ITEMS = [
    "Kira bedeli artis oraninin degistirilmesi",
    "Sozlesme suresinin uzatilmasi",
    "Cezai sart miktarinin dusurulmesi",
    "Gizlilik kapsaminin genisletilmesi",
    "Odeme vadesinin uzatilmasi",
    "Rekabet yasagi suresinin kisaltilmasi",
    "Ek hizmet kalemlerinin sozlesmeye dahil edilmesi",
    "Sorumluluk sinirinin yukseltilmesi",
    "Fesih ihbar suresinin degistirilmesi",
    "KVKK maddelerinin guncellenmesi",
]

CONTRACT_TYPE_TR = {
    "kira": "kira sozlesmesi",
    "hizmet": "hizmet sozlesmesi",
    "is": "is sozlesmesi",
    "danismanlik": "danismanlik sozlesmesi",
    "gizlilik": "gizlilik sozlesmesi",
}

LAWYER_NAMES = [
    "Kemal Yilmaz", "Selin Demir", "Murat Ozturk", "Ayse Sahin",
    "Burak Arslan", "Elif Kaya", "Tolga Celik", "Pinar Dogan",
]

CLIENT_NAMES = [
    "Ahmet Aksoy", "Fatma Korkmaz", "Hasan Polat", "Zeynep Ozkan",
    "Emre Gunes", "Merve Tekin", "Serkan Koc", "Derya Kurt",
]


def generate_email(idx, contracts):
    """Generate a synthetic email thread (.eml) about a contract."""
    contract = random.choice(contracts)
    template_idx = random.randrange(0, len(EMAIL_TEMPLATES), 2)  # Pick a pair (question + reply)
    template = EMAIL_TEMPLATES[template_idx]
    reply_template = EMAIL_TEMPLATES[template_idx + 1] if template_idx + 1 < len(EMAIL_TEMPLATES) else None

    lawyer = random.choice(LAWYER_NAMES)
    client = random.choice(CLIENT_NAMES)
    contract_no = f"{contract['type'].upper()[:2]}-{random.randint(1,50):03d}/{contract['date'].year}"
    contract_type = contract["type"].upper()
    contract_type_tr = CONTRACT_TYPE_TR[contract["type"]]
    party1 = contract["parties"][0] if contract["parties"] else "Taraf 1"
    party2 = contract["parties"][1] if len(contract["parties"]) > 1 else "Taraf 2"
    date_str = format_date_tr(contract["date"])

    replacements = {
        "lawyer": lawyer,
        "client": client,
        "contract_no": contract_no,
        "contract_type": contract_type,
        "contract_type_tr": contract_type_tr,
        "party1": party1,
        "party2": party2,
        "date": date_str,
        "concern1": random.choice(CONCERNS),
        "concern2": random.choice(CONCERNS),
        "finding1": random.choice(FINDINGS),
        "finding2": random.choice(FINDINGS),
        "kvkk_finding": random.choice(KVKK_FINDINGS),
        "overall_assessment": random.choice(OVERALL_ASSESSMENTS),
        "recommendation": random.choice(RECOMMENDATIONS),
        "amendment1": random.choice(AMENDMENT_ITEMS),
        "amendment2": random.choice(AMENDMENT_ITEMS),
        "amendment_assessment1": random.choice(FINDINGS),
        "amendment_assessment2": random.choice(FINDINGS),
        "counter_proposal1": random.choice(RECOMMENDATIONS),
        "counter_proposal2": random.choice(RECOMMENDATIONS),
        "deadline": format_date_tr(contract["date"] + timedelta(days=random.randint(7, 30))),
        "termination_reason1": random.choice(CONCERNS),
        "termination_reason2": random.choice(CONCERNS),
        "termination_right": random.choice(["Sozlesmenin 10. maddesi uyarinca fesih hakkiniz mevcut", "Hakli nedenle fesih kosullari olusmaktadir"]),
        "notice_period": random.choice(["30 gun", "60 gun", "15 is gunu"]),
        "penalty_clause": random.choice(["Sozlesme bedelinin %20'si", "100.000 TL cezai sart", "Cezai sart maddesi bulunmamaktadir"]),
        "compensation_risk": random.choice(["Dusuk", "Orta", "Yuksek"]),
        "termination_assessment": random.choice(RECOMMENDATIONS),
        "pii_type1": random.choice(PII_TYPES),
        "pii_type2": random.choice(PII_TYPES),
        "pii_type3": random.choice(PII_TYPES),
        "data_purpose": random.choice(["Sozlesmenin ifasi", "Yasal zorunluluk", "Mesru menfaat"]),
        "consent_required": random.choice(["Evet, acik riza alinmali", "Hayir, yasal dayanak mevcut"]),
        "security_measures": random.choice(["Yeterli", "Eksik - ek tedbirler gerekli"]),
        "third_party": random.choice(["Paylasim yok", "Paylasim var - sozlesme gerekli"]),
        "kvkk_recommendation1": random.choice(KVKK_FINDINGS),
        "kvkk_recommendation2": random.choice(KVKK_FINDINGS),
        "duration": random.choice(["12 ay", "24 ay", "6 ay", "36 ay"]),
        "amount": random_amount(10000, 500000),
        "special_condition": random.choice(["Performans bazli bonus", "Otomatik yenileme maddesi", "Rekabet yasagi"]),
        "draft_point1": random.choice(FINDINGS),
        "draft_point2": random.choice(FINDINGS),
        "draft_point3": random.choice(FINDINGS),
    }

    subject = template[0].format(**replacements)
    body = template[1].format(**replacements)

    email_date = contract["date"] + timedelta(days=random.randint(1, 60))
    client_email = client.lower().replace(" ", ".") + "@example.com"
    lawyer_email = lawyer.lower().replace(" ", ".") + "@hukukburosu.com.tr"

    # Create initial email
    msg = MIMEMultipart()
    msg["From"] = f"{client} <{client_email}>"
    msg["To"] = f"Av. {lawyer} <{lawyer_email}>"
    msg["Subject"] = subject
    msg["Date"] = formatdate(timeval=(email_date - datetime(1970, 1, 1)).total_seconds(), localtime=False)
    msg["Message-ID"] = make_msgid(domain="example.com")
    msg.attach(MIMEText(body, "plain", "utf-8"))

    # If there's a reply, create a reply email instead (50% chance)
    if reply_template and random.random() > 0.5:
        reply_subject = reply_template[0].format(**replacements)
        reply_body = reply_template[1].format(**replacements)
        reply_date = email_date + timedelta(days=random.randint(1, 5))

        reply_msg = MIMEMultipart()
        reply_msg["From"] = f"Av. {lawyer} <{lawyer_email}>"
        reply_msg["To"] = f"{client} <{client_email}>"
        reply_msg["Subject"] = reply_subject
        reply_msg["Date"] = formatdate(timeval=(reply_date - datetime(1970, 1, 1)).total_seconds(), localtime=False)
        reply_msg["Message-ID"] = make_msgid(domain="hukukburosu.com.tr")
        reply_msg["In-Reply-To"] = msg["Message-ID"]
        reply_msg["References"] = msg["Message-ID"]
        reply_msg.attach(MIMEText(reply_body, "plain", "utf-8"))
        return reply_msg

    return msg


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def download_dejavu_fonts():
    """Download DejaVu fonts for PDF generation if not present."""
    fonts_dir = Path(__file__).resolve().parent / "fonts"
    fonts_dir.mkdir(exist_ok=True)

    regular = fonts_dir / "DejaVuSans.ttf"
    bold = fonts_dir / "DejaVuSans-Bold.ttf"

    if regular.exists() and bold.exists():
        return

    print("Downloading DejaVu fonts for Turkish PDF support...")
    import urllib.request

    base_url = "https://github.com/dejavu-fonts/dejavu-fonts/raw/main/src/DejaVuSans"
    for font_file, url_suffix in [
        (regular, "https://github.com/dejavu-fonts/dejavu-fonts/raw/version_2_37/ttf/DejaVuSans.ttf"),
        (bold, "https://github.com/dejavu-fonts/dejavu-fonts/raw/version_2_37/ttf/DejaVuSans-Bold.ttf"),
    ]:
        if not font_file.exists():
            print(f"  Downloading {font_file.name}...")
            urllib.request.urlretrieve(url_suffix, str(font_file))
            print(f"  Saved to {font_file}")


def main():
    random.seed(42)  # Reproducible output

    CONTRACTS_DIR.mkdir(parents=True, exist_ok=True)
    EMAILS_DIR.mkdir(parents=True, exist_ok=True)

    # Download fonts for PDF
    download_dejavu_fonts()

    # Generate contracts
    contracts = []
    idx = 1
    format_assignments = []

    # Pre-assign formats: ensure mix of PDF, DOCX, UDF
    for contract_type, count in CONTRACT_DISTRIBUTION.items():
        for i in range(count):
            # Rotate formats: every contract gets 1-2 formats
            if i < 4:
                formats = ["pdf"]
            elif i < 7:
                formats = ["docx"]
            elif i < 9:
                formats = ["udf"]
            else:
                formats = ["pdf", "docx"]  # Some get both
            format_assignments.append((contract_type, formats))

    random.shuffle(format_assignments)

    print(f"Generating {len(format_assignments)} contracts...")
    for contract_type, formats in format_assignments:
        generator = CONTRACT_GENERATORS[contract_type]
        contract = generator(idx)
        contracts.append(contract)

        for fmt in formats:
            filename = contract["filename"]
            if fmt == "pdf":
                filepath = CONTRACTS_DIR / f"{filename}.pdf"
                write_pdf(contract, filepath)
            elif fmt == "docx":
                filepath = CONTRACTS_DIR / f"{filename}.docx"
                write_docx(contract, filepath)
            elif fmt == "udf":
                filepath = CONTRACTS_DIR / f"{filename}.udf"
                write_udf(contract, filepath)

            print(f"  [{idx:03d}] {filepath.name}")

        idx += 1

    # Generate emails
    print(f"\nGenerating 100 emails...")
    for i in range(1, 101):
        email_msg = generate_email(i, contracts)
        filepath = EMAILS_DIR / f"email_{i:03d}.eml"
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(email_msg.as_string())
        if i % 20 == 0:
            print(f"  {i}/100 emails generated")

    # Summary
    pdf_count = len(list(CONTRACTS_DIR.glob("*.pdf")))
    docx_count = len(list(CONTRACTS_DIR.glob("*.docx")))
    udf_count = len(list(CONTRACTS_DIR.glob("*.udf")))
    eml_count = len(list(EMAILS_DIR.glob("*.eml")))

    print(f"\nDone!")
    print(f"  Contracts: {pdf_count} PDF, {docx_count} DOCX, {udf_count} UDF")
    print(f"  Emails: {eml_count} .eml files")
    print(f"  Output: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
