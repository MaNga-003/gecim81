# Gıda ve su fiyatı

Bu belge `gecim81/market.py` modülünün ne yaptığını, hangi kararların verildiğini ve sonucun nerede zayıf olduğunu anlatır.
Çıktılar `data/gida_fiyat.csv` (hesaba girer), `data/gida_fiyat_detay.csv` (P25, P75, n, il sayısı), `data/gida_fiyat_il.csv`
(il x kalem ortancası, hesaba GİRMEZ) ve `data/gida_fiyat_atilan.csv` (atılan satırların nedeni) dosyalarıdır.
Çekim tarihi 2026-12-20. Yeniden üretim: `.venv/Scripts/python.exe -m gecim81.market` (aynı gün için ham önbellekten, ağsız).

## 1. Yöntem

1. **Kaynak.** marketfiyati.org.tr (TCMB ve TÜBİTAK BİLGEM'in market fiyatı platformu) açık JSON API'si:
   `nearest` (il merkezine en yakın şubeler) ve `search` (anahtar kelime ile ürün ve şube fiyatları). API belgelenmemiştir;
   yanıt biçimi örnek yanıtlardan çıkarıldı. Hazır "gıda fiyat endeksi" ya da yaşam maliyeti rakamı hesaba girmez.
2. **Örneklem.** 16 il (İstanbul, Ankara, İzmir, Bursa, Edirne, Antalya, Adana, Konya, Kayseri, Samsun, Trabzon, Erzurum, Ağrı, Van,
   Diyarbakır, Gaziantep). Gerekçe `config/market_esleme.yaml` içinde: üç metropol, her coğrafi bölgeden en az bir il, doğu ve küçük
   iller. Her ilin merkez koordinatı `data/il_merkez.csv` (kaynak Wikidata). Her il için merkeze en yakın en çok 60 şube
   (zincir başına en çok 10) kullanılır.
3. **Arama.** `config/sepet.yaml`'daki 30 gıda kalemi için `config/market_esleme.yaml`'daki arama kelimeleri, sayfalanarak.
   Toplam 2.005 ham yanıt `data/ham/market/2026-12-20/<plaka>/` altında saklıdır; aynı gün yeniden çalıştırma ağa gitmez.
   Nezaket: genel tarayıcı kimliği (kişisel bilgi ya da proje adı yok), ardışık ağ istekleri arası en az 1,2 sn, en çok 3 deneme
   (yalnızca bağlantı hatası ve 5xx), art arda 6 başarısız istekte durur (engellenirsen aşmaya çalışmaz).
   Erişim denetimi (`gecim81/market.py`, `RobotsDenetcisi`): bir alan adına (API ana makinesi, Wikidata SPARQL ana makinesi) İLK
   istekten önce robots.txt okunur; yasaklı yola istek atılmaz (`RobotsYasagiHatasi`). 429 yanıtı ya da HTML (captcha/engel sayfası)
   yanıtı alınırsa yeniden denenmez ve aşılmaz: `EngellendiHatasi` ile durulur (robots.txt isteği 429 verirse de aynı). Testler:
   `tests/test_market.py`. Bu oturumda
   önbellekte eksik yoktu; ağ isteği yapılmadı.
4. **Süzme.** Her ürün satırı (ürün x şube) sırayla şu kapılardan geçer: ilgisiz (dahil/hariç desenleri ve kategori) → paket boyutu
   ayrıştırılamadı → birim uyuşmazlığı → gramaj çelişkisi (API alanı ile başlık %2'den fazla ayrışırsa) → paket aralığı dışı →
   API'nin kendi birim fiyatından %2'den fazla sapma → makul aralık dışı (ayrıştırma hatası sigortası) → fiyat damgası 7 günden eski.
   Atılan her satır nedeniyle `gida_fiyat_atilan.csv` içinde sayılır. 33.432 satırdan 12.622'si kaldı (19.654 ilgisiz, 987 paket
   dışı, 153 gramaj ayrıştırılamadı, 13 makul dışı, 3 birim uyuşmaz).
5. **Birim fiyat.** Fiyat ÷ paket boyutu (kg, L ya da adet; birim `config/sepet.yaml` ile aynı). Fiyat, rafta ödenen güncel fiyattır
   (indirimliyse indirimli). Her 'ok' satırda birim fiyatın API'nin kendi birim fiyatıyla %2 içinde aynı olduğu testle ölçülür
   (marul hariç, aşağıya bakın).
6. **Toplulaştırma.** Gözlem birimi (il, ürün, zincir): aynı zincirin şubeleri arasında ortanca. Ulusal fiyat bu gözlemlerin
   **ortancasıdır**; P25, P75, gözlem sayısı (n) ve il sayısı yanında yazılır. Ortalama kullanılmaz (aykırı değere duyarlıdır).
7. **Kapsam kapısı.** Her kalem için n en az 10 ve en az 10 ilde gözlem şarttır; yoksa CSV yazılmaz, modül hata verir.
   Eşikler gevşetilmedi; bu çalıştırmada hepsi karşılandı (en zayıflar: marul n=29, 15 il; balık n=31, 11 il).
8. **Su.** Büyükşehir su idarelerinin resmi tarife sayfalarından ilk kademe konut su + atıksu birim fiyatı
   (`config/su_tarifeleri.yaml`, her satırda kaynak URL ve tarife tarihi). KDV (su %1, atıksu %10) eklenir; ulusal su fiyatı
   8 idarenin tutarlarının ortancasıdır: **64,64 TL/m3**. Üç idare bu oturumda sayfasından yeniden doğrulandı (İSKİ 45,17+22,55;
   ASKİ 40,05+20,03; BUSKİ 42,81+21,41); sekiz URL'nin hepsi HTTP 200 verdi.

## 2. Sonuç tablosu

Ulusal ortanca, P25-P75, gözlem sayısı (n; ürün x il x zincir), il sayısı, farklı ürün ve zincir sayısı, sepetteki aylık miktar
ve aylık TL.

| id | birim | ortanca | P25 | P75 | n | il | ürün | zincir | aylık miktar | TL/ay |
|---|---|---|---|---|---|---|---|---|---|---|
| sut | L | 65,95 | 54,95 | 76,95 | 759 | 16 | 60 | 7 | 7,3 | 481 |
| yogurt | kg | 89,20 | 76,33 | 108,25 | 555 | 16 | 62 | 7 | 6,08 | 542 |
| beyaz_peynir | kg | 349,00 | 310,00 | 425,00 | 898 | 16 | 94 | 7 | 1,83 | 639 |
| yumurta | adet | 7,00 | 4,97 | 7,90 | 254 | 16 | 68 | 7 | 21,7 | 152 |
| balik | kg | 269,90 | 219,00 | 364,90 | 31 | 11 | 13 | 2 | 2,39 | 645 |
| kirmizi_et | kg | 697,50 | 649,00 | 825,00 | 261 | 16 | 25 | 7 | 1,3 | 907 |
| tavuk | kg | 149,95 | 129,95 | 160,00 | 366 | 16 | 81 | 7 | 2,15 | 322 |
| kuru_fasulye | kg | 99,95 | 89,00 | 187,95 | 277 | 16 | 32 | 7 | 0,22 | 22 |
| nohut | kg | 99,00 | 62,50 | 125,95 | 286 | 16 | 33 | 7 | 0,22 | 22 |
| mercimek | kg | 89,50 | 49,50 | 109,95 | 364 | 16 | 33 | 7 | 0,22 | 20 |
| kuruyemis | kg | 993,33 | 993,33 | 1142,50 | 106 | 16 | 11 | 6 | 0,46 | 457 |
| ekmek | kg | 198,94 | 100,75 | 220,00 | 259 | 16 | 37 | 6 | 4,56 | 907 |
| pirinc | kg | 99,97 | 79,80 | 149,97 | 1117 | 16 | 93 | 7 | 0,68 | 68 |
| bulgur | kg | 45,00 | 38,00 | 66,95 | 613 | 16 | 55 | 7 | 0,38 | 17 |
| makarna | kg | 59,50 | 43,00 | 83,90 | 2237 | 16 | 128 | 7 | 0,68 | 40 |
| marul | kg | 319,67 | 233,17 | 331,67 | 29 | 15 | 3 | 4 | 1,3 | 416 |
| salatalik | kg | 119,00 | 119,00 | 169,00 | 121 | 16 | 3 | 6 | 1,3 | 155 |
| yesil_biber | kg | 109,00 | 99,00 | 119,95 | 149 | 16 | 7 | 7 | 1,3 | 142 |
| domates | kg | 89,72 | 89,00 | 99,95 | 180 | 16 | 7 | 7 | 2,61 | 234 |
| havuc | kg | 49,90 | 45,00 | 99,71 | 57 | 16 | 2 | 6 | 2,61 | 130 |
| kuru_sogan | kg | 35,90 | 35,00 | 39,50 | 92 | 16 | 5 | 7 | 1,63 | 59 |
| lahana | kg | 29,90 | 29,90 | 39,50 | 40 | 16 | 1 | 4 | 1,63 | 49 |
| patates | kg | 35,00 | 34,50 | 35,90 | 83 | 16 | 5 | 6 | 1,37 | 48 |
| elma | kg | 69,00 | 59,00 | 69,90 | 272 | 16 | 18 | 7 | 3,8 | 262 |
| portakal | kg | 34,90 | 29,00 | 35,90 | 183 | 16 | 10 | 7 | 3,8 | 133 |
| muz | kg | 104,00 | 87,00 | 114,90 | 139 | 16 | 2 | 7 | 2,53 | 263 |
| aycicek_yagi | L | 109,50 | 95,80 | 125,00 | 809 | 16 | 62 | 7 | 0,58 | 64 |
| zeytinyagi | L | 369,36 | 275,00 | 439,95 | 774 | 16 | 73 | 7 | 0,58 | 214 |
| seker | kg | 53,32 | 49,98 | 59,95 | 602 | 16 | 44 | 7 | 1,06 | 57 |
| cay | kg | 358,00 | 295,00 | 439,95 | 709 | 16 | 53 | 7 | 0,3 | 107 |
| su | m3 | 64,64 | | | 8 idare | | | | | |

**Aylık gıda TL'si (ulusal, il fiyat endeksi uygulanmadan): 7.573 TL.** `sepet.il_sepeti` bunu kabul eder ve il endeksiyle
çarpar; 2026-12-20 verisiyle (geçici kira tablosuyla, kalıcı değil) gıda satırı İstanbul 7.989, Ankara 7.406, Ağrı 7.491 TL çıktı.

**Sepetin günlük enerjisi: 2.263 kcal** (hedef 2.200; fark %+2,9). Hesap sepetin miktarlarından ve kalem başına yaklaşık
kcal/100 g sabitlerinden yapılır (USDA FoodData Central tipik değerlerinden yuvarlanmış; balık ve tavukta yenilebilir pay
%55 ve %65; testte `KCAL_100G`). Bu ölçüm fiyattan bağımsızdır ve `tests/test_market.py` içinde hedefin %85-%115'i içinde
kalması şart koşulur.

Büyüklük karşılaştırması (yalnızca karşılaştırma, hesaba girmez): `docs/ARASTIRMA.md`'ye göre 2025 TÜİK HBS'de hane başı aylık
64.104 TL harcamanın %17,3'ü ≈ 11.090 TL gıda, ortalama hane ~3,1 kişi → kişi başı kabaca 3.600 TL. Bu projenin normatif sepeti
(7.573 TL, Aralık 2026 fiyatı) bunun yaklaşık 2,1 katıdır. Fark iki kaynaktan gelir: fiyat düzeyi bir yıl ileridir (kesin enflasyon
düzeltmesi yapılmadı) ve sepet TÜBER'e göre sağlıklı beslenme desenidir (günde 1 porsiyon peynir, haftada 2 balık, fındık, taze
sebze-meyve); HBS'deki gerçek tüketim bundan düşük ve sağlıksızdır. Normatif sepet bu yüzden "minimum" değil "yeterli ve sağlıklı"
sepetidir; bu proje kararıdır.

## 3. Eşleşme gözden geçirmesi (bu oturumda yapılan düzeltmeler)

Her kalemde eşleşen ürün adları ürün bazında incelendi (ürün başına ortanca birim fiyat, kaç ilde, kaç gözlem). Yanlış ya da sepetin
tanımına uymayan eşleşmeler `config/market_esleme.yaml` kuralına bağlandı ve her biri için `tests/test_market.py` içinde
gerçek ham yanıttan seçilmiş ürünlerle test var; ayrıca tüm 'ok' satırlarda yasak ifade taranır.

| Kalem | Bulgu | Kural |
|---|---|---|
| sut | 'Yağsız' ve %0,1-%0,5 yağlı süt (32-37 TL/L, yaklaşık 150 gözlem) 'yarım yağlı' sepet tanımına uymuyordu; 'İçme Sütü' adlı Migros ürünleri (%3 yağlı) kaçıyordu | `yagsiz` ve `0,x yağlı` hariç; 'içme sütü' dahil. Ortanca 62,50 → 65,95 |
| yogurt | 'Babymix' (bebek, 4x100 g) ve sarımsaklı yoğurt karışıyordu | `babymix`, `sarimsak` hariç |
| ekmek | Peksimet (galeta türü), 'sütlü' ve 'puf' ekmek (tatlı) karışıyordu | `peksimet`, `sutlu`, `puf` hariç |
| balik | Dondurulmuş ve 'temizlenmiş' balık (398-528 TL/kg) ortancayı belirliyordu; sepet "temizlenmemiş, taze" der ve miktarı temizlenmemiş ağırlıktır | `temizlenmis`, `dondur`, `donuk` hariç. Ortanca 398 → 269,9; il sayısı 15 → 11 |
| tavuk | Donuk piliç (65-85 TL/kg) ortancayı aşağı çekiyordu; sepet "taze" der | `donuk`, `dondur`, `iqf` hariç. Ortanca 135 → 149,95 |
| kuruyemis | Kavrulmuş ve kıyılmış fındık içi karışıyordu; sepet "çiğ" der | `kavrulmus`, `kiyilmis` hariç. Ortanca 1.033 → 993 |
| marul | Platform marulu **baş olarak** satar; kg fiyatı yoktu (yalnızca ıspanak 1 kg, 3 ilde 4 gözlem; kapıdan geçemedi) | Aşağıdaki "marul varsayımı" |

Gözden geçirilip **değiştirilmeyenler** (bilinçli): peynirde 'olgunlaştırılmış' ve 'süzme' beyaz peynir (Türkiye'de ambalajlı beyaz
peynirin olağan türleri; fiyat uçlarını P25-P75 gösterir), kırmızı ette dondurulmuş kıyma (sepet kırmızı et için taze şartı koymaz),
ekmekte dilimli tost ekmeği (platformda başka ekmek yok, bkz. sınırlar), zeytinyağında küçük şişe gurme ürünler (paket aralığı
dışındakiler atılır, kalanların ortancası etkilenmez), makarna ve pirinçte ithal premium markalar (ortanca dayanıklıdır). Peynir
kuralındaki `surme` deseni 'süzme' yazımından farklıdır ve hiçbir ürünle eşleşmez; zararsızdır, gözden geçirilirken fark edildi.

### Marul varsayımı (zayıf nokta)

Marul kalemi (`config/sepet.yaml`: "marul ya da ıspanak", 1,3 kg/ay) platformda kg ile bulunmaz. `adet_kg: 0,30` ile "Marul 1 Adet"
ve "Göbek Marul 1 Adet" 0,30 kg'a çevrilir. 0,30 kg **gözlem değil varsayımdır**; tek dayanak yemek.com tarifinde "yarım demet marul
150 g" ifadesidir. Migros ürün sayfası ve Tarım Bakanlığı marul broşürü baş ağırlığı vermedi, resmi kaynak bulunamadı. Kalemin
payı aylık 416 TL (gıdanın %5,5'i). Duyarlılık: baş ağırlığı 0,39 kg alınırsa toplam gıda 7.573 → 7.477 TL; 0,21 kg alınırsa adetli
gözlemler paket alt sınırının (0,30 kg) altında kalıp düşer ve ortanca ıspanağa kayar (toplam 7.274 TL), yani sonuç ağırlık
varsayımına ve ıspanak gözlemlerine duyarlıdır. Çözüm: resmi bir baş ağırlığı bulunursa `adet_kg` güncellenir.

Kalemin dayanağı: 29 gözlemin 25'i yalnızca iki adetli üründür ('Göbek Marul 1 Adet' 15, 'Marul 1 Adet' 10 gözlem); kg ile satılan tek
ürün 'Ispanak 1 Kg' yalnızca 4 gözlem ve **3 il**dir (önceki taslakta '16 il' yazıyordu, yanlıştı). Ispanak ortancası 89,93 TL/kg,
marul kalemi 319,67 TL/kg; ikisi aynı "yeşil yapraklı" grubundadır ve fark 3,6 katıdır. Bu yüzden kalem **varsayım** etiketini
taşır: etiket `config/market_esleme.yaml` içindeki `kaynak_notu` ile `data/gida_fiyat.csv` 'kaynak' sütununa yazılır (testle
korunur) ve alt sınır senaryoları aşağıdaki "Kalem duyarlılığı" tablosundadır. Fiyatın kendisi değiştirilmedi (ürün kararı).

## 4. Duyarlılık: kurallar ve ortanca seçimi

Aylık ulusal gıda TL'si, kural değiştikçe (ham önbellekten, ağsız yeniden hesapla):

| Varyant | Aylık gıda TL |
|---|---|
| Taban (bu belgedeki kurallar) | 7.573 |
| Dondurulmuş ve temizlenmiş balık/tavuk dahil | 7.847 |
| Kavrulmuş fındık dahil | 7.591 |
| Yağsız ve %0,1-0,5 yağlı süt dahil | 7.544 |
| Gözlem yerine ÜRÜN bazlı ortanca (her ürün tek oy; ürünün il ve zincir tekrarları birleşir) | 7.808 |

Tüm varyantlar tabanın %4'ü içindedir. Ürün bazlı ortancada tek tek kalemler çok oynar (ekmek 199 → 142, domates 90 → 130, salatalık
119 → 169, havuç 50 → 76); çünkü sebzelerde 1-7 farklı ürün vardır ve çok satılan ürün gözlem ortancasında ağır basar.

### Kalem duyarlılığı (alt sınır senaryoları)

Sepetin iki kalemi sonucu tek başına birkaç yüz TL oynatabilir: ekmek (gıdanın %12'si) yalnızca paketli dilimli ekmeğe, marul (%5,5)
yalnızca bir baş ağırlığı varsayımına dayanır. Aşağıdaki senaryolar **hesaba girmez**, yalnızca ne kadar oynayabileceğini gösterir
(`market.ucuz_kume_ortancasi`, `market.marul_adet_senaryosu`, `market.senaryo_etkisi`; sayıların her biri
`tests/test_market.py::test_belge_duyarlilik_tablosu_olculen_sayilarla_tutarli` ile yeniden hesaplanıp bu tabloyla karşılaştırılır).
Kalem fiyatı TL/kg; fark taban 7.573 TL'ye göre.

| Senaryo | Kalem fiyatı | Fark TL/ay | Aylık gıda TL | Fark % |
|---|---|---|---|---|
| Taban (ekmek 198,94; marul 319,67) | | 0 | 7.573 | 0 |
| Ekmek: yalnızca ucuz tost markaları (birim fiyatı 110 TL/kg altı, 77 gözlem) | 95,45 | -472 | 7.101 | -%6,2 |
| Marul: baş ağırlığı 0,39 kg (+%30) | 245,90 | -96 | 7.477 | -%1,3 |
| Marul yerine ıspanak (kg'lı tek ürün; 4 gözlem, 3 il) | 89,93 | -299 | 7.274 | -%3,9 |
| Ekmek ucuz küme ve ıspanak birlikte (iki alt sınır) | | -771 | 6.802 | -%10,2 |

- **Ekmek.** En çok gözlenen ürün Uno Süper Tost 470 g'dır (66 gözlem, 234 TL/kg) ve ortancayı yukarı çeker. Ucuz tost markaları
  (Tazepan 670 g, İyilik, Uno Anadolu, Nimet) 93-101 TL/kg'dır. İki küme arasında boşluk vardır: 110 TL/kg altındaki en pahalı gözlem
  109,67, üstündeki en ucuz gözlem 112,50 TL/kg; eşik bu boşluğa konduğu için 109,7 ile 112,5 arasındaki her eşik aynı ortancayı (95,45)
  verir (testte ölçülür). Bu 95,45 TL/kg **halk ekmeğinin fiyatı değildir**; platformdaki en ucuz paketli ekmek kümesidir. Gerçek halk
  ekmeği ya da fırın fiyatı bu platformda yoktur; alt sınırı bilinmediği için sepetteki ekmek yine **yukarı yanlıdır** (CSV 'kaynak'
  sütununda "yalnızca paketli dilimli tost ekmeği; halk ekmeği ya da fırın değil, yukarı yanlı" yazar). Yalnızca karşılaştırma notu
  (hesaba girmez, resmi liste doğrulanmadı): İstanbul Halk Ekmek'te 250 g ekmeğin Mayıs 2026'da 12,50 TL (= 50 TL/kg) olduğunu haber
  siteleri aktarıyor ([Yeni Birlik, 5 Mayıs 2026 fiyat listesi](https://www.gazetebirlik.com/yasam/istanbul-halk-ekmek-fiyatlarina-zam-mi-geldi-5-mayis-2026-halk-ekmek-fiyatlari-ne-kadar-oldu-kepekli-ekmek-ve-normal-ekmek-kac-tl/987573));
  Aralık 2026 için fiyat bulunamadı. Hesabı halk ekmeği fiyatına çekmek ya da paketli ekmeği sürdürmek **ürün kararıdır** ve verilmedi.
- **Marul.** 0,39 kg senaryosunda ortanca 245,90 TL/kg'a iner (-96 TL). 0,21 kg senaryosunda ('Marul 1 Adet' 0,21 kg olur ve paket alt
  sınırının 0,30 kg altında kalıp düşer) geriye yalnızca ıspanak kalır: ortanca 89,93, ama 4 gözlem ve 3 il olduğundan **kapsam
  kapısından (n en az 10, en az 10 il) geçemez** ve `python -m gecim81.market` bu durumda CSV yazmazdı. Yani alt uçta kalemin
  fiyatı bu veriyle üretilemez; ıspanak satırı bu yüzden yalnızca duyarlılık göstergesidir (-299 TL). Marul kalemi, resmi bir baş
  ağırlığı bulunana kadar "varsayım" etiketiyle kalır.
- Toplam etki: iki alt sınır birlikte alınırsa gıda 7.573 -> 6.802 TL (-%10,2). Bu, §4 tablosundaki tüm kural varyantlarının
  (en çok %4) üç katına yakındır; ekmek ve marul bu yüzden sepetin en kırılgan iki kalemidir.

## 5. Zincir market yanlılığı ve diğer sınırlar

- **Yalnızca zincir marketler.** Gözlemlerin payı: Migros %27,9, A101 %20,2, BİM %18,2, Carrefour %11,9, Tarım Kredi %11,4, ŞOK %9,6,
  Hakmar %0,7. Pazar, semt pazarı, manav, kasap, bakkal, belediye halk ekmek büfesi ve toptan kooperatif yoktur. Taze sebze-meyve,
  et ve balıkta pazar fiyatı zincirden genellikle düşüktür; bu yüzden bu kalemlerde sonuç **yukarı** yanlıdır. Platformda
  yer alan ucuz zincirler (BİM, A101, ŞOK, Tarım Kredi) bunu kısmen dengeler.
- **Ekmek.** Platformda taze fırın ya da halk ekmeği yok; yalnızca paketli dilimli ekmek var (ortanca 199 TL/kg, P25 101, P75 220).
  Sepet "halk ekmeği ya da fırın" der. Paketli ekmek halk ekmeğinden pahalıdır; ekmek aylık 907 TL ile (kırmızı et de 907 TL) gıdanın en büyük
  iki kaleminden biridir ve **yukarı yanlıdır**. Bu fark ayrıca düzeltilmedi (dışarıdan hazır halk ekmeği
  fiyatı hesaba girmez; kalem geçersiz sayılıp çıkarılırsa gıda 907 TL düşer, ama sepet kcal'ı da 400 kcal düşer).
  Etkinin büyüklüğü §4 "Kalem duyarlılığı" tablosundadır: yalnızca ucuz paketli markalar alınırsa ekmek 95,45 TL/kg olur, gıda -472 TL (-%6,2).
- **Marka ve segment yanlılığı.** Ortanca, çok satılan ürünün fiyatına yakındır; ucuz özel markalar ve premium ürünler birlikte
  gözlenir. Süt ve makarnada iki küme vardır (ucuz özel marka ve premium); ortanca bunlardan birine yakın düşer, P25-P75 aralığı bunu gösterir.
- **n bağımsız değildir.** Aynı ürün 16 ilin çoğunda aynı fiyatla görülür (zincirler çoğunlukla ulusal tek fiyat uygular).
  Sebze-meyvede 1-7 farklı ürün olduğundan n=180 gibi sayılar "7 ürün x 16 il x zincir" demektir. İl farkı bu yüzden küçüktür
  (il ortancaları arası fark `gida_fiyat_il.csv` içindedir) ve ulusal fiyatın iller arası dağılımı için kullanılmaz; il farkı
  `sepet.py` içinde BSGP il endeksinden gelir.
- **Mevsim.** Aralık fiyatı. Taze sebze-meyve yıllık ortalamadan farklıdır (portakal ucuz, domates ve salatalık pahalı mevsimi);
  "yıllık ortalama" ilkesiyle uyumlu bir yıllık fiyat için çekimin yılın farklı aylarında tekrarlanması gerekir.
- **İl sayısı.** 16 il, 81 değil. Kalem başına en az 10 il şartı vardır; balıkta 11 il ve yalnızca 2 zincir gözlenir (13 ürün).
- **Platform kapsamı.** Ürün listesi ve fiyat damgası platforma bağlıdır; API belgelenmemiştir ve değişebilir. Fiyat damgası en çok
  7 gün eski olabilir; kalan 12.622 satırın hepsi 1 gün eskidir (19.12.2026).
- **Marul** (yukarıda): varsayım içerir; alt sınır senaryosu -299 TL (-%3,9), §4 "Kalem duyarlılığı".
- **Su.** Yalnızca ilk kademe konut tarifesi; çevre temizlik vergisi, sabit/abonelik bedeli ve İSKİ'nin "insani su hakkı" indirimi
  (her 2,5 m3'ün 0,5 m3'ü faturalanmaz) dahil değildir. 8 büyükşehirin tarifeleri, o şehirlerin dışındaki illerin su fiyatını
  temsil etmeyebilir. İZSU tarifesi 01.06.2026 tarihlidir (Aralık için daha yeni tablo yok; 2027 için indirim kararı yürürlükte
  değil); İSKİ aylık güncellenir (Ocak 2026'da 35,26 TL idi, şimdi 45,17 TL), yeniden çalıştırmada su YAML'ı yenilenmelidir.
  GASKİ, MUSKİ ve Konya için KDV durumu sayfada yazılı değildir; diğerleri gibi KDV hariç varsayıldı. KOSKİ ve MUSKİ'de atıksu,
  sayfadaki "su bedelinin %50'si" kuralından hesaplandı (`atiksu_hesaplanmis: true`).
- **Kapsam dışı gıda.** Tuz, salça, baharat, bal-reçel, hazır gıda ve dışarıda yemek sepette yoktur (`config/sepet.yaml:
  gida_kapsam_disi`); bu, gıda TL'sini aşağı çeker.

## 6. Doğrulama özeti

`tests/test_market.py` (ağsız): gramaj ve birim ayrıştırma; her filtre için gerçek ham yanıttan seçilmiş ürünlerle doğru/yanlış
eşleşme; marul adet varsayımının yalnızca marulda ve yalnızca gramajsız adetli üründe çalışması; tüm 'ok' satırlarda yasak ifade
yok; her 'ok' satırda birim fiyatın API birim fiyatıyla %2 içinde uyumu; `data/gida_fiyat.csv` şeması (30 gıda + su, birim, kaynak,
tarih); n ve il eşikleri; ham önbellekten yeniden hesabın CSV ile birebir aynı olması; `sepet.il_sepeti`'nin 81 il için çalışması;
sepetin günlük kcal'ının hedefin %85-%115'i içinde olması; tek kalemin gıdanın %20'sinden fazla olmaması.
Kalem duyarlılığı için ayrıca: ekmek ucuz-küme ortancası ve eşiğin boşlukta durması, marul 0,30/0,39/0,21 kg senaryoları (gerçek süzme
hattı, ham önbellekten), ıspanak gözlem ve il sayısı (4 ve 3), CSV 'kaynak' sütunundaki VARSAYIM ve "paketli" etiketleri ve bu belgedeki
duyarlılık tablosunun her sayısının yeniden hesapla eşleşmesi.
