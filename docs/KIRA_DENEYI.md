# Kira deneyi: eksik 7 ilin kirası ve AutoGluon karşılaştırması

Tarih: 20 Aralık 2026. Kod: `gecim81/kira.py`. Testler: `tests/test_kira.py`. Yeniden üretme: `.venv/Scripts/python.exe -m gecim81.kira` (AutoGluon koşuları `modeller/_oof_onbellek` içinde önbellekli; sıfırdan yaklaşık 1,5 saat).

> Küçük daire (1+1, 50 m2) m2 kirası primi bu deneyin kapsamı DIŞINDADIR; ayrı bir karar kuralıyla değerlendirildi ve uygulanmadı: `docs/KUCUK_DAIRE_KIRA.md`. Bu belgedeki kira (TCMB birim kira ya da 7 ilin model tahmini) tüm daire büyüklüklerinin ortancasıdır; küçük daire primi `yok` iken kira ve %90 aralığı bu belgedeki gibidir.

## 1. Soru ve kapsam

TCMB aylık birim kira (TL/m²) değerini 81 ilin 74'ü için yayımlıyor. Eksik 7 il: Ardahan, Bayburt, Bingöl, Gümüşhane, Hakkari, Şırnak, Tunceli. Bu illerde TCMB değeri doğrudan kullanılamaz; model tahmini ve %90 aralığı gerekir. Gözlenen 74 ilde TCMB değeri aynen kullanılır (`kaynak = TCMB`, aralık = nokta).

Hedef çeyrek: 2026-3Ç. Hedef değişken: log(kira TL/m²). Tüm modeller aynı il-gruplu katlarla doğrulanır; aynı ilin hiçbir çeyreği hem eğitimde hem testte bulunmaz.

Hata ölçüsü: `|tahmin/gerçek - 1|`; ortanca, ortalama ve p90 (en kötü %10 sınırı) raporlanır.

## 2. Modeller

Özellikler (4 gerekçeli gösterge, gelir değişkeni bilerek yok: kira ile gelir birlikte belirlenir): log nüfus yoğunluğu, şehirleşme oranı, yükseköğretim mezunu oranı, kişi başına turizm yatağı (log).

| Ad | Tanım | Satış fiyatı gerekir mi |
|---|---|---|
| B0 | Eğitim illerinin ulusal ortanca (log) kirası | hayır |
| B1 | Aynı İBBS-2 bölgesindeki eğitim illerinin geometrik ortalaması (bölgede yoksa İBBS-1, o da yoksa ulusal ortanca) | hayır |
| B2 | log(kira) ~ a + b log(satış TL/m²) | evet |
| B3 | 4 göstergenin (satış varsa + log satış) standartlaştırılıp RidgeCV ile (alfa iç LOO) regresyonu | satış varsa kullanır |
| AG1 | AutoGluon Tabular, yalnız hedef çeyrek (74 satır) | satış varsa kullanır |
| AG2 | AutoGluon Tabular, 2018-2026 tüm çeyrekler paneli (~2.500 satır, `t` zaman özelliğiyle) | satış varsa kullanır |

AutoGluon ayarları (deney öncesi sabitlendi): `presets="good_quality"` (küçük veri için torbalı), kat başına 45 sn sınırı, sürüm 1.6.4. İki senaryo ayrı değerlendirilir: satış fiyatı var (Bingöl, Şırnak ve 74 gözlenen il) ve satış fiyatı yok (diğer 5 eksik il; Tunceli'de TCMB satışı da yok). B2 satış yoksa tanımsızdır.

## 3. Seçim kuralı (sonuçlar görülmeden yazıldı, değiştirilmedi)

Her senaryoda ayrı: AutoGluon (AG1 ya da AG2'den il-dışarıda ortanca hatası küçük olan), il-dışarıda doğrulamada **en iyi taban çizgisinden (B0-B3 içinde ortanca hatası en küçük) hem ortanca hem p90 hata bakımından kesin olarak daha iyiyse** kullanılır. Değilse en iyi taban çizgisi kullanılır. Karar yalnız il-dışarı sonuçlarına bakar; bölge-dışarı tablosu bilgi içindir.

## 4. Sonuçlar (74 gözlenen il, 10 kat, hata = |tahmin/gerçek - 1|)

### 4.1 İl-dışarıda doğrulama (karar bunun üzerinden)

Satış fiyatı VAR:

| Model | Ortanca | Ortalama | p90 | Aralık yarı genişliği q90 (log) | Süre (sn, 10 kat) |
|---|---|---|---|---|---|
| B0 | %17,06 | %18,91 | %36,61 | 0,411 | 0 |
| B1 | %12,51 | %14,23 | %29,76 | 0,314 | 0 |
| B2 | %4,08 | %4,88 | %9,65 | 0,104 | 0 |
| **B3** | **%2,78** | **%4,02** | **%9,61** | 0,096 | 0,02 |
| AG1 | %4,67 | %5,93 | %12,45 | 0,128 | 358 |
| AG2 | %5,72 | %7,23 | %13,96 | 0,175 | 504 |

Satış fiyatı YOK:

| Model | Ortanca | Ortalama | p90 | q90 (log) | Süre (sn, 10 kat) |
|---|---|---|---|---|---|
| B0 | %17,06 | %18,91 | %36,61 | 0,411 | 0 |
| B1 | %12,51 | %14,23 | %29,76 | 0,314 | 0 |
| B3 | %9,88 | %12,26 | %28,26 | 0,265 | 1,5 |
| AG1 | %10,64 | %13,13 | %28,68 | 0,295 | 405 |
| **AG2** | **%9,77** | **%12,89** | **%25,23** | 0,296 | 502 |

(B2 satış olmadan tanımsız.)

### 4.2 Bölge-dışarıda doğrulama (bilgi; İBBS-2 bölgesinin tamamı birlikte dışarıda)

Satış fiyatı VAR:

| Model | Ortanca | Ortalama | p90 | q90 (log) |
|---|---|---|---|---|
| B0 | %17,49 | %19,66 | %37,15 | 0,439 |
| B1 | %14,27 | %20,10 | %47,59 | 0,468 |
| B2 | %3,86 | %4,90 | %9,98 | 0,107 |
| B3 | %3,08 | %4,21 | %9,45 | 0,095 |
| AG1 | %4,25 | %5,57 | %11,81 | 0,124 |
| AG2 | %5,15 | %7,25 | %13,11 | 0,142 |

Satış fiyatı YOK:

| Model | Ortanca | Ortalama | p90 | q90 (log) |
|---|---|---|---|---|
| B0 | %17,49 | %19,66 | %37,15 | 0,439 |
| B1 | %14,27 | %20,10 | %47,59 | 0,468 |
| B3 | %10,08 | %12,87 | %29,00 | 0,267 |
| AG1 | %9,91 | %13,16 | %28,25 | 0,291 |
| AG2 | %8,77 | %12,28 | %25,11 | 0,287 |

Bölge-dışarıda B1, bölgenin tamamı dışarıda kaldığı için İBBS-1 yedeğine düşer ve en kötü taban çizgisi olur (p90 %47,6).

Ham tablolar: `cikti/kira_deney_sonuclari.csv`, il başına OOF tahminleri: `cikti/kira_deney_oof.csv`.

## 5. Karar

| Senaryo | Seçilen | Gerekçe |
|---|---|---|
| Satış fiyatı var (Bingöl, Şırnak) | **B3** | Kural: en iyi AutoGluon (AG1) ortanca %4,67 / p90 %12,45; en iyi taban B3 %2,78 / %9,61. AutoGluon ikisinde de daha kötü. Küçük örnekte ridge, ağaç topluluklarını yeniyor. |
| Satış fiyatı yok (Ardahan, Bayburt, Gümüşhane, Hakkari, Tunceli) | **AG2** | Kural: AG2 ortanca %9,77 / p90 %25,23; en iyi taban B3 %9,88 / %28,26. İkisinde de kesin olarak daha iyi, dolayısıyla kural AG2'yi seçer. |

Satış fiyatı olmayan senaryodaki üstünlüğün dürüst yorumu: ortancada fark yalnız 0,11 puan (74 ilde bir ilin sırasını değiştirmeye yetmeyecek kadar küçük); gerçek kazanç p90'da (3 puan, en kötü illerde). AutoGluon koşuları süre sınırlı olduğundan tamamen tekrarlanabilir değildir; yeniden eğitimde bu fark işaret değiştirebilir. Kural önceden yazıldığı için sonuç yine de uygulanmıştır; seçilen AG2 modeli `modeller/AG2_satis_yok` altında kayıtlıdır. Satış fiyatı olan senaryoda yalnızca ridge kullanılır (AutoGluon seçilmedi).

**Tekrarlanabilirlik ölçümü (20 Aralık 2026, sonradan).** AG2 / il-dışarı / satış yok koşusu aynı ayarlarla (good_quality, kat başına 45 sn, aynı katlar) iki kez daha çalıştırıldı; sonuçlar önbelleğe ya da çıktı dosyalarına yazılmadı, seçim değişmedi:

| Koşu | Ortanca | Ortalama | p90 | Kayıtlı koşudan en büyük il farkı (log) |
|---|---|---|---|---|
| Kayıtlı (kararın dayanağı) | %9,77 | %12,89 | %25,23 | |
| Tekrar 1 | %9,43 | %12,90 | %24,39 | 0,022 |
| Tekrar 2 | %9,31 | %12,79 | %24,23 | 0,020 |
| B3 (deterministik ridge) | %9,88 | %12,26 | %28,26 | |

Okuma: AG2'nin B3'e üstünlüğü her iki tekrarda da aynı yönde kaldı (ortancada 0,11 yerine 0,45 ve 0,57 puan, p90'da 3,0 yerine 3,9 ve 4,0 puan); yani "yeniden eğitimde işaret değişebilir" kaygısı bu iki tekrarda gerçekleşmedi. Yine de koşular tam tekrarlanabilir değildir: il başına OOF tahmini koşular arasında log ölçekte ortanca 0,002, en çok 0,022 (~%2) oynadı. Kayıtlı nihai AG2 modeli (`modeller/AG2_satis_yok`) tek bir gerçekleşmedir; bu oynama nihai tahminde Tunceli için yaklaşık ±4-5 TL/m² (yaklaşık ±230 TL net) mertebesinde bir belirsizlik demektir (tahmin; nihai modeli yeniden eğitmedim). Model seçimi (AG2 yerine B3) ise neti en çok 1.073 TL (Tunceli) oynatır: asıl belirsizlik tekrarlanabilirlik değil, B3 ile AG2 arasındaki farktır (`docs/KARSILASTIRMA.md` 6.1). Ölçüm tohum sabitlemek yerine tekrarla yapıldı; AutoGluon süre sınırı altında tam deterministik olmadığı için tohum sabitlemek tekrarlanabilirliği garanti etmez ve seçilmiş modeli değiştirirdi (yöntem kararı, dokunulmadı).

Önceki ölçümle uyum: satış var B3 ortanca %2,78 / p90 %9,61, satış yok B3 %9,88 / %28,3 yeniden üretildi (aynı sayılar).

## 6. Aralık ve kapsama ölçüsü: yapı gereği 67/74

`aralik_kapsamasi` (sonuç tablosundaki `kapsama_il` sütunu) her il için aralığı diğer 73 ilin CV artıklarından kurar ve ilin içinde kalıp kalmadığını sayar. Q, diğer 73 mutlak artığın 68. en küçüğüdür; dolayısıyla mutlak artığı sıralamada ilk 67'de olan il kapsanır, kalan 7'si kapsanmaz. **Sonuç, hangi model olursa olsun 74 ilde 67 çıkar** (tablodaki 22 satırın hepsi 67). Bu bir model başarısı değil, yapısal bir özdeşliktir: 67/74 = %90,5, nominal düzeyin kendisidir. `test_kapsama_olcusu_yapi_gereği_67` bunu rastgele artıklarla gösterir. Ayrıca o hesapta öteki illerin artıkları, değerlendirilen ilin eğitimde bulunduğu modellerden gelir.

Bu yüzden aralığı değerlendirilen ilin tamamen dışında kuran iki iç içe ölçüm eklendi:

**(a) İl-bırakmalı iç içe (yalnız taban çizgileri; 74 dış x 10 iç kat).** Her il için o il çıkarılır, kalan 73 ilde 10 katlı il-gruplu CV artıkları üretilir, q bunlardan alınır, tahmin 73 ille eğitilmiş modelden gelir. Kapsanan il / 74 (ortalama göreli yarı genişlik):

| Model | Satış var | Satış yok |
|---|---|---|
| B0 | 67 (%51,1) | 67 (%51,1) |
| B1 | 67 (%35,2) | 67 (%35,2) |
| B2 | 67 (%10,8) | tanımsız |
| B3 | 67 (%10,4) | 66 (%30,5) |

**(b) 10 dış x 5 iç kat (AutoGluon dahil).** Dış kat = deneydeki aynı il katı; o kat çıkarılır, kalan ~66 ilde 5 katlı iç CV (AG2 için panelden de test illerinin tüm çeyrekleri çıkarılarak, 50 AutoGluon eğitimi) ile q bulunur ve dış katın deneydeki tahmini bu q ile sınanır:

| Model | Satış var | Satış yok |
|---|---|---|
| B0 | 68 (%53,5) | 68 (%53,5) |
| B1 | 69 (%44,8) | 69 (%44,8) |
| B2 | 68 (%12,4) | tanımsız |
| B3 | 68 (%11,0) | 69 (%32,8) |
| AG2 | koşulmadı (seçilmedi) | 68 (%41,3) |

Okuma: iç içe kapsama 66-69/74 (%89-93), nominal %90 ile uyumlu; aralıklar gerçekten kapsama sağlıyor, ama bunu yalnızca (a) ve (b) gösterir, `kapsama_il = 67` göstermez. Dikkat: AG2'nin iç içe ortalama yarı genişliği (%41,3), B3'ünkinden (%32,8) geniştir; daha az eğitim satırıyla (66 il) ve iç 5 katla kurulan q büyüktür. Satış yok senaryosunda AG2 nokta tahminde (p90) daha iyi, ama aralığı daha geniştir. Tabloda kullanılan q (0,296; 10 katlı OOF) bu iç içe ölçümdeki geniş q'dan küçüktür: kapsamanın nominalin altına inebileceği tarafı bu; yine de ölçülen kapsama 68/74 çıktı. Çıktılar: `cikti/kira_ic_ice_kapsama.csv`, `cikti/kira_ic_ice_kat_kapsama.csv`.

## 7. Eksik 7 il: tahmin, %90 aralık ve komşu kıyası

Komşu = aynı İBBS-2 bölgesindeki TCMB gözlenen iller (Gümüşhane ve Bayburt için de İBBS-2'de gözlenen il var; hiçbir ilde İBBS-1 yedeği gerekmedi). Kaynak: `cikti/kira_81_il.csv`, `cikti/kira_komsu_kiyas.csv`. Gözlenen 74 ilde ulusal ortanca 177 TL/m², aralık 111-475.

| İl | Model | Tahmin TL/m² | %90 aralık | Komşular (TL/m²) | Tahmin / komşu ortancası | Değerlendirme |
|---|---|---|---|---|---|---|
| Ardahan | AG2 (satış yok) | 159,8 | 118,9 - 214,9 | Ağrı 111, Kars 143, Iğdır 153 | 1,12 | Bölgenin üst ucunu biraz aşıyor; aralık komşu ortancasını kapsar. Makul. |
| Bayburt | AG2 (satış yok) | 160,8 | 119,6 - 216,3 | Erzincan 173, Erzurum 151 | 0,99 | Komşular arasında. Makul. |
| Bingöl | B3 (satış var) | 166,7 | 151,4 - 183,5 | Elazığ 144, Malatya 138 | 1,18 | Komşulardan %16-21 yüksek; aralık komşu ortancasını (141) kapsamıyor. Bingöl'ün TCMB satış fiyatı (33.656 TL/m²) Elazığ'ın (30.544) ve Malatya'nın (25.132) üstünde, yani fark satış fiyatından geliyor; yine de makul; Tunceli'den sonra komşulardan en çok ayrılan tahmin. |
| Gümüşhane | AG2 (satış yok) | 164,5 | 122,4 - 221,2 | Artvin 171, Giresun 167, Ordu 197, Rize 200, Trabzon 177 | 0,93 | Komşu aralığının hemen altında; aralık ortancayı kapsar. Makul. |
| Hakkari | AG2 (satış yok) | 124,5 | 92,6 - 167,4 | Bitlis 125, Muş 119, Van 177 | 1,00 | Komşular arasında. Makul. |
| Şırnak | B3 (satış var) | 138,1 | 125,5 - 152,0 | Mardin 116, Siirt 139, Batman 155 | 0,99 | Komşular arasında, dar aralık (satış fiyatı var). Makul. |
| Tunceli | AG2 (satış yok) | 196,2 | 146,0 - 263,8 | Elazığ 144, Malatya 138 | 1,39 | **Şüpheli.** Tüm komşulardan yüksek; aralığın alt ucu (146) komşu en yükseğinin (143,5) hemen üstünde. Neden: Tunceli nüfus yoğunluğu tüm 81 ilde en düşük (log 2,42) ve yükseköğretim oranı yüksek (%20,9); tahmin özellik uzayının ucuna çıkıyor ve veri o bölgeyi neredeyse hiç içermiyor. Nokta tahmine güvenilmemeli; aralık geniş, alt yarı daha makul. |

Özet: 7 ilin 5'i (Ardahan, Bayburt, Gümüşhane, Hakkari, Şırnak) komşu aralığına ya da hemen yanına düşüyor. Bingöl (1,18x) uyarıyla kabul edilebilir. Tunceli (1,39x) aşırı uç değerdir ve belirsizliği en yüksek ildir. Tüm 7 tahmin gözlenen 74 ilin ulusal aralığında (111-475) ve test ettiğimiz 0,7-1,5x komşu ortancası bandındadır (`test_eksik_iller_komsulara_gore_makul`). Tunceli'nin bu banda yalnız 1,39 ile girdiği not edilir. Bu 7 il için TCMB tek gerçek referanstır ve yoktur; bu kıyas gerçekle sınama değil, makullük kontrolüdür.

## 8. Sınırlar

- **Küçük örnek.** 74 gözlem, 4 gösterge. Hata ölçüleri 74 ilin ortancasıdır; p90 yedi ilin hatasına dayanır (gürültülü). Bir ilin sırası değişince ortanca 0,1 puan oynar.
- **Eksik iller sistematik olarak farklı.** 7 eksik ilin hepsi küçük, çoğu seyrek nüfuslu ve doğu/kuzeydoğuda; eğitim dağılımının ucundadırlar. Doğrulama, gözlenen illerin rastgele bırakılmasıyla yapıldığından eksik illerdeki hata büyük olasılıkla ölçülenden fazladır (özellikle Tunceli).
- **AutoGluon sınırlamaları.** Ortamda `torch` ve `fastai` yok (AutoGluon açılışta uyarı verir); yalnız ağaç tabanlı modeller ve topluluklar kullanılabildi, sinir ağı yok. Süre sınırı altında kaydedilen AG2 (satış yok) modelinde yalnız LightGBMXT, LightGBM ve RandomForest torbaları ile ağırlıklı topluluk (WeightedEnsemble_L3) eğitilebildi. Kat başına 45 sn süre sınırı vardır; koşular tam tekrarlanabilir değildir (süre sınırı ve iş parçacığı sırası). Bu nedenle satış yok senaryosundaki AG2 üstünlüğü (ortancada 0,1 puan) yeniden eğitimde kaybolabilir; kural yine de önceden yazıldığı gibi uygulandı. İki ek tekrarda üstünlük kaybolmadı, tersine 0,45-0,57 puana çıktı (bölüm 5, tekrarlanabilirlik ölçümü).
- **Aralık.** %90 aralık CV artıklarının sonlu-örnek düzeltmeli kantilidir (bölünmüş/CV-konformal, tüm illerde aynı göreli genişlik); ile göre değişen belirsizliği yakalamaz. Aralığın kapsaması yalnız iç içe ölçümlerle (bölüm 6) değerlendirilebilir. AG2'nin iç içe ölçümü 10x5 tasarımla yapıldı (il-bırakmalı 74x10 AutoGluon eğitimi pratik değil); AG1 ve satış var senaryosunda AutoGluon için iç içe ölçüm yapılmadı (seçilmedi).
- **Tek çeyrek.** Seçim 2026-3Ç içindir. `il_kira_tablosu('son')` hazır tabloyu okur; başka çeyrek istenirse seçilen model o çeyrekte yeniden kurulur ancak deney sonuçları o çeyrek için doğrulanmış değildir.
- **Nedensellik yok.** Özellikler kira düzeyiyle ilişkili göstergelerdir; bir ilin kirasını açıklayan nedenler değildir.
- **Daire büyüklüğü.** Bu deneydeki kira tüm daire büyüklüklerinin ortancasıdır; 50 m2'lik 1+1 için küçük daire primi uygulanmaz (`kucuk_daire_primi.yontem: yok`; karar kuralı, kanıt ve duyarlılık `docs/KUCUK_DAIRE_KIRA.md`). Prim uygulansaydı 74 gözlenen ilde kira aralığı primin uçlarıyla genişlerdi; 7 model tahminli ilde kira belirsizliği ile prim belirsizliği çarpımsal birleşirdi.

## 9. Doğrulama (otomatik)

`tests/test_kira.py` (slow dahil 31 test): tablonun 81 satırı, 74 ilde TCMB ile birebir eşlik, eksik 7 il listesi, seçim kuralının sonuç tablosuna yeniden uygulanması, taban sonuçlarının kodla yeniden hesaplanması, ortanca/p90 eşikleri (satış var: ortanca <= %6, p90 <= %12; satış yok: ortanca <= %11 ve B1'den iyi), sızıntı yokluğu (il ve bölge katları, panel), kapsama ölçüsünün yapısallığı (67), iç içe kapsama (62-73/74), komşu makullüğü, seçilen AutoGluon modelinin diskten yüklenmesi. Çalıştırma: `.venv/Scripts/python.exe -m pytest tests/test_kira.py` (yalnız hızlılar için `-m "not slow"`).
