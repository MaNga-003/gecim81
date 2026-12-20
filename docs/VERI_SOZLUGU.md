# Veri sözlüğü

Bu belge `data/ham/` ve `data/Il_Gostergeleri_81_Il.xlsx` dosyalarının yapısını, `gecim81/veri.py` okuyucularının döndürdüğü tabloları ve bilinen tuzakları anlatır. Sayılar dosyalardan okunmuştur (20 Aralık 2026); testleri `tests/test_veri.py` içindedir.

İşaretler: **[H]** dosyadan okundu ya da hesaplandı, **[B]** belirsiz ya da çıkarım (dosya açıkça söylemiyor).

## 1. Anahtar tablosu (`gecim81/anahtar.py`)

`anahtar()` 81 satır döndürür. Hiçbir değer elle yazılmaz; her sütun bir kaynaktan okunur ve en az bir ikinci kaynakla çapraz doğrulanır. Çelişki ya da eşleşmeyen ad olursa `AnahtarHatasi` fırlar.

| Sütun | Anlam | Kaynak | Çapraz doğrulama |
|---|---|---|---|
| `plaka` | 1-81 | SGK TABLO-1.17 "İl kodu" | HDX `adm1_pcode` (TUR.NNN) aynı plakada aynı il adını vermeli |
| `il` | Türkçe ad ("İstanbul") | SGK TABLO-1.17 | HDX ASCII adı, kullanıcı Excel'i adı |
| `ascii_ad` | "Istanbul", "Sanliurfa" | `il` Türkçe karakterlerden arındırılır | |
| `ibbs3_kodu` | TR100 | Kullanıcı Excel'i "İBBS-3 kodu" (ad ile eşlenir) | 81 benzersiz |
| `ibbs2_kodu` | TR10 | `ibbs3_kodu[:4]` | `tuik_bsgp_grup.xls` bölge adlarındaki parantez (bağımsız) |
| `ibbs1_kodu` | TR1 | `ibbs3_kodu[:3]` | 12 bölge |
| `tcmb_kira_seri` | TP_BK_ISTANBUL | `tcmb_birim_kira.json` `seriesNames` | |
| `tcmb_satis_seri` | TP_BIRIMFIYAT_IST | `tcmb_birim_satis_fiyati.json` `seriesNames` | |

**TCMB seri adları ada göre eşlenir.** `seriesNames` her seri kodunun Türkçe il adını taşır ("Gaziantep Konut Birim Fiyatları"). Kısaltmalar bu yüzden elle listelenmeden çözülür:

| Plaka | İl | Kira serisi | Satış serisi |
|---|---|---|---|
| 3 | Afyonkarahisar | TP_BK_AFYONKARAHISAR | TP_BIRIMFIYAT_AFYON |
| 6 | Ankara | TP_BK_ANKARA | TP_BIRIMFIYAT_ANK |
| 27 | Gaziantep | TP_BK_GAZIANTEP | TP_BIRIMFIYAT_ANTEP |
| 34 | İstanbul | TP_BK_ISTANBUL | TP_BIRIMFIYAT_IST |
| 35 | İzmir | TP_BK_IZMIR | TP_BIRIMFIYAT_IZM |
| 46 | Kahramanmaraş | TP_BK_KAHRAMANMARAS | TP_BIRIMFIYAT_MARAS |
| 63 | Şanlıurfa | TP_BK_SANLIURFA | TP_BIRIMFIYAT_URFA |

Her iki dosyada 81 il serisi ve bir Türkiye serisi (`_TR`) vardır. Bir seri ile eşleşmeyen il ya da ile eşleşmeyen seri varsa hata verilir.

**BSGP parantez adları:** `tuik_bsgp_grup.xls` bölge adlarında iki yazım farkı vardır: "K.Maraş" (Kahramanmaraş) ve "Afyon" (Afyonkarahisar). `BSGP_AD_TAKMA_ADLARI` bunları çözer. Başka eşleşmeyen ad hata verir. HBS dosyasında aynı bölge "Hatay, Kahramanmaraş, Osmaniye" diye tam yazılıdır.

**İBBS yapısı [H]:** 12 Düzey-1, 26 Düzey-2, 81 Düzey-3 bölge. Tek illi İBBS-2 bölgeleri: TR10 İstanbul, TR31 İzmir, TR51 Ankara. En kalabalık bölge TR90 (6 il).

Yardımcılar: `plaka_bul(ad)`, `il_adi(plaka)`, `ibbs2_il_plakalari()`, `ibbs1_il_plakalari()`, `plakaya_esle(adlar)`, `ad_anahtari(ad)` (ASCII, büyük harf, yalnızca harf-rakam; Türkçe/ASCII ve büyük/küçük harf fark etmez).

## 2. Okuyucular (`gecim81/veri.py`)

| Fonksiyon | Satır | Sütunlar |
|---|---|---|
| `oku_tcmb_kira(ceyrek=None)` | 2.458 (tüm çeyrek); 2026-3Ç için 74 | `plaka, ceyrek, yil, ceyrek_no, kira_m2` |
| `oku_tcmb_satis(ceyrek=None)` | 2.524; 2026-3Ç için 76 | `plaka, ceyrek, yil, ceyrek_no, satis_m2` |
| `oku_tcmb_birlesik(ceyrek='2026-3Ç')` | 81 x çeyrek sayısı | `plaka, ceyrek, kira_m2, satis_m2` (eksik NaN, il düşmez) |
| `oku_tcmb_kira_turkiye()`, `oku_tcmb_satis_turkiye()` | 35 | `ceyrek, yil, ceyrek_no, kira_m2 / satis_m2` |
| `oku_bsgp_grup(yil=2024)` | 26 | `ibbs2_kodu, genel` + 12 grup |
| `oku_bsgp_genel()` | 468 (26 x 18 yıl) | `ibbs2_kodu, yil, genel` |
| `oku_hbs_bolge()` | 676 | `ibbs2_kodu, donem, grup, pay_yuzde` |
| `oku_hbs_gelir_dilimi()` | 1.872 | `ibbs1_kodu, donem, dilim, grup, pay_yuzde` |
| `oku_tufe_ortalama_fiyat()` | 1.578 (6 madde x 263 ay) | `kod, madde, birim, ay, yil, ay_no, fiyat` |
| `oku_sgk_ortalama_kazanc(yil=2025)` | 81 | `plaka, toplam, ozel, kamu, erkek, kadin, daimi, gecici, sigortali_toplam, sigortali_ozel, sigortali_kamu` |
| `oku_gostergeler()` | 81 | `plaka` + 66 gösterge (adlar dosyadaki gibi) |
| `oku_konut_mulkiyeti()` | 81 | `plaka, hane_sayisi, ev_sahibi, kiraci, diger, bilinmeyen` + `*_pay` |
| `oku_isinma_yakiti()` | 81 | `plaka, hane_sayisi, kati_yakit, dogalgaz, diger, bilinmeyen` + `*_pay` |
| `oku_oda_sayisi()` | 81 | `plaka, hane_sayisi, ortalama_oda, oda_1_2, oda_3, oda_4, oda_5_ustu` + `*_pay` |

Hepsi her çağrıda kopya döndürür (önbellek bozulmaz). Başlık, sütun sırası ya da satır sayısı beklenenle uyuşmazsa `VeriHatasi` fırlar.

## 3. Ham dosyalar

### 3.1 `tuik_bsgp_genel.xls` (sayfa `2.3`, 40 x 19)

- **Ne:** Tüketim harcamalarının bölgesel fiyat düzeyi endeksi, 26 İBBS-2 bölgesi, Türkiye = 100. Bölgesel Satınalma Gücü Paritesi (BSGP).
- **Düzen:** Satır 2 başlık (yıllar), satır 3 "TR Türkiye", satır 4-29 bölgeler, sonrası dipnot. Sütun 0 bölge adı ("TR10 (İstanbul)"), sütun 1-18 yıllar 2008-2025. Yıl başlıkları karışık: `2008.0`, `"2009(1)"`, `"2018(3)"`, `"2025(4)"`.
- **Dipnotlar:** Alan çalışması yalnızca 2008, 2012, 2017 ve 2024'te yapıldı. Aradaki yıllar bir önceki alan çalışması fiyatlarının TÜFE ile ileri çekilmesidir. **2025 yeni ölçüm değil**, 2024'ten ileri çekilmiştir [H].
- **Bilinen değerler:** TR10 2024 = 112,61; TR10 2025 = 111,846; TRC3 2025 = 90,749.

### 3.2 `tuik_bsgp_grup.xls` (sayfa `2.2`, 113 x 15)

- **Ne:** 12 ana harcama grubunun fiyat düzeyi endeksi, Türkiye = 100.
- **Düzen:** Satır 2 başlık. Sütun 0 yıl (yalnızca blok başında dolu), sütun 1 bölge, sütun 2 "Genel", sütun 3-14 on iki grup. Dört blok: **2024, 2017, 2012, 2008** (bu sırayla), her blok "Türkiye" + 26 bölge = 27 satır.
- **Grup sırası:** gida, alkol_tutun, giyim, konut, ev_esyasi, saglik, ulastirma, haberlesme, eglence_kultur, egitim, lokanta_otel, cesitli (COICOP 1999). Okuyucu başlıkların başlangıcını doğrular.
- **Bilinen değerler 2024:** TR10 genel 112,61, konut 147,285; TRA2 konut 73,794. 2024 "genel" sütunu `tuik_bsgp_genel.xls` 2024 sütunuyla 1e-3 içinde aynıdır (test).
- **Not:** "Konut" grubu kira, su, elektrik, gaz ve diğer yakıtları birlikte kapsar.

### 3.3 `tuik_hbs_bolge.xls` (sayfa `t35`, 36 x 30)

- **Ne:** Hanehalkı tüketim harcaması paylarının dağılımı (%), 26 İBBS-2 bölgesi. Ortalama hane; tek kişilik hane DEĞİL.
- **Düzen:** Satır 3-5 başlık, satır 6-31 bölgeler. Sütun 0 kod ("TR10"), sütun 1 il adları, sonra 14 sütun çifti: toplam + 13 grup. Her çiftte iki dönem: **2022-24** ve **2023-25** (üç yıllık ortalama).
- **Gruplar (COICOP 2018, 13):** gida, alkol_tutun, giyim, konut_kira, mobilya, saglik, ulastirma, bilgi_iletisim, eglence_spor_kultur, egitim, lokanta_konaklama, sigorta_finans, kisisel_bakim_cesitli. "Toplam" (=100) çıktıya alınmaz.
- **Doğrulama:** Her bölge-dönem için 13 pay 100'e toplanır (en büyük sapma 0,02; yuvarlama).
- **Bilinen değerler:** TR10 2023-25 gıda 14,19, konut ve kira 29,64; TRA2 2023-25 gıda 28,99.
- **Uyarı:** Kaynakta bu tablo 2025 başlıklı ("Bölgesel, 2025") ve üç yıllık hareketli ortalamadır; tek yıl gibi okunmamalı.

### 3.4 `tuik_hbs_gelir_dilimi.xls` (sayfa `t36`, 193 x 13)

- **Ne:** Aynı pay tablosu, hanehalkı kullanılabilir gelirine göre sıralı %20'lik gruplara (beşte birlik dilim) bölünmüş, **12 İBBS-1** bölgesi için.
- **Düzen:** Satır 3-5 başlık. Sütun 0 harcama türü (Türkçe - İngilizce), sütun 1-2 toplam (2022-24, 2023-25), sütun 3-4 dilim 1, 5-6 dilim 2, 7-8 dilim 3, 9-10 dilim 4, 11-12 dilim 5. Bölge blokları: sütun 0 boş, sütun 1 "TR1 İstanbul"; her blok toplam + 13 grup = 14 satır. Bölge kodları: TR1..TR9, TRA, TRB, TRC.
- **Okuyucuda `dilim`:** 0 = tüm haneler, 1 = en düşük gelirli %20, 5 = en yüksek %20.
- **Boş hücre:** Kaynakta "-" olan 6 hücre NaN olur; hepsi `sigorta_finans` (küçük örneklem).
- **Doğrulama:** İstanbul tek illi olduğundan TR1 "tüm haneler" payları TR10 payları ile birebir aynıdır (test).
- **Bilinen değerler:** TR1 2023-25 dilim 1 gıda 21,19, konut ve kira 39,54.

### 3.5 `tuik_tufe_ortalama_fiyat.xlsx` (sayfa `Tablo5`, 13 x 265)

- **Ne:** TÜFE kapsamında seçilmiş maddelerin Türkiye ortalama fiyatı (TL). **İl kırılımı yok.**
- **Düzen:** Satır 3 para birimi (YTL 2005-2008, TL sonrası), satır 4 yıl, satır 5-6 ay adı (Türkçe, İngilizce), satır 7-12 yedi haneli madde kodu ve fiyatlar. Sütun 0 kod, sütun 1 "Elektrik \nElectricity", sütun 2-264 = 2005 Ocak ... 2026 Kasım (263 ay).
- **YALNIZCA 6 MADDE VAR:** 0451001 Elektrik, 0452101 Doğalgaz (şebeke), 0452102 Doğalgaz abonelik ücreti, 0722201 Benzin, 0722301 LPG (taşıt), 0722101 Motorin. **Gıda maddesi yoktur.** `state.json` ve araştırma notlarındaki "11500 x 265, normatif gıda sepeti için aday" ifadesi bu dosya için doğru değildir; gıda ortalama fiyatları başka bir TÜİK tablosundan (ya da başka kaynaktan) çekilmelidir.
- **Birim sütunu dosyada yok [B].** Okuyucudaki `TUFE_BIRIMLERI` çıkarımdır: elektrik TL/kWh (2026-11: 3,8838), doğalgaz TL/m³ (19,5571), benzin/LPG/motorin TL/litre (73,47 / 49,68 / 93,79). Büyüklükler bu birimlerle uyumludur. Doğalgaz abonelik ücreti (9.755,67 TL) bağlantı bedeli gibi görünür ve dönemselliği (tek seferlik mi, yıllık mı) dosyadan belli değildir; hesapta kullanılmadan önce doğrulanmalıdır.
- **Eski değerler:** 2005-2008 YTL cinsindendir (1 YTL = 1 TL, yeniden adlandırma); dosyada ek bir düzeltme yoktur.

### 3.6 `tcmb_birim_kira.json` ve `tcmb_birim_satis_fiyati.json`

- **Ne:** TCMB EVDS, konut birim kirası ve birim satış fiyatı, il bazında, çeyreklik, 2018-1Ç ... 2026-3Ç (35 çeyrek).
- **Düzen:** JSON nesnesi; `items` (35 kayıt, her biri bir çeyrek: `Tarih` = "2026-3Ç", `UNIXTIME`, ve seri alanları), `seriesNames` (seri kodu -> Türkçe ad), `transposedItems` (aynı veri, yan yana).
- **Değerler metin:** `"53,847.60"` (binlik ayırıcı virgül) ve boş hücreler `null`. Okuyucu virgülleri atıp sayıya çevirir, `null` olanı panelden çıkarır.
- **Birimler [B]:** Satış TL/m². Kira TL/m² ve **aylık** kabul edilir; dosya "aylık" demez ama İstanbul 475,23 TL/m² x 50 m² = 23,8 bin TL/ay gerçekçi bir aylık kiradır (yıllık olsaydı ayda 2 bin TL çıkardı). Araştırma raporu da TL/m² diyor.
- **Kapsam:** Kira il sayısı 2018'de 67, 2019-2022'de 68, 2023'te 72, 2024'ten sonra **74**. Satış 2018'de 69, 2022'de 70, 2023'ten sonra **76**.
- **2026-3Ç'de kira olmayan 7 il:** Bingöl, Gümüşhane, Hakkari, Tunceli, Bayburt, Şırnak, Ardahan. **Satışı da olmayan 5 il:** Gümüşhane, Hakkari, Tunceli, Bayburt, Ardahan. Bu 5 il tüm dönemde hiçbir TCMB verisi içermez; kira tahmini bu iller için yalnızca kullanıcı göstergelerinden yapılabilir.
- **Bilinen değerler 2026-3Ç:** kira İstanbul 475,23, Ankara 254,07, İzmir 295,58, Türkiye 275,23; satış İstanbul 90.739,70. Kira / satış oranı (yıllık brüt getiri) tüm illerde %2-12 bandındadır (test).

### 3.7 `sgk_yillik_2025_bolum1.xlsx` (38 sayfa; kullanılan: `TABLO-1.17 `, 90 x 21)

- **Ne:** 4/1-a kapsamındaki iş yerleri, zorunlu sigortalılar ve **prime esas ortalama günlük kazanç**, il, sektör ve cinsiyete göre, 2025.
- **Düzen:** Sayfa adının sonunda boşluk vardır. Satır 5-7 başlık, satır 8-88 = 81 il, satır 89 "Toplam". Sütun 0 il kodu (metin, "01"), sütun 1 il adı. Sütun 2-6 iş yeri, 7-13 zorunlu sigortalı, 14-20 ortalama günlük kazanç; her grupta sıra: Daimi, Geçici, Kamu, Özel, Erkek, Kadın, Toplam.
- **Birim:** TL/gün, brüt (prime esas kazanç). Aylığa çevirmek için 30 ile çarpılır; Mardin özel 1.002,46 x 30 = 30.073,9 [H].
- **Uyarılar:** Bildirilen kazançtır. 4/a sigortalılarının %40,5'i taban kazançta (ARASTIRMA.md 2.2). Okuyucudaki `daimi`/`gecici` iş yerinin kalıcı/geçici olması, `kamu`/`ozel` sektördür; `toplam` işçi ağırlıklı ortalamadır.
- **Bilinen değerler:** İstanbul toplam 2.079,54, Kocaeli özel 2.199,40, Adana toplam 1.519,93. 81 ilin sigortalı toplamı = dosyadaki Toplam satırı (16.943.851).
- **Doğrulama:** Kullanıcının "Prime esas ortalama günlük kazanç (TL)" göstergesi bu tablonun `toplam` sütunuyla 0,006 TL içinde aynıdır (test).

### 3.8 `hdx_il_ilce.xlsx` (5 sayfa; kullanılan: `tur_admin1`, 81 x 24)

- **Ne:** HDX/OCHA Türkiye idari sınırları. `adm1_pcode` = "TUR.NNN" (NNN plaka), `adm1_name` ASCII il adı ("Adiyaman"), `adm1_name1` Türkçe ad (birleşik nokta işaretli "i̇" gibi bozuk karakterler içerir, kullanılmaz), `area_sqkm`.
- **Kullanım:** Yalnızca plaka-ad çapraz doğrulaması. 81 il, ASCII adlar SGK adlarıyla eşleşir. `tur_admin2` 973 ilçe, 81 ilin ilçe listesidir; v1'de kullanılmaz.

### 3.9 `tuik_konut_mulkiyeti_2021.xls`, `tuik_oda_sayisi_2021.xls`, `tuik_isinma_yakiti_2021.xls`

- **Ne:** TÜİK Bina ve Konut Nitelikleri Araştırması 2021, il bazında hane sayısı ve yüzdeler. Üç dosyada da hane toplamı **25.329.833**.
- **Düzen (ortak):** Sütun 0 il adı (bazen sonunda boşluk: "Adana "), sütun 1 hane sayısı, sonra sayılar, boş bir sütun, yüzde sütunları. Satır 4 "Toplam-Total", satırlar 5-85 = 81 il, sonrası dipnot. Okuyucu il satırını ada göre bulur ve tam 81 il bekler.
  - Mülkiyet: sütun 2-5 ev sahibi, kiracı, diğer, bilinmeyen; sütun 7 toplam %, 8-11 yüzde.
  - Oda sayısı: sütun 2 ortalama oda (salon dahil, mutfak-banyo-tuvalet hariç), sütun 3-6 1-2, 3, 4, 5+ oda; sütun 8 toplam %, 9-12 yüzde.
  - Isınma: sütun 2-5 katı yakıt, doğalgaz, diğer, bilinmeyen; sütun 7 toplam %, 8-11 yüzde.
- **Uyarılar:** Oda sütunları dosyada `3.0`, `4.0` diye ondalık yazılıdır (oda_3, oda_4). Dipnot: 1.500'den az gözlem içeren hücrelerde örnek güvenilir değildir. İl toplamları dosyadaki Toplam satırından en çok 1-3 hane sapar (yuvarlama). Veri 2021'dir; 2026 için eski.
- **Bilinen değerler:** Ankara kiracı payı %30,04 (563.059 hane), doğalgaz payı %92,35, ortalama oda 3,975. Türkiye kiracı payı %27,6.

### 3.10 `data/Il_Gostergeleri_81_Il.xlsx` (kullanıcının dosyası)

- **Sayfalar:** `90 Değişken Durumu` (91 x 7: alan, no, değişken, durum, son yıl, kaynak, not), `81 İl Veri` (82 x 68), `Kaynak ve Yıl` (67 x 7: değişken, listedeki no, son yıl, kurum, veri seti, not, dolu il).
- **`81 İl Veri`:** Sütun 0 "İBBS-3 kodu" (TR621), sütun 1 "İl", sütun 2-67 = **66 gösterge**. İller alfabetik sıradadır (Türkçe sıralamada Ağrı, Aydın'dan sonra). Hiç boş hücre yok; yalnızca sayısal sütunlar (`float64`/`int64`) [H].
- **Okuyucu:** `plaka` ekler, İBBS-3 ve il sütunlarını atar, sütun adlarını olduğu gibi bırakır; satırlar plakaya göre sıralanır.
- **Gruplar (özet):** demografi (nüfus yoğunluğu, şehirleşme, göç, hane büyüklüğü, bağımlılık), işgücü ve eğitim, sağlık, SGK (aktif sigortalı payı, prime esas ortalama günlük kazanç), girişim ve inovasyon, altyapı (internet, fiber, 4.5G), ekonomi (kişi başına GSYH, ihracat, kredi, mevduat), konut (otomobil sayısı, konut satış sayısı), belediye hizmetleri, İnsani Gelişme Endeksi, nüfus. Her göstergenin yılı ve kaynağı `Kaynak ve Yıl` sayfasındadır (örn. nüfus yoğunluğu 2025, TÜİK ADNKS DF_ADNKS_T20; net göç hızı 2024).
- **Uyarı:** Sütun adları uzundur, Türkçe karakter ve boşluk içerir (örn. `'Nüfus (yardımcı)'`, `'Kişi başına GSYH (TL)'`). Kodda sabit ad yerine `veri.oku_gostergeler().columns` ile çalışmak, ad yazım hatalarını önler.

### 3.11 Isınma verisi (`gecim81/isinma_veri.py`, ham: `data/ham/isinma/`)

Çekim: `python -m gecim81.isinma_veri` (var olan ham dosyayı yeniden indirmez; `--yenile` zorlar; `--sadece-ham` ağsızdır). Kaynak tanımları `config/kaynaklar.yaml` içindeki `isinma:` bölümündedir (`gecim81.indir` bu bölümü kullanmaz). PDF okumak için `pdfplumber` gerekir (`pip install pdfplumber`). Modele DOKUNMAZ; yalnızca temiz tablo üretir. Testler: `tests/test_isinma_veri.py`.

| Dosya | İçerik |
|---|---|
| `data/isinma_hdd_il.csv` | 81 il: `plaka, il, hdd, kaynak, donem` + `istasyon, yil_sayisi, hdd_1991_2020, yil_sayisi_1991_2020` |
| `data/isinma_hdd_il_aylik.csv` | il x ay ortalama HDD (aynı pencere, mevsim profili) |
| `data/isinma_hdd_capraz.csv` | Gün-derece ile MGM il istatistik sayfasından (aylık ort. sıcaklık) yaklaşık HDD karşılaştırması; hesaba girmez |
| `data/isinma_gaz_bolge.csv` | GAZBİR: bölge x ay konut abonesi başına m3 + sıcaklık; `ULUSAL` satırı (konut milyon m3 / abone sayısı) |
| `data/isinma_gaz_bolge_ozet.csv` | Bölge: son 12 ay ve takvim 2025 toplamı, yaz tabanı (Tem-Ağu), Haz-Eyl, Ara-Şub ortalaması |
| `data/isinma_gaz_bolge_iller.csv` | Bölge tanımı: hangi il hangi coğrafi bölge (statoids.com, TÜİK sayım bölgeleri) |
| `data/isinma_gaz_il.csv` | EPDK 2025: il konut satışı (Sm3), yıl sonu abone sayısı, abone başına yıllık ve aylık m3 |
| `data/ham/isinma/ilce_nufus/districts-2007-2025.geojson` | 973 ilçe, 2007-2025 ADNKS nüfusu (GitHub emreddl/turkey-population-map; TÜİK'ten derlenmiş ikincil kaynak; `values` 2007..2025 sırasıdır; ulusal toplam 2024 = 85.664.944 ve 2025 = 86.092.168 ile testte doğrulanır). YALNIZCA Muğla ilçe HDD'lerini ağırlıklamak için kullanılır (`docs/ISINMA_YONTEMI.md` bölüm 10), hesaba girmez |
| `data/isinma_botas_limit.csv` | BOTAŞ kademeli fiyat il bazında aylık tüketim limitleri (Sm3), Kasım 2026 ve Aralık 2026 (ham PDF `data/ham/isinma/botas_limit/aylik-tuketim-limitleri1.pdf`; `python -m gecim81.isinma --kademe`). Yalnızca rapor, hesaba girmez |

**HDD tanımı (MGM sayfasında yazılı, Eurostat yöntemi).** Her gün için `Tm <= 15 C` ise `HDD = 18 C - Tm`, değilse 0; aylık ve yıllık değer günlerin toplamıdır (taban 18 C, ısıtma eşiği 15 C). Sayfadaki "T<=15 C" sütunu ısıtma günü sayısıdır. İl değeri = il merkezi istasyonunun 2011-2025 ortalaması (en az 10 tam yıl); `hdd_1991_2020` MGM'nin 30 yıllık normal dönemidir. "Tam yıl" = 12 ayın her birinde HDD, T<=15, CDD, T>22 hücrelerinden en az biri dolu olan yıl (dördü de boşsa veri yok sayılır ve yıl atılır; MGM yıllık toplamı aylıkların toplamına eşit olmak zorundadır, tutmazsa hata). İstasyon: adı il adıyla aynı olan istasyon; istisnalar `config`: Afyonkarahisar=AFYON, Hatay=ANTAKYA, Karabük=KARABÜK/ KAPULLU, İstanbul=İSTANBUL BÖLGE/KARTAL. MGM sayfası "kontrolden geçmemiş verilerle hazırlanmıştır" uyarısı taşır.

**GAZBİR.** `Ortalama hane başı konut tüketimi` = konut tüketimi / TOPLAM abone sayısı (konut dışı aboneler dahil); ulusal değer 199 m3 (Ocak 2026) = 4.382 milyon m3 / 22.006.320. Bölgeler yedi coğrafi bölgedir; il listesi `isinma_gaz_bolge_iller.csv`. Raporlar Ocak 2025 - Eylül 2026 (21 ay); bölge değerleri 9. sayfadaki haritadan sözcük konumuyla okunur ve metindeki üç bölge değeriyle (Marmara, Doğu, İç Anadolu) çapraz doğrulanır; ulusal değer yayınlanan tam sayıyla (±0,6) doğrulanır. Aralık 2024 ve önceki aylar bu çekimde yoktur.

**EPDK.** `2025 Yılı Doğal Gaz Piyasası Gelişim Raporu Eki` Tablo 13 (il bazında şirket x sektör satışı, Konutlar sütunu) ve Tablo 8 (il bazında yıl sonu abone sayısı). Toplam konut 20.857 milyon Sm3 = GAZBİR 2025 aylık konut toplamı (%1 içinde); abone toplamı 21.950.003. Abone sayısı yıl SONU değeridir (yıl içinde ~%4 artar); bu yüzden abone başına tüketim hafif düşük çıkar. Konut abone sayısı il bazında yayımlanmıyor; payda toplam aboneye göre tanımlıdır (GAZBİR ile aynı tanım).

**İkinci kaynak.** MGM 81 ilin hepsini verdiği için il il karıştırma yoktur. ERA5 (Open-Meteo), NASA POWER ve NOAA GSOD'un robots.txt dosyaları ilgili yolları yasakladığı için kullanılmadı; çapraz kontrol MGM il istatistik sayfasındaki aylık ortalama sıcaklıkla yapıldı. Bilinen uyumsuzluk: Muğla (il istatistik sayfası farklı, kıyı benzeri bir istasyon kullanıyor; gün-derece MUĞLA şehir istasyonu). Bu uyumsuzluk model aşamasında sınandı: `docs/ISINMA_YONTEMI.md` bölüm 10 (nüfus ağırlıklı ilçe HDD'si ölçütten geçmedi, duyarlılık -158 ile -289 TL/ay).

## 4. Gruplar arası uyum (BSGP ile HBS)

BSGP COICOP 1999 (12 grup), HBS COICOP 2018 (13 grup) kullanır. Pay (HBS) ile fiyat düzeyi (BSGP) birleştirilecekse eşleme yaklaşık olur:

| HBS grubu | BSGP grubu | Not |
|---|---|---|
| gida | gida | Aynı |
| alkol_tutun | alkol_tutun | Aynı |
| giyim | giyim | Aynı |
| konut_kira | konut | HBS "konut ve kira" kira + enerji + su içerir; BSGP "konut" da öyle |
| mobilya | ev_esyasi | Aynı kapsam, ad farkı |
| saglik | saglik | Aynı |
| ulastirma | ulastirma | Aynı |
| bilgi_iletisim | haberlesme | HBS daha geniş (bilgi hizmetleri) |
| eglence_spor_kultur | eglence_kultur | Aynı |
| egitim | egitim | Aynı |
| lokanta_konaklama | lokanta_otel | Aynı |
| sigorta_finans, kisisel_bakim_cesitli | cesitli | HBS iki gruba ayırır, BSGP tek grup |

Bölge düzeyleri de farklıdır: BSGP İBBS-2 (26 bölge), HBS payları İBBS-2 (26) ve gelir dilimi için İBBS-1 (12). İBBS-1 koduna geçiş `anahtar().ibbs1_kodu` ile yapılır.

## 5. Bilinen eksikler ve riskler

1. **Gıda fiyatı verisi yok.** Ham dosyalar arasında gıda madde fiyatı bulunmuyor (TÜFE ortalama fiyat dosyası yalnızca enerji ve akaryakıt). Normatif gıda sepeti için ayrı kaynak gerekir.
2. **Tek kişilik hane harcaması yok.** HBS payları ortalama hane içindir (araştırma raporu 5.3).
3. **TCMB 5 ilde hiç veri yok** (Gümüşhane, Hakkari, Tunceli, Bayburt, Ardahan); 7 ilde kira yok (ek: Bingöl, Şırnak, yalnızca satış var).
4. **BSGP 2025 yeni bir ölçüm değildir**; 2024 alan çalışmasının TÜFE ile taşınmasıdır.
5. **Birimler [B]:** TCMB kirasının "aylık" olması ve TÜFE dosyasının birimleri dosyada yazılı değildir, çıkarımdır.
6. 2021 konut verileri güncel değildir; yalnızca yapısal (kiracı payı, ısınma türü, oda) bilgi olarak kullanılmalıdır.
