# Hane hesabı yöntemi (yetişkin 1 ya da 2, çocuk 0-4)

Tarih: 20 Aralık 2026. Eşlik eden dosya: `config/hane.yaml` (girdiler orada, gerekçe ve ölçümler burada). Yöntem önce yazıldı, sonra kodlandı (`gecim81/hane.py`, `sepet.py` ve `hesapla.py`'de `hane_tipi` parametresi; `gecim81/web_veri.py`; `tests/test_hane.py`). Sayıların her biri bir dosyadan ya da kaynaktan gelir. Bölüm 11'deki sayılar kod yazılınca gerçek çıktıdan yeniden üretildi (tasarım aşamasındaki geçici betikle karşılaştırması bölüm 11'in sonundadır); yöntem değişmedi, yalnızca bir adlandırma (`gida_katsayisi`) ve çıktı sütun adı (`net`) kodlamada netleşti.

**İşaretler:** [D] dosyadan okundu ya da yeniden hesaplandı. [R] resmi yayından alındı. [İ] ikincil kaynak, teyit edilmeli. [T] projenin kendi iki girdisinden türetildi. [Ö] bu projenin normatif varsayımı, kaynağa dayanmaz.

---

## 1. Kapsam ve değişmeyen ilkeler

- Hane tipleri `y<yetişkin>c<çocuk>`: `y1c0 ... y1c4`, `y2c0 ... y2c4` (10 tip). Tasarımdaki kontroller de bunlardır: yetişkin 1 ya da 2 (`tasarim/index.html`, Hane Yapısı) ve çocuk 0-4 (adım düğmeleri). Veri örneği (`tasarim/veri/gecim81_ornek.js`) aynı kimlikleri kullanır.
- Sitede sektör ve meslek maaşı yoktur; tasarımdaki sektör çipleri, deneyim düzeyi ve maaş bandı kırpılır (bölüm 10).
- Kullanıcı kararları aynen sürer: lokanta, aidat, eğitim sepete girmez; ulaşım yöntemi (HBS oranı) değişmez; tek kişi için ev 50 m2, 1+1; beklenmedik gider payı %5; küçük daire primi kararı (`config/sepet.yaml` > `konut.kucuk_daire_primi`, ulusal 1,10) geçerlidir.
- Türk-İş, TÜİK eşdeğerlik ölçeği ve diğer dış rakamlar HESABA GİRMEZ. Bunlar yalnızca bölüm 8'deki karşılaştırmada okunur; onlara yaklaşmak için hiçbir ayar yapılmaz. `config/hane.yaml` dış rakam taşımaz (test: bölüm 9, T11).
- `y1c0` çıktısı bayt bayt eskidir (bölüm 9, T1). Bunun yolu: tek kişi çarpanlarının hepsi tam 1,0'dır ve `y1c0` için kod mevcut hesabı aynen çalıştırır.

---

## 2. Ev (karar 1)

### 2.1 Oda sayısı: Eurostat aşırı kalabalık ölçütü

Normatif ölçüt: Eurostat "overcrowding rate" tanımı [R] ([sözlük](https://ec.europa.eu/eurostat/statistics-explained/index.php/Glossary:Overcrowding_rate)). Bir hane şu asgari odaya sahip değilse aşırı kalabalıktır: hane için bir oda; çift başına bir oda; 18 yaş üstü her bekâr kişi için bir oda; aynı cinsiyetten 12-17 yaş iki kişiye bir oda; 12-17 yaştaki diğer her kişiye bir oda; 12 yaş altı iki çocuğa bir oda. Oda tanımı ([EU-SILC konut metodolojisi](https://ec.europa.eu/eurostat/statistics-explained/index.php/EU_statistics_on_income_and_living_conditions_(EU-SILC)_methodology_-_housing_conditions)) [R]: en az 4 m2; yatak, yemek, oturma odası sayılır; banyo, tuvalet, koridor, antre sayılmaz; mutfak yalnızca içinde pişirme olan oda başka amaçla da kullanılıyorsa sayılır. TÜİK oda sayısı salon dahil, mutfak-banyo-wc hariçtir (`data/ham/tuik_oda_sayisi_2021.xls` başlık notu [D]); iki tanım uyumludur ve 1+1 = 2 oda.

Eurostat metodolojisi aynı sayfada şunu yazar: salonu yatak odasından ayrılmamış stüdyoda yaşayan tek kişilik hane yoksundur. Yani tek yetişkin için asgari 2 oda (1+1) çıkar: bu, kullanıcının kararıyla (tek kişi, 1+1, 50 m2) örtüşür ve kural onu doğrular, değiştirmez.

Kural (`config/hane.yaml` > `konut.oda_kurali`), çocuklar 12 yaş altı iken (bölüm 3.2):

```
oda = 1 (hane) + 1 (tek yetişkin odası ya da çift odası) + ceil(çocuk / 2)
```

| Hane | y1c0 | y1c1 | y1c2 | y1c3 | y1c4 | y2c0 | y2c1 | y2c2 | y2c3 | y2c4 |
|---|---|---|---|---|---|---|---|---|---|---|
| Oda (TÜİK tanımı) | 2 | 3 | 3 | 4 | 4 | 2 | 3 | 3 | 4 | 4 |
| Tip | 1+1 | 2+1 | 2+1 | 3+1 | 3+1 | 1+1 | 2+1 | 2+1 | 3+1 | 3+1 |

Tablonun kuralla tutarlılığı makineyle doğrulandı (`config/hane.yaml` yüklenip her hane tipi için formül çalıştırıldı, 10/10 eşit). En büyük ev 3+1'dir; 5 oda yalnızca 12-17 yaş duyarlılığında doğar (bölüm 11).

İkinci yetişkin eş ya da partner varsayılır (çift odası). İki ilişkisiz yetişkin olsaydı kural her birine ayrı oda verirdi (y2c0 = 3 oda). Bu bir ürün kararıdır; varsayılan çift (bölüm 12, soru 2).

### 2.2 Oda sayısından m2'ye geçiş

TÜİK, oda sayısına göre ortalama konut yüzölçümü yayımlamıyor: `tuik_oda_sayisi_2021.xls` hane sayısı ve oda dağılımı verir, alan vermez [D]; yapı izin istatistikleri toplam yüzölçümü verir, oda kırılımı yoktur [İ: arama sonuçları; TÜİK portalı bu görevde taranmadı]. Bu yüzden oda ve m2 arasındaki geçiş devletin kendi konut programlarının tip büyüklüklerinden kurulur. Tek kişi 1+1 = 50 m2 kullanıcı kararı olduğundan DEĞİŞMEZ; diğer tipler bu 50 m2'ye resmi tip büyüklüklerinin ORANIYLA bağlanır (mutlak değerler değil; ölçü tabanı, net ya da brüt, sadeleşir):

| Geçiş | Kaynak | Ölçüm | Oran |
|---|---|---|---|
| 1+1 -> 2+1 | Ev Sahibi Türkiye (ÇŞİDB ve TOKİ) [R]: 150 bin adet 55 m2 1+1, 150 bin adet 65 m2 2+1, 200 bin adet 80 m2 2+1 ([kitapçık](https://evsahibiturkiye.gov.tr/assets/docs/kitap.pdf), sayfa 5-6 ve soru 13) | aynı projenin iki tipi; en küçük 2+1 alınır (minimum ilkesi) | 65 / 55 = 1,1818 |
| 2+1 -> 3+1 | TOKİ satış duyuruları, 2025, 9 proje [R] (`config/hane.yaml` > `konut.m2.toki_satis_duyurulari`) | her duyurunun en küçük tipinin net alanı; ortanca 2+1 = 68,85 m2, 3+1 = 84,46 m2 | 84,46 / 68,85 = 1,2267 |

Sonuç (`referans_m2`): 2 oda 50,00 m2; 3 oda 50 x 1,1818 = **59,09 m2**; 4 oda 59,09 x 1,2267 = **72,49 m2**. Yan kontrol: brüt ortancalar 86,38 ve 105,27 (oran 1,2187) neti değiştirmez. Mutlak resmi tip büyüklükleri (55; 68,85; 84,46) hesaba girmez, yalnızca duyarlılıktır (bölüm 11).

Sınırlar (açık): (i) Ev Sahibi belgesi 'net' ya da 'brüt' demez; TOKİ duyurusunda 2+1 net 68,85 iken kitapçıktaki en küçük 2+1 65'tir, yani iki program aynı tip değildir; oran zinciri bu yüzden iki kaynaktan birleşir. (ii) Kilis duyurusu (`20250505T1509313416`) okunmadı. (iii) Selçuk (Ocak) ve Akseki duyuruları büyük tiplerdir (2+1 87,38; 3+1 96,81 ve 118,31); ortanca bunlardan etkilenmez, hepsi dahildir. (iv) 3+1 için 72,5 m2 TOKİ'nin kendi 3+1'inden (84,5 m2) küçüktür çünkü tek kişi 1+1 50 m2'dir (55 değil); minimum yaşam ilkesiyle tutarlıdır, ama dört-altı kişilik hane için dar bir evdir (bölüm 12, soru 6).

### 2.3 Kira

```
kira(hane, il) = m2(oda) x TCMB birim kira(il) x kucuk_konut_duzeltmesi (1,0) x prim(m2)
```

Birim kira aynı il değeridir (TCMB 74 il gözlem, 7 il model tahmini; `config/sepet.yaml` > `konut.kira`); il verisi olduğu için BSGP ile çarpılmaz.

**Küçük daire primi.** Kullanıcı kararı 50 m2'lik 1+1 için ulusal 1,10'dur (`config/sepet.yaml`; kanıt kuralı "uygulanmaz" dese de kullanıcı bilinçli geçersiz kıldı). Prim, küçük dairenin "tüm konutlara göre" fazla birim kirasıdır; daire büyüdükçe 1'e yaklaşır (Endeksa serisinde alan %10 artınca birim kira yaklaşık %4 düşer, `data/kucuk_daire_prim.csv` [D]). 59 ve 72 m2'lik evlere 50 m2 primini aynen uygulamak kirayı fazla sayar. Varsayılan: m2'ye göre doğrusal sönüm,

```
prim(m2) = 1 + (prim_50 - 1) x (A_ref - m2) / (A_ref - 50)        A_ref = 104,77 m2
```

`A_ref` = TÜİK HBS 2017 ortalama konut büyüklüğü, Yayar ve Bursal (2019) satırı (`data/kucuk_daire_prim.csv`, prim tanımının "tüm konutlar" tabanı [İ]). prim_50 = 1,10 iken: 2 oda 1,1000; 3 oda 1,0834; 4 oda 1,0589. Sönümün kendisi kanıtlanmış bir ölçüm değil bir modelleme tercihidir [Ö]; `sabit` seçeneği (her evde 1,10) anahtardır ve net etkisi bölüm 11'dedir. `yontem: yok` seçilirse prim ve sönüm yoktur. Kira aralığı (net_alt90, net_ust90): prim aralığının üst ucu (1,456) aynı sönümle ölçeklenir (üst uç için `ust - 1` sönümlenir), alt uç 1,0 sönümsüz kalır.

---

## 3. Gıda (karar 2)

### 3.1 Yöntem

Kişi başı normatif miktar TÜBER'e göre yaşa ve cinsiyete bağlı enerji düzeyine ölçeklenir [R]. Kaynak: T.C. Sağlık Bakanlığı TÜBER, İngilizce baskı 2015, Ek 3.3.1 (sayfa 208; enerji düzeyi - yaş, cinsiyet, etkinlik eşlemesi) ve Ek 3.1.1 (sayfa 204; enerji düzeyine göre porsiyonlar). Her iki tablo PDF'ten görüntü olarak okundu. Mevcut sepet 2200 kcal deseni içindir (`config/sepet.yaml` > `gida`). TÜBER 2022 baskısı elle teyit edilemedi (`docs/SEPET_YONTEMI.md` bölüm 5.1 ile aynı sınır).

Düz kcal oranı (kcal / 2200) yerine TÜBER'in grup porsiyonları kullanılır: çocuk deseni 1800 kcal'de süt 3 ve et 1,5 porsiyon kalır (2200 ile aynı), ekmek-tahıl 4 (5'in %80'i), meyve 2 (2,5'in %80'i), sebze 2,5 (3,5'in %71,4'ü), yağ 25 g (35 g'ın %71,4'ü). Düz kcal oranı (0,818) süt ve et grubunu eksik sayardı. Kural: `çarpan(grup) = desen[kcal][grup] / desen[2200][grup]`; çarpan her kaleme `tuber_grubu` eşlemesiyle uygulanır; miktar x çarpan x ulusal fiyat x PLI_gida(il). Fiyat ve PLI değişmez.

| Grup | 2200 | 1800 | 1600 | 1800 çarpanı |
|---|---|---|---|---|
| Süt, yoğurt, peynir (por/gün) | 3 | 3 | 2,5 | 1,000 |
| Et, tavuk, balık, yumurta (por/gün) | 1,5 | 1,5 | 1,5 | 1,000 |
| Baklagil, kuruyemiş | 1/2 | 1/2 | 1/2 | 1,000 |
| Ekmek ve tahıl | 5 | 4 | 3,5 | 0,800 |
| Meyve | 2,5 | 2 | 2 | 0,800 |
| Sebze | 3,5 | 2,5 | 2,5 | 0,714 |
| Yağ (g/gün) | 35 | 25 | 20 | 0,714 |
| İsteğe bağlı enerji (75 kcal çarpanı, aralık ortası) | 3,5 | 1,5 | 1,0 | 0,429 |
| Çay (TÜBER dışı, Ö) | - | - | - | 0,818 (kcal oranı) |

### 3.2 Çocuk yaşı ve ikinci yetişkin

**Çocuk: 6-11 yaş, 1800 kcal.** Tasarımda çocuk yaşı yok. 12 yaş altı sınıfı Eurostat oda kuralına ve 6-11 yaş TÜBER enerjisine birlikte uyar. TÜBER Ek 3.3.1, orta etkin (PAL 1,6): erkek 6-7 yaş 1600, 8-10 yaş 1800, 11-12 yaş 2000; kız 5-6 yaş 1400, 7-9 yaş 1600, 10-11 yaş 1800. Altı yaşından on bir yaşına yaş-cinsiyet ortalaması 1700'dür; TÜBER deseni 200 kcal adımlıdır (1600 ya da 1800), yeterlilik için üst düzey (1800) seçildi; 1600 duyarlılıktır. 0-5 yaş (1000-1400 kcal) ve 12-17 yaş (1800-3000 kcal) aralığın iki yanıdır; varsayılan ortadadır (bölüm 12, soru 1).

**İkinci yetişkin: 2200 kcal, cinsiyetten bağımsız.** Tek kişi sepeti 2200'dür ve cinsiyetten bağımsız kuruldu (erkek düşük etkin 18-49 yaş = 2200; kadın etkin 30-59 yaş = 2200; Ek 3.3.1). İkinci yetişkin için aynı ilke: aynı desen, y2c0 gıdası tam 2 x tek kişi. İkinci yetişkin kadın ve düşük etkin (18-39 yaş, 1800) olsaydı neti -%1,6 ile -%2,4 oynatırdı (bölüm 11).

### 3.3 Gıdadan türeyen oran

`gida_katsayisi(hane) = hane gıdası (ulusal, PLI'sız) / tek kişi gıdası`: yetişkin 1, çocuk (1800 deseni) alt sınırı 0,818 (düz kcal oranı) olan, grup bileşimine bağlı bir değerdir (Ankara'da 0,89); kod hesaplar; bu oran bölüm 5'te göreli kalemlerin ölçeğidir.

---

## 4. Enerji ve su (karar 3)

İlke: elektrik ve su kişi sayısıyla, doğalgaz ısıtılan alanla (ısınma) ve kişi sayısıyla (sıcak su, pişirme) ölçeklenir. Tarife ulusal tektir; ısınmada il bazlı HDD ölçeklemesi (`gecim81/isinma.py`, `us_hdd`) aynen KORUNUR.

**Kişi ölçek üssü epsilon [T].** Ölçek ekonomisi için tek parametre, projenin iki girdisinden türetilir:

```
epsilon = ln(E_hane / E_1) / ln(n_ortalama_hane)
```

- `E_1` = 132 kWh/ay (tek kişi, 1+1; `config/sepet.yaml` > `enerji_su.elektrik`) [İ].
- `E_hane` = 2.824 kWh/yıl / 12 = 235,333 kWh/ay, ulusal hane ortalaması (EMO'nun EPDK 2024 verisinden aktarımı, aynı dosya) [İ].
- `n_ortalama_hane` = 3,0741 kişi: `data/Il_Gostergeleri_81_Il.xlsx` > "Ortalama hanehalkı büyüklüğü" (TÜİK ADNKS 2025, 81 il), il hane sayılarıyla (`tuik_oda_sayisi_2021.xls`, toplam 25.329.833 hane) ağırlıklandırıldı [D]. Basit il ortalaması 3,1070'tir. TÜİK'in ulusal 2025 değeri 3,08 olarak aktarılıyor (Hürriyet Daily News, İGD makalesinde TÜİK atfıyla) [İ]; uyumludur.

Sonuç `epsilon = 0,5149` (0,57820 / 1,12302). Tek kişi için `n^epsilon = 1`, yani 132 kWh değişmez. Uyarı: `E_1` zaten mevcut oda-oranı varsayımının (2 / 3,5696 = 0,5603) ürünüdür; epsilon bağımsız bir ölçüm değildir, iki uç noktadan geçen tek bir eğimdir (config uyarısı). Duyarlılık bölüm 11'dedir.

| Kalem | Formül | Ölçek |
|---|---|---|
| Elektrik | `132 kWh x n^epsilon x TÜİK fiyatı` | kişi üssü (n = yetişkin + çocuk) |
| Su | `4,4 m3 x n x su fiyatı` | doğrusal (146 L/kişi/gün kişi başıdır; ekonomi yok) |
| Doğalgaz | `gaz_il(1 kişi) = taban + ısınma_il`; `m3(hane) = taban x n^epsilon + ısınma_il x m2 / 50` | taban (sıcak su, pişirme; `t x 48,1`, `t` = yaz Tem-Ağu payı, `isinma.taban_payi()`) kişi üssüne; ısınma ısıtılan alana |

**Isınma m2 ile orantılıdır.** Isıtma enerjisi ihtiyacı ısıtılan alan ya da hacim başına ifade edilir (Binalarda Isı Yalıtımı Yönetmeliği yıllık ısıtma enerjisi sınırlarını kWh/m2 ya da kWh/m3 verir; [Resmî Gazete 9.10.2008](https://resmigazete.gov.tr/eskiler/2008/10/20081009-2.htm)) [İ: yönetmelik metni bu görevde okunmadı, birim arama özetinden]. Katsayı 1 alınır (yüzey/hacim oranı farkı yok sayılır, Ö). İl HDD ölçeklemesi (b = 0,35) ısınma payına olduğu gibi uygulanır; `us_hdd` seçimi ve ulusal 48,1 m3 korunumu `y1c0`'da aynen sürer. Doğalgaz fiyatı ulusal tektir. Kademe aşımı yalnızca raporlanır (`docs/ISINMA_YONTEMI.md` bölüm 7); büyük hane için aynı kontrolün tekrarı rapora eklenir, hesaba girmez.

---

## 5. Göreli kalemler (karar 4)

### 5.1 İlke: çapa tek kişilik gıda, ölçek bir kez

Göreli kalemler HBS oranlarıdır: `tutar = gida_TL_ulusal x oran_g x PLI_g` (`docs/SEPET_YONTEMI.md` bölüm 6). Hanede şu kural:

```
tutar_g(hane) = gida_TL_ulusal(TEK KİŞİ, 2200 kcal) x oran_g x PLI_g(il) x olcek_g(hane)
```

Çapa her hanede aynı tek kişilik ulusal gıdadır; hane büyüklüğü yalnızca `olcek_g` çarpanında BİR kez girer. Hanenin gıdası çapa alınıp ayrıca kişi çarpanı da uygulansa kişi sayısı iki kez sayılırdı. `olcek_g(y1c0) = 1` olduğundan tek kişi çıktısı değişmez. PLI ve oranlar değişmez; çapa PLI'sızdır (çifte sayım kuralı mevcut yöntemle aynı).

| Kalem | Ölçek | Gerekçe |
|---|---|---|
| giyim, sağlık, sosyal-kültür, kişisel bakım-çeşitli | `gida_katsayisi` (bölüm 3.3) | kişiye ve kişinin tükettiğine bağlıdır; HBS oranı hane gıdasına uygulanınca ortalama hane bileşiminde HBS payı yeniden üretilir; çocuk yaklaşık 0,82-0,89 yetişkin eder (Ankara 0,89) [Ö] |
| ulaşım | yetişkin sayısı (1 ya da 2) | yöntem (HBS 'Ulaştırma' payı, araç dahil) değişmez; çocuk araç gideri doğurmaz; her yetişkin ayrı gider çeker, ekonomi yok [Ö] |
| ev eşyası-bakım, iletişim | `n^epsilon` | hane düzeyinde ortak kalemler (`sepet.yaml`: `hane_basi` ve `karma`); ayrı ölçüm yok, enerjinin üssü kullanıldı [Ö] |
| eğitim, lokanta, aidat | 0 / dahil değil / 0 | kullanıcı kararı |

### 5.2 Sıra kaydı (dürüstlük notu)

İlk aday, tüm göreli kalemleri hanenin gıdasıyla doğrusal ölçekliyordu. Bölüm 11'deki ölçümde bu, her çocuğa yetişkin ulaşımının 0,82'si kadar araç gideri yazdı (Ankara y2c4'te ulaşım 3.762 x 5,6) ve eşiği (bölüm 8, C1) aşan oranlar verdi (y1c3 ve y1c4'te il aralığının tamamı ölçeğin 1,25 katının üstündeydi; y1c4'te 1,26-1,66). Aday MANTIKSAL gerekçeyle reddedildi (çocuk araç gideri doğurmaz) ve yukarıdaki ölçek sınıfları kuruldu. Bu değişiklik ölçümden SONRA yapıldı, yani önceden yazma ilkesinin tam sağlanmadığı bir noktadır; eşik değeri değiştirilmedi, yalnızca model düzeltildi, ve düzeltmenin gerekçesi eşiğe bakmadan da geçerlidir. Test T6 ulaşımın çocuk sayısından bağımsız olduğunu kalıcı kılar.

### 5.3 Eğitim 0: çocuklu hanede etkisi (kullanıcı kararı sürer)

Eğitim sepete girmez. Çocuklu hanede bunun etkisi, mevcut HBS oranıyla (2. %20 dilimi, oran 0,0156 x gıda) ölçülürse küçüktür: Ankara'da y1c1 +290 TL, y1c2 +427 TL, y2c1 +444 TL, y2c2 +581 TL, y2c4 +854 TL net (%0,6-0,8; bölüm 11; `hane.egitim_etkisi`). Ama bu oran EĞİTİM harcamasını hanelerin tamamına bölen ortalamadır; eğitim harcaması çocuklu hanede toplanır, bu yüzden çocuklu hanenin gerçek payı bunun çok üstünde olabilir. Ölçülemedi: HBS'de hane tipine göre eğitim payı tablosu bu projede yok. Yön: sonuç aşağı yanlıdır. Okul servisi, kırtasiye, özel ders ve yaygın okul masrafları ücretsiz devlet okuluyla bile vardır. Kullanıcı kararına dokunulmaz; konu `kullaniciya_sorulacak`ta ayrıca belirtilmiştir (bölüm 12, soru 3). Sitede çocuk satırı "Çocuk (eğitim hariç)" diye adlandırılır (bölüm 10).

---

## 6. Beklenmedik gider payı (karar 5)

Aynı: hane ara toplamı x 1,05 (`config/sepet.yaml` > `parametreler.beklenmedik_gider_carpani`). Ölçeklenmez; ara toplamla birlikte büyür.

---

## 7. Brüt (karar 6)

**Gelir modelleri** (`config/hane.yaml` > `brut`):

| Model | Kural | Hangi hane |
|---|---|---|
| Tek gelir | `brut = vergi.brutlestir(net_hane)`: hanenin bütün neti tek maaşla | 10 tipin hepsi |
| İki eşit gelir | `brut_kisi_basi = vergi.brutlestir(net_hane / 2)`, `brut_hane = 2 x brut_kisi_basi` | yalnızca y2c0...y2c4 |

Her çalışan için ayrı bordro hesaplanır (`vergi.bordro_yil`; `vergi.py` başlığı ve `docs/ARASTIRMA.md` bölüm 2.4 aynı kuralı koyar): her çalışanın kümülatif matrahı, dilimi ve asgari ücret istisnası ayrıdır. Bu yüzden iki eşit gelirli hanenin toplam brütü tek gelirliden düşüktür (ölçüm bölüm 11: Ankara y2c2 tek gelir 110.967, iki eşit gelir 97.589 TL hane brütü, kişi başı 48.795).

**İkinci yetişkin ve çocuklar için vergi indirimi var mı?** Hayır [R/İ]:

- Eş ve çocuk sayısına bağlı asgari geçim indirimi (GVK md. 32) 7349 sayılı Kanun md. 3(b) ile yürürlükten kaldırıldı; 1/1/2022 ücret ödemelerinden itibaren uygulanmaz. Yerine herkes için aynı asgari ücret gelir vergisi istisnası geldi (GVK md. 23/1, yeni bent; kanun md. 2; yürürlük md. 12) [R: [Resmî Gazete 25.12.2021, sayı 31700](https://www.resmigazete.gov.tr/eskiler/2021/12/20211225-2.htm), Kanunun metni okundu; madde 32'nin adının "asgari geçim indirimi" olduğu bu sayfadan değil bilinen mevzuattan, [İ]].
- 2026 için yeni bir eş ya da çocuk indirimi bulunamadı: EY Sosyal Güvenlik ve İş Mevzuatı Sirküler 2026/1'de ([metin](https://www.ey.com/tr_tr/services/tax/sosyal-guvenlikte-gundem/sirkuler/2026/sirkuler-no-1)) yalnızca engellilik indirimi vardır (12.000 / 7.000 / 3.000 TL; kapsam dışı: engelli çocuk yok); 7587 sayılı Kanun (RG 1.7.2026) vergi bölümünde ücretlilere yönelik indirim içermiyor [İ: kanunun tam metni değil, yayımlanmış vergi bültenlerinin arama özeti]. Çocuk yardımı istisnası işverenin ödediği yardım içindir; genel bir indirim değildir.
- Sonuç: medeni durum ve çocuk sayısı brüt hesabını DEĞİŞTİRMEZ; `config/vergi_2026.yaml` aynen kullanılır. `vergi.py` değişmez, yalnızca çalışan sayısı kadar çağrılır.
- Teyit görevi: kod yazılırken güncel GVK md. 23 ve 89 metni mevzuat.gov.tr'den (önce robots.txt'ye bakılarak) elle teyit edilir; GİB sitesi robots.txt ile tamamen kapalıdır, kullanılmaz.
- SGK: bakmakla yükümlü olunan eş ve çocuk için ek prim yoktur [Ö: 5510 sayılı Kanun maddeleri bu görevde okunmadı]. Sağlık kalemi (cepten) HBS oranıdır, değişmez.

Sitede varsayılan görüntü: y1 tipleri tek gelir; y2 tipleri iki eşit gelir (kişi başı brüt öne çıkar); veri ikisini de taşır (`brut_tek_gelir`, `brut_iki_gelir_kisi_basi`; veri örneğindeki ad). Ürün kararıdır (bölüm 12, soru 4).

---

## 8. Karşılaştırma planı (karar 7; HESABA GİRMEZ)

Dış değerler yalnızca `config/karsilastirma.yaml` > `hane:` bloğunda (TÜİK eşdeğer ölçeği) ve mevcut `turkis:` bloğunda durur. Hesap bu dosyayı hiç açmaz; `tests/test_hesapla.py::test_dis_deger_hesaba_girmiyor_*` `hane` modülünü de tarar ve `tests/test_hane.py` T11'i ek olarak ölçer. Blok: `turkis.bekar_calisan = 50998,76`, `turkis.dort_kisi_yoksulluk = 128690,42` (mevcut anahtarlar), `tuik_esdeger.olcek = {ilk_yetiskin: 1, diger_14_yas_ustu: 0,5, cocuk_14_alti: 0,3}` ([K] görev tanımı; TÜİK eşdeğer fert ölçeği ve yoksulluk bültenleri, OECD-değiştirilmiş; bu görevde TÜİK bülteninden okunmadı, teyit edilecek), `esik_oran = 0,25` (mevcut).

Önceden konan makullük eşikleri (tasarım ölçümünden ÖNCE yazıldı, sonra değiştirilmeyecek):

| # | Karşılaştırma | Hesap | Eşik |
|---|---|---|---|
| C1 | Hane/tek oranı vs TÜİK eşdeğerlik ölçeği | her hane tipi için `net(hane) / net(y1c0)` 81 il ortancası; ölçek = 1 + 0,5 (ikinci yetişkin) + 0,3 x çocuk (y2c2 = 2,1; y1c1 = 1,3) | ortanca oran / ölçek, **0,75 ile 1,25** arasında (`esik_oran` = 0,25), 9 hane tipinde (y1c0 hariç) |
| C2 | Hane/tek oranı vs Türk-İş | `net(y2c2) / net(y1c0)`, Ankara; dış oran = 128.690,42 / 50.998,76 = 2,5234 (4 kişi yoksulluk sınırı / bekâr çalışan yaşama maliyeti; farklı kavramlar, aynı ay) | bizim oran / 2,5234, **0,75 ile 1,25** arasında (1,893 ile 3,154) |
| C3 | Seviye: y2c2 Ankara neti vs Türk-İş 4 kişi yoksulluk sınırı (128.690,42) | `net / 128690,42` | ±%25; tek kişi testiyle (`test_turkis_esik_yuzde25_disaridan_dogrulanmadi`, xfail strict) aynı mantık: sağlanmazsa xfail strict, eşik gevşetilmez, ayar yapılmaz |
| C4 | Gıda: y2c2 gıdası vs Türk-İş 4 kişi mutfak (39.507,96) | oran | yalnızca rapor; ±%25 aşılırsa kalem kalem açıklanır, test değil |

Eşik dışı çıkarsa model kalem kalem açıklanır; eşik ya da model eşiğe yaklaşmak için ayarlanmaz. C3 ve C4 seviye karşılaştırmasıdır; tek kişi için seviye oranı zaten 0,647 (primsiz çıktı; prim 1,10 dahil güncel çıktıda Ankara 34.323 / 50.998,76 = 0,673; sepet kapsamı farkı, `docs/KARSILASTIRMA.md`), hane için de aynı yönde beklenir.

Tasarım ölçümünün (bölüm 11) bu eşiklere göre durumu: C1 9/9 geçti (en yüksek ortanca oran/ölçek 1,21: y1c4); C2: Ankara 2,220 / 2,5234 = 0,88 (geçti; 81 il ortancası 2,377 = 0,94); C3: Ankara y2c2 76.212 / 128.690 = 0,592 (geçmez; tek kişideki 0,673 ile aynı yönde, beklenen xfail); C4 gıda oranı 28.016 / 39.508 = 0,709 (rapor). İl düzeyinde (81 il) C1 bandının dışına çıkan il sayısı: y1c3 5, y1c4 6, y2c3 1, y2c4 4, diğer tiplerde 0 (rapor, test değil; çoğu büyük hane tipinde yüksek kira tabanı olan iller).

---

## 9. Kabul testleri

Hepsi `tests/test_hane.py` içinde otomatiktir (T1-T16, C1-C4, duyarlılık satırlarının yeniden üretimi, site veri sözleşmesi); gerçek veri gerektirenler `data/gida_fiyat.csv` yoksa nedeniyle atlanır. C3 `test_c3_seviye_turkis_dort_kisi` (xfail, strict).

| # | Test | Beklenen |
|---|---|---|
| T1 | `y1c0` çıktısı: `hesapla` (hane parametresiz) ve `hane_tipi='y1c0'` ile üretilen `maas_81_il.csv` ve `kalem_dokumu.csv`, kodlamaya başlanırken alınan anlık görüntüyle (`cikti/hane_oncesi_maas.csv`, `cikti/hane_oncesi_kalem_dokumu.csv`) | BAYT BAYT aynı. Kod yolu: `y1c0` mevcut hesabı aynen çalıştırır; çarpan çarpmak kayan nokta sırasını bozabilir (ölçüm: bölüm 11'deki betikte `y1c0` fark 1e-11 TL çıktı, bayt farkı yaratır) |
| T2 | Kişi eklenince net artar: her ilde `net(y1c0) < net(y1c1) < ... < net(y1c4)`, `net(y2c0) < ... < net(y2c4)`, `net(y1,c) < net(y2,c)` | 81 ilde 10 tipte sağlanır |
| T3 | Ölçek ekonomisi: `net/n < net(y1c0)` her hane tipinde (n >= 2), her ilde; sabit yetişkinde çocuk eklendikçe `net/n` azalır | sağlanır |
| T4 | Her kalem negatif değildir ve sonludur (hane tipi x il x kalem, 81 x 10 x 14) | evet |
| T5 | Ev büyüklüğü monoton: kişi ya da çocuk eklenince `m2` ve `oda` azalmaz; `kira` da azalmaz; `m2(y1c0) = 50` TAM; oda sayısı `oda_kurali`'ndan hesaplanan config tablosuyla aynı | evet; sönümlü prim ile `m2 x prim(m2)` türevi pozitif (m2 < A_ref) |
| T6 | Çift sayım yok: ulaşım çocuk sayısından bağımsızdır (`ulasim(y1c4) = ulasim(y1c0)`); ulaşım y2'de y1'in tam 2 katıdır; giyim/sağlık/sosyal/kişisel bakım `giyim(hane)/giyim(y1c0) = gida_ulusal(hane)/gida_ulusal(y1c0)`; PLI'yı iki katına çıkarmak göreli tutarı yalnızca bir kez değiştirir | evet (1e-9) |
| T7 | Enerji-su: elektrik = `132 x n^epsilon x fiyat`, su = `n x su(y1c0)`; doğalgazda ısınma payı `m2/50` ile ve taban `n^epsilon` ile ölçeklenir; il HDD sıralaması hane tipinden bağımsızdır (Spearman = 1 ile y1c0) | evet |
| T8 | Gıda: çocuk gıdası / yetişkin gıdası (aynı il, ulusal) 1800 kcal / 2200 kcal oranından (0,818) küçük değil, 1'den küçüktür; ikinci yetişkin gıdası birinciyle tam aynı; `desen[2200]` çarpanları 1,0 | evet |
| T9 | Brüt: `brut_tek(net) >= net`; `brutlestir(net_hane / 2)` geri sarılınca (`yillik_ortalama_net`) `net_hane/2`'yi 0,01 TL içinde verir; `2 x brut_kisi_basi < brut_tek` (y2 tiplerinde, her ilde); eş ve çocuk sayısı `vergi.py`'a girmez | evet |
| T10 | Ev kuralı: config oda tablosu Eurostat formülüyle birebir; m2 zinciri (`referans_m2`) ham dosya ve duyuru listesinden yeniden hesaplanan değerle 1e-3 içinde eşit; 9 duyurunun ortancaları 68,85 ve 84,46 | evet |
| T11 | Dış değer hesaba girmez: `hane.yaml` içinde `turkis`, `oecd`, `yoksulluk`, `esdeger` içeren anahtar yok; Türk-İş ve TÜİK ölçeği 10 kat değişince hane çıktıları bayt bayt aynı; hesap `karsilastirma.yaml`'ı açmaz | evet |
| T12 | `epsilon` ve `n_ortalama_hane` dosyalardan yeniden hesaplanır: 0,5149 (+-1e-3) ve 3,0741 (+-1e-3); `epsilon` 0 ile 1 arasında | evet |
| T13 | Küçük daire primi: `prim(50) = prim_50`; `1 <= prim(m2) <= prim_50` ve m2 arttıkça azalır; `yontem: yok` iken her hanede 1,0; `net_alt90 <= net <= net_ust90` | evet |
| T14 | Karşılaştırma eşikleri (bölüm 8): C1 ve C2 test; C3 xfail strict; C4 rapor | önceden yazılan eşikler |
| T15 | Vergi indirimi yok: hane tipinden bağımsız her çalışan için `bordro_yil(brut)` aynı sonuç verir (aynı brüt, aynı net) | evet |
| T16 | Hane çıktısı CSV'si şeması: 10 tip x 81 il = 810 satır, sütunlar bölüm 10'daki gibi; `brut_iki_gelir_kisi_basi` y1 tiplerinde boş, y2 tiplerinde dolu | evet |

---

## 10. Çıktı biçimi ve tasarıma uyarlama

**Çıktı.** `python -m gecim81.hane` ve `hesapla(..., hane_tipi=...)`: `cikti/hane_81_il.csv` (uzun biçim, 810 satır): `plaka, il, hane_tipi, yetiskin, cocuk, oda_tipi, m2, kira, gida, enerji_su, ulasim, giyim, ev_esyasi_bakim, saglik, iletisim, sosyal_kultur, kisisel_bakim_cesitli, egitim, aidat, elektrik, dogalgaz, su, ara_toplam, beklenmedik, net, net_alt90, net_ust90, brut_tek_gelir, brut_iki_gelir_kisi_basi, isveren_maliyeti_tek, kira_m2, kira_kaynagi, kira_modeli`. Alan adları `tasarim/veri/gecim81_ornek.js` ile uyumludur (`ev: {oda_tipi, m2}`, `brut_tek_gelir`, `brut_iki_gelir_kisi_basi`). `cikti/maas_81_il.csv` değişmez (y1c0); `hane_81_il.csv`'deki y1c0 satırları onunla aynıdır (T1). Site için `python -m gecim81.web_veri` bu dosyalardan `tasarim/veri/gecim81.js` üretir (tek satır `window.GECIM81 = {...};`; tutarlar tam sayıya yuvarlı, m2 bir ondalık; sözleşme `gecim81/web_veri.py` başlığında ve `tests/test_hane.py` web_veri testlerindedir).

**Tasarımdan kırpılır** (tasarım yalnızca örnektir; modele uymayan kısımlar):

| Tasarım öğesi | Karar |
|---|---|
| Sektör çipleri, deneyim düzeyi, iş görüşmesi maaş bandı (p25-p90), sektör katsayıları | KIRPILIR: sitede sektör ve meslek maaşı yok. "İşe başvuru alt sınırı" kutusu varsa yalnızca hane tipine göre minimum yaşam maaşı gösterir (piyasa ücreti tahmini değildir) |
| "ML 1,13x" katsayısı, kayan ML şeridi, `idx/100` il katsayısı, `BASE_LIVING_SINGLE x katsayı` | KIRPILIR: yerini 81 il için kalem kalem hesap alır |
| `adultFactor 1,48`, `childFactor [0; 0,34; 0,64; 0,91; 1,16]`, sabit pay oranları (`rentShare`, `childShare = 0,085 x çocuk`, gıda %46, fatura %22, ulaşım %32) | SİLİNİR: örnek sayılardır; yerini `cikti/hane_81_il.csv` alır |
| `toGross(net)` (net / 0,85, eğim 0,71491) | SİLİNİR: brüt `vergi.py` çıktısıdır (`brut_tek_gelir`, `brut_iki_gelir_kisi_basi`) |
| "Çocuk & Eğitim" çubuğu | YENİDEN ADLANDIRILIR: "Çocuk (eğitim hariç)" = `net(a, c) - net(a, 0)`; daha büyük evin kirası ve enerjisi dahildir; eğitim 0'dır |
| "Evli çift" | "İki yetişkin (eş/partner)" (veri etiketi zaten "İki yetişkin") |
| Net / Brüt anahtarı | KALIR; y2 için "Tek gelir / İki eşit gelir" ikinci anahtarı eklenir |
| Gelir sürgüsü, karşılama halkası, il seçimi, hane yapısı ve çocuk 0-4 kontrolleri, kalem çubukları, aile çizimi, harita (hane tipine göre renk) | KALIR; sayılar gerçek çıktıdan gelir |

---

## 11. Duyarlılık ve ölçüm (hesaba girmeyen; `python -m gecim81.hane --duyarlilik` ve `tests/test_hane.py` yeniden üretir)

Yöntem: sayılar `cikti/hane_81_il.csv` (küçük daire primi 1,10 dahil, y1c0 `maas_81_il.csv` ile aynı) ve `cikti/hane_duyarlilik.csv` dosyalarından alınır; duyarlılık satırları sepet hattını gerçekten yeniden çalıştırır. Aşağıdaki tablolar koddan yazıldı; tasarım aşamasındaki geçici betik sayılarıyla farkı bölümün sonundadır.

**81 il ortanca `net(hane) / net(y1c0)` ve TÜİK eşdeğerlik ölçeği (yalnızca karşılaştırma, C1):**

| Tip | Ölçek | Ortanca oran | Oran / ölçek | Aralık (il) | Bant dışı il |
|---|---:|---:|---:|---|---:|
| y1c1 | 1,3 | 1,452 | 1,117 | 1,355-1,486 | 0 |
| y1c2 | 1,6 | 1,831 | 1,145 | 1,605-1,910 | 0 |
| y1c3 | 1,9 | 2,292 | 1,206 | 1,989-2,396 | 5 |
| y1c4 | 2,2 | 2,662 | 1,210 | 2,234-2,809 | 6 |
| y2c0 | 1,5 | 1,562 | 1,041 | 1,370-1,631 | 0 |
| y2c1 | 1,8 | 2,003 | 1,113 | 1,717-2,104 | 0 |
| y2c2 | 2,1 | 2,377 | 1,132 | 1,964-2,521 | 0 |
| y2c3 | 2,4 | 2,834 | 1,181 | 2,346-3,003 | 1 |
| y2c4 | 2,7 | 3,202 | 1,186 | 2,589-3,413 | 4 |

**Net (TL/ay, ham, 1,05 dahil) ve kişi başı:**

| İl | y1c0 | y2c0 | y2c1 | y2c2 | y2c4 | y1c2 |
|---|---:|---:|---:|---:|---:|---:|
| Ankara | 34.323 | 51.143 (25.571 kişi başı) | 65.048 (21.683 kişi başı) | 76.212 (19.053 kişi başı) | 101.882 (16.980 kişi başı) | 59.891 (19.964 kişi başı) |
| İstanbul | 47.864 | 65.554 (32.777 kişi başı) | 82.187 (27.396 kişi başı) | 94.007 (23.502 kişi başı) | 123.905 (20.651 kişi başı) | 76.827 (25.609 kişi başı) |
| Mardin | 25.202 | 41.004 (20.502 kişi başı) | 52.861 (17.620 kişi başı) | 63.307 (15.827 kişi başı) | 85.664 (14.277 kişi başı) | 48.001 (16.000 kişi başı) |
| Ağrı | 25.703 | 41.922 (20.961 kişi başı) | 54.072 (18.024 kişi başı) | 64.795 (16.199 kişi başı) | 87.720 (14.620 kişi başı) | 49.085 (16.362 kişi başı) |

**Brüt, Ankara:** y2c2 tek gelir 110.967, iki eşit gelir hane brütü 97.589 (kişi başı 48.795); y2c0 tek gelir 70.065, iki eşit gelir 60.168 (kişi başı 30.084); y1c0 42.622; y1c2 tek gelir 84.339.

**Duyarlılık (Ankara, net farkı TL ve yüzde; referans y2c0 51.143, y2c2 76.212, y1c2 59.891):**

| Değişiklik | y2c0 | y2c2 | y1c2 |
|---|---:|---:|---:|
| epsilon = 1,0 (doğrusal) | +1.931 (+%3,8) | +6.621 (+%8,7) | +4.191 (+%7,0) |
| epsilon = 0,35 | -522 (-%1,0) | -1.410 (-%1,9) | -986 (-%1,6) |
| çocuk 1600 kcal | - | -1.286 (-%1,7) | -1.286 (-%2,1) |
| ikinci yetişkin 1800 kcal | -1.206 (-%2,4) | -1.206 (-%1,6) | - |
| prim sönümsüz (her evde sepet.yaml primi) | 0 (+%0,0) | +262 (+%0,3) | +262 (+%0,4) |
| m2 mutlak resmi tip büyüklüğü (55; 68,85; 84,46) | +1.423 (+%2,8) | +2.669 (+%3,5) | +2.669 (+%4,5) |
| çocuklar 12-17 yaş (her çocuğa ayrı oda; TÜBER düzeyi aynı) | - | +3.640 (+%4,8) | +3.640 (+%6,1) |
| ikinci yetişkin ilişkisiz (ayrı oda) | +2.570 (+%5,0) | +3.640 (+%4,8) | 0 (+%0,0) |
| eğitim HBS oranıyla (0,0156 x gıda; hesaba girmez) | - | +581 (+%0,8) | +427 (+%0,7) |

Okuma: model parametrelerinin en büyüğü epsilon'dur (y2c2 için -%1,9 ile +%8,7); 12-17 yaş çocuk varsayımı ikincidir (+%4,8; TÜBER düzeyi 12-17 için artırılsaydı fark büyürdü, bu satır yalnızca oda etkisini içerir). Yaş grubu seçimi kullanıcıya sorulur. 'İkinci yetişkin ilişkisiz' satırı y2 tiplerinde çift odası yerine ayrı oda verir (y2c0 3 oda).

**Tasarım betiğiyle fark:** tasarım aşamasındaki geçici betikle kodun sayıları şu ikisi dışında aynıdır (±1 TL yuvarlama dışında): ikinci yetişkin 1800 kcal satırı betikte -1.177 TL idi, kodda göreli kalemlerin gıda katsayısı yoluyla da küçüldüğü için -1.206 TL çıkar; eğitim satırı betikte PLI'sız (+459 / +338 TL) idi, belgedeki formül PLI_egitim içerdiğinden kodda +581 / +427 TL çıkar. Formül ve model değişmedi; ölçüm kodla uyumlu hale getirildi.

**Sıra kaydı:** ilk aday (göreli kalemlerin hepsi hane gıdasıyla doğrusal, prim sönümsüz) bölüm 5.2'de anlatıldığı gibi reddedildi; Ankara y2c2 net 86.578 ve y2c4 122.989 verip C1'i y1c3-y1c4'te aştı. Bu ölçüm primsiz eski y1c0 çıktısı üstündeydi (prim kararından önce); sayılar bu bölümün tablolarıyla karşılaştırılamaz. Reddedilen adayın sayıları belgeye yalnızca bu satırda girer.

---

## 12. Kullanıcıya sorulacaklar ve bilinen sınırlar

Her biri için makul varsayılan seçildi ve config'e yazıldı; ürün kararı gerektirenler:

1. **Çocuk yaşı.** Varsayılan 6-11 (Eurostat 12 yaş altı oda kuralı, TÜBER 1800 kcal). 0-5 ya da 12-17 seçilirse oda ve gıda değişir (12-17 oda etkisi y2c2'de +%4,8, gıda etkisi ayrıca artar).
2. **İkinci yetişkin eş/partner mi?** Varsayılan: evet (çift odası; y2c0 de 1+1, 50 m2). İki ilişkisiz yetişkin olsaydı y2c0 = 3 oda (2+1, 59 m2).
3. **Eğitim 0 ve çocuklu hane.** Kullanıcı kararı sürer. Etki: HBS ortalama oranıyla Ankara'da çocuklu hanede +290 ile +854 TL net (%0,6-0,8), ama oran hane ortalaması olduğundan çocuklu hanenin gerçek eğitim payı bunun çok üstünde olabilir ve ölçülemedi (hane tipine göre eğitim payı tablosu yok); sonuç aşağı yanlı. Çocuklu hane için ayrı bir eğitim oranı (ör. okul çağındaki çocuk başına kırtasiye ve servis) eklenip eklenmeyeceği sizin kararınızdır.
4. **Brüt gösterimi.** y2 tipleri için varsayılan "iki eşit gelir (kişi başı brüt)"; "tek gelir" ikinci anahtardır. Hangisi ana ekranda olsun?
5. **Küçük daire primi hane evlerinde.** Kararınız 50 m2'lik 1+1 içindi (ulusal 1,10). Hane evleri için m2'ye göre sönüm (varsayılan; 3 oda 1,083, 4 oda 1,059) mı, her evde 1,10 mu? Fark küçüktür (+%0,3).
6. **3+1 = 72,5 m2.** Tek kişi 1+1 = 50 m2 çıpasından türediği için dört-altı kişilik hane için dardır (TOKİ'nin kendi 3+1'i 84,5 m2). Mutlak resmi tip büyüklüklerine (55; 68,85; 84,46) geçmek ister misiniz? Etki +%2,8-%4,5 net; ama bu 1+1'i 50'den 55'e çıkarmayı da gerektirir (tek kişi kararı değişir), bu yüzden önerilmedi.
7. **Lokanta ve aidat** çocuklu hanede de 0'dır (kullanıcı kararı sürer); çocuklu hane için yalnızca eğitimin etkisi ölçüldü (soru 3).

**Bilinen sınırlar (aşağı yanlılar):** eğitim 0; ev eşyası, iletişim ve elektrikte kişi üssü iki varsayımdan türetildi (epsilon bağımsız ölçülmedi); çocuk için su ve giyim gerçek tüketimden yüksek ya da düşük olabilir; ısınma katsayısı (m2 ile 1) basitleştirmedir; 3+1 dar. **Yukarı yanlılar:** ulaşım yetişkin başına araç payı içerir (üst sınır; ikinci yetişkinde ekonomi yok), su çocukta tam kişi, ikinci yetişkin 2200 kcal.

---

## 13. Kaynaklar

- Eurostat overcrowding rate: https://ec.europa.eu/eurostat/statistics-explained/index.php/Glossary:Overcrowding_rate [R]
- Eurostat EU-SILC konut metodolojisi (oda tanımı): https://ec.europa.eu/eurostat/statistics-explained/index.php/EU_statistics_on_income_and_living_conditions_(EU-SILC)_methodology_-_housing_conditions [R]
- Ev Sahibi Türkiye tip büyüklükleri: https://evsahibiturkiye.gov.tr/assets/docs/kitap.pdf [R]
- TOKİ satış duyuruları (9 proje; id'ler `config/hane.yaml`'da): `https://www.toki.gov.tr/satis/files/projects/<id>.pdf` [R]
- TÜBER, İngilizce baskı (Ek 3.1.1, Ek 3.3.1): https://hsgm.saglik.gov.tr/depo/birimler/saglikli-beslenme-ve-hareketli-hayat-db/Dokumanlar/Kitaplar/Turkiye-Beslenme-Rehberi-ingilizce.pdf [R]
- TÜİK oda sayısı 2021 (BKNA) `data/ham/tuik_oda_sayisi_2021.xls`; TÜİK ADNKS hanehalkı büyüklüğü 2025 `data/Il_Gostergeleri_81_Il.xlsx` [D]
- Resmî Gazete 25.12.2021, 7349 sayılı Kanun: https://www.resmigazete.gov.tr/eskiler/2021/12/20211225-2.htm [R]
- EY sirküler 2026/1: https://www.ey.com/tr_tr/services/tax/sosyal-guvenlikte-gundem/sirkuler/2026/sirkuler-no-1 [İ]
- Binalarda Isı Yalıtımı Yönetmeliği, Resmî Gazete 9.10.2008: https://resmigazete.gov.tr/eskiler/2008/10/20081009-2.htm [İ]
- Küçük daire primi ve HBS 2017 ortalama konut büyüklüğü: `docs/KUCUK_DAIRE_KIRA.md`, `data/kucuk_daire_prim.csv` [D/İ]
- Mevcut sepet, ısınma ve vergi: `docs/SEPET_YONTEMI.md`, `docs/ISINMA_YONTEMI.md`, `gecim81/vergi.py`, `config/vergi_2026.yaml`

**Erişim notu:** bu görevde alan adlarının `robots.txt`'ine bakıldı: ec.europa.eu (taranan yollar serbest), evsahibiturkiye.gov.tr (robots.txt yok, SPA 200), toki.gov.tr (404, kısıt yok), hsgm.saglik.gov.tr (404, kısıt yok), www.ey.com (serbest), www.resmigazete.gov.tr (yalnızca Googlebot noindex satırları). `www.pwc.com.tr` robots.txt için erişimi reddetti (Access Denied); engel aşılmadı, o sitenin sayfaları kullanılmadı. `www.gib.gov.tr` tüm yolları yasaklıyor; kullanılmadı. İndirilen PDF'ler geçici dizinde işlendi, projeye eklenmedi.
