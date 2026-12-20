# Küçük daire (1+1, 50 m2) kira primi: karar kuralı ve sonuç

Tarih: 20 Aralık 2026. Kod: `gecim81/kucuk_daire.py` (kural makineyle değerlendirilir), veri `data/kucuk_daire_prim.csv` ve `data/kucuk_daire_taban_kontrol.csv` (`gecim81/kucuk_daire_veri.py` üretir), testler `tests/test_kucuk_daire.py`.

Bölüm 1-4 (kural) maaş sonuçları HESAPLANMADAN önce, ama KANIT TOPLANDIKTAN sonra yazıldı. Sıra (dosya zamanları, 20 Aralık 2026): ham kaynaklar 10:15-10:23, `data/kucuk_daire_prim.csv` ve `data/kucuk_daire_taban_kontrol.csv` 10:30, kural kodu ve testi 10:37, karar CSV'si 10:38. Kural yazılırken Endeksa taban kontrolünün 4 ilde yapılabildiği ve kaynakların 78 ve 105 ay eski olduğu zaten biliniyordu; eşikler (Ö2 36 ay, Ö3 en az 10 il) bu bilgiyle konmuştur. Bu yüzden kural bağımsız bir ön-kayıt DEĞİLDİR; yalnızca kararın, hesaplanan maaş sonuçlarına bakılarak ayarlanmadığını güvence altına alır (kuralın yapısal etkisi Bölüm 5.6'da açıkça yazılıdır). Kural bu sürümde dondurulmuştur; sonuca bakıp değiştirilmez, değiştirilecekse yeni bir sürüm olarak, gerekçesiyle ve eskisi saklanarak değiştirilir. Bölüm 5 ve sonrası kuralın uygulanmasının sonucudur.

## 1. Soru

Bugünkü kira: `50 m2 x TCMB birim kira (TL/m2)`. TCMB birim kirası değerleme tabanlıdır, yeni kiracı kirasıdır ve tüm daire büyüklüklerinin ortancasıdır. Şüphe: küçük dairenin TL/m2 kirası daha yüksektir; 50 m2'lik 1+1 için kira bu yüzden düşük kalıyor olabilir. Soru: bu şüpheyi kiraya bir prim (çarpan) olarak koymaya yetecek kanıt var mı?

Çarpan, yalnızca `kira = 50 x kira_m2 x prim` biçiminde girer. Başka kaleme (gıda, ısınma, ulaşım, diğer) dokunulmaz. Lokanta, aidat ve eğitim sepete eklenmez; ev 1+1 kalır; ulaşım değişmez.

## 2. Hiçbir dış maaş rakamı karara girmez

Türk-İş yoksulluk/açlık sınırı, asgari ücret, SGK kazancı ya da başka bir maaş/yaşam maliyeti rakamı bu karara girmez; eşik bunlara yaklaşmak için ayarlanmaz. Türk-İş oranı yalnızca sonuç raporunda gösterilir. Karar yalnızca prim kanıtının kendi kalitesine bakar.

## 3. Karar kuralı

Prim UYGULANIR ancak ve ancak aşağıdaki Ö1-Ö5'in HEPSİ sağlanırsa. Biri sağlanmazsa prim UYGULANMAZ (`yontem: yok`), yalnızca duyarlılık olarak raporlanır.

Tanımlar:

- **Kaynak** = bağımsız bir veri üretim süreci (kurum + örneklem). Aynı kaynağın farklı dönemleri ve ondan türetilen (ekstrapolasyonlu) satırlar tek kaynak sayılır. Güvenilirliği `dogrulanamadi` olan satır (okunamayan sayfadan arama özeti, tek uzman beyanı) kaynak sayılmaz.
- **Kaynak oranı** = kaynağın "1+1 ya da 50 m2 eşdeğeri / tüm konutlar" birim kira oranı. Kaynağın 50 m2 eşdeğeri satırları kullanılır (ham 1+1 ortalaması 65 m2'dir, hedef 50 m2'dir).
- **Hedef dönem** = 2026-3Ç (TCMB birim kirasının en son çeyreği).

Her kaynak için (hepsi sağlanırsa kaynak "kullanılabilir" sayılır):

- **Ö1 Yön ve güven aralığı.** Kaynağın bütün 50 m2 eşdeğeri satırlarında `oran_alt` (yuvarlama ve ekstrapolasyon belirsizliğini içeren aralığın alt ucu) 1,0'ın üstünde olmalı.
- **Ö2 Güncellik.** Kaynağın son ölçüm döneminin sonu ile hedef dönem arası en çok 36 ay. Gerekçe: Türkiye'de kira düzeyi bu sürede birkaç kat değişir; aynı kaynağın iki ardışık çeyreği arasında bile oran 0,11 oynamıştır (1,33 -> 1,44), yani oranın yıllar boyunca sabit kaldığı kanıtlanmadan taşınamaz.
- **Ö3 TCMB tabanına dönüşüm ölçülmüş olmalı.** Kaynağın "tüm konutlar" tabanı (ortalama büyüklük, ilan/sözleşme/değerleme, ortalama/ortanca farkları) TCMB tabanıyla aynı dönemde en az 10 ilde karşılaştırılmış olmalı (`data/kucuk_daire_taban_kontrol.csv`); her ilde kaynak/TCMB oranı 0,75-1,25 aralığında ve il ortancası 1,0 +- 0,15 olmalı. Prim bir oran olduğundan seviye farkı büyük ölçüde sadeleşir, ama bu yalnızca iki taban aynı şeyi ölçüyorsa doğrudur; bu yüzden ölçülmeden kabul edilmez. Taban kontrolü olmayan kaynak bu koşulu sağlamaz.

Kümenin geneli için:

- **Ö4 İki bağımsız kaynak, aynı yönde.** En az 2 bağımsız kullanılabilir kaynak (Ö1-Ö3'ü sağlayan) ve ikisinde de oran > 1.
- **Ö5 Veri türü.** Kullanılabilir kaynaklardan en az biri sözleşme/değerleme kirasına dayanır ya da örneklem büyüklüğü yayımlanmış (n >= 500) ilan/anket verisidir. Örneklem büyüklüğü bilinmeyen ilan ortalaması tek başına yetmez.

### Uygulanırsa biçim

- **Ulusal tek oran mı, bölge oranı mı.** Kanıtın izin verdiği en basit biçim: ulusal tek oran. Bölge (İBBS-2) oranı ancak her bölge için kullanılabilir kaynakta ayrı ölçüm varsa ve bölgeler arası fark ölçüm belirsizliğinden büyükse seçilir. Kaynaklarda il/bölge kırılımı yoksa ulusal.
- **Oran değeri.** Nokta: kullanılabilir kaynakların nokta oranlarının EN KÜÇÜĞÜ (muhafazakâr). `alt` = kaynakların en küçük `oran_alt`'ı, `ust` = en büyük `oran_ust`'ı.
- **Kira aralığı.** `net_alt90`, `net_ust90` kira aralığının uçlarıyla ve prim aralığının uçlarıyla birlikte yeniden hesaplanır: `kira_alt = 50 x alt90_m2 x prim_alt`, `kira_ust = 50 x ust90_m2 x prim_ust` (en geniş zarf, çarpımsal). Gözlenen 74 ilde kira aralığı sıfır genişliktedir; oradaki aralık yalnızca primin belirsizliğinden gelir.

### Uygulanmazsa

`kucuk_daire_primi.yontem: yok` kalır; çıktı bayt bayt eskisidir. Duyarlılık ayrıca raporlanır: prim 1,10 / 1,20 / 1,30 için Ankara ve 81 il ortanca neti (`cikti/kucuk_daire_duyarlilik.csv`); kaynakların kendi oranları da (`oran` ve `oran_alt`/`oran_ust`) aynı tabloya ayrı satır olarak girer.

## 4. Test bağlama

- Kural, `gecim81/kucuk_daire.py::karar_ver` içinde veri dosyalarından makineyle değerlendirilir; her koşulun geçip geçmediği `cikti/kucuk_daire_karar.csv` dosyasına yazılır.
- `config/sepet.yaml` > `konut.kucuk_daire_primi.yontem` karar sonucuyla tutarlı olmalıdır: testte karar "uygula" değilse yöntem `yok` olmak zorundadır (sonuç ve ayar birbirinden kopamaz).
- `yok` seçiliyken çıktı, `cikti/kucuk_daire_oncesi_maas.csv` ile bayt bayt aynıdır. Prim uygulandığında yalnızca kira ve türevleri değişir; prim >= 1 ise kira artar.

## 5. Sonuç


### 5.1 Karar: prim UYGULANMADI (`yontem: yok`)

Kural `gecim81/kucuk_daire.py::karar_ver` ile `data/kucuk_daire_prim.csv` ve `data/kucuk_daire_taban_kontrol.csv` üzerinde çalıştırıldı (`cikti/kucuk_daire_karar.csv`). İki bağımsız kaynak ve doğrulanamayan üçüncü bir beyan vardı:

| Kaynak | Oran (50 m2 eşdeğeri) | Alt-üst uç | Yaş (ay) | Taban kontrolü (il) | n | Ö1 | Ö2 | Ö3 | Kullanılabilir |
|---|---:|---:|---:|---:|---:|:-:|:-:|:-:|:-:|
| Endeksa + Hürriyet Emlak, ilan, Türkiye (2019-4Ç ve 2020-1Ç, tek kaynak) | 1,456 | 1,347 - 1,812 | 78 | 4 (Endeksa/TCMB 0,97-1,15, ortanca 1,05) | yayımlanmamış | geçti | KALDI | KALDI | hayır |
| Yayar ve Bursal (2019), TÜİK HBS 2017 hedonik model, mevcut kiracı | 1,878 | 1,827 - 1,930 | 105 | 0 | 2.796 | geçti | KALDI | KALDI | hayır |
| Hürriyet, Ankara uzman beyanı (+%80) | 1,80 | yok | - | - | - | kaynak sayılmadı (`dogrulanamadi`) | | | |

- **Ö1 (iki kaynakta da alt uç > 1,0)** sağlandı: iki bağımsız kaynak aynı yönü gösteriyor. Küçük dairenin m2 kirasının daha yüksek olduğu yönünde kanıt vardır; kararı belirleyen yön değil, ölçeğin 2026 ve TCMB tabanına taşınabilirliğidir.
- **Ö2 (güncellik)** iki kaynakta da kaldı: en yeni ölçüm 2020-1Ç (78 ay önce) ve 2017 (105 ay önce); 36 ay sınırı aşıldı. Aynı Endeksa serisinde oran bir çeyrekte 1,33'ten 1,44'e (+0,11) kaymıştır.
- **Ö3 (TCMB tabanı ölçülmüş)** iki kaynakta da kaldı: Endeksa için taban kontrolü yalnız 4 ilde yapılabildi (en az 10 gerekir; değerler arama aracının sayfa özetinden alındı, ham veri saklanamadı, 4 ilin ikisinin tarihi doğrulanamadı); HBS için TCMB tabanıyla hiçbir karşılaştırma yoktur.
- **Ö4** kaldı: kullanılabilir kaynak sayısı 0 (en az 2 gerekir). **Ö5** sağlanmadı: kullanılabilir kaynak yok (HBS örneklem büyüklüğü yeterli olsa da kaynak olarak kullanılamıyor; Endeksa'nın örneklemi bilinmiyor).
- **Ö2 kaldırılsa bile karar değişmez** (`tests/test_kucuk_daire.py::test_gercek_veride_karar_guncellik_kosulu_olmadan_da_ayni`): iki kaynak da Ö3'te kalır. Yani karar yalnız güncellik koşuluna dayanmaz; asıl eksik, kaynak tabanının TCMB tabanına bağlanamamasıdır.

Sonuç: prim kiraya UYGULANMAZ; `config/sepet.yaml` > `konut.kucuk_daire_primi.yontem: yok`. Çıktılar eski çıktıyla bayt bayt aynıdır (`cikti/kucuk_daire_oncesi_maas.csv`; `cikti/kucuk_daire_etkisi.csv` tüm illerde sıfır fark gösterir).

### 5.2 Duyarlılık (hesaba girmez)

`python -m gecim81.kucuk_daire` sepet hattını gerçekten yeniden çalıştırır (`cikti/kucuk_daire_duyarlilik.csv`). Net, 1,05 dahil, 10 TL'ye yuvarlı değil ham:

| Prim | Ankara kira | Ankara net | Fark | 81 il ortanca net | Fark |
|---|---:|---:|---:|---:|---:|
| Yok (taban) | 12.704 | 32.989 | - | 28.722 | - |
| 1,10 | 13.974 | 34.323 | +1.334 (+%4,0) | 29.599 | +877 (+%3,1) |
| 1,20 | 15.244 | 35.657 | +2.668 (+%8,1) | 30.507 | +1.785 (+%6,2) |
| 1,30 | 16.515 | 36.991 | +4.002 (+%12,1) | 31.397 | +2.674 (+%9,3) |
| Endeksa 50 m2 oranı 1,456 (yaş 78 ay, tabanı bağlanmamış) | 18.494 | 39.069 | +6.080 (+%18,4) | 32.776 | +4.054 (+%14,1) |
| HBS oranı 1,878 (yaş 105 ay, mevcut kiracı kirası) | 23.857 | 44.700 | +11.711 (+%35,5) | 36.785 | +8.063 (+%28,1) |

Her 0,10'luk prim Ankara neti yaklaşık +1.334 TL, ortanca neti yaklaşık +880 TL oynatır (kira x 0,10 x 1,05; doğrusal, testli). Yani şüphe doğruysa yön yukarıdır ve büyüklüğü 1.300-6.000 TL aralığındadır; ama bu aralığın hangi noktasının doğru olduğu mevcut kanıtla belirlenemez. Aşağıdaki Türk-İş oranı yalnızca rapordur; karara girmedi, eşik ona yaklaşmak için ayarlanmadı.

### 5.3 Prim uygulanırsa (hazır, kapalı)

Uygulama düzeneği hazırdır ve testlidir; bir kez kanıt koşulları sağlanınca yalnızca config değiştirilir:

```yaml
konut:
  kucuk_daire_primi:
    yontem: ulusal          # ya da bolge
    ulusal: {oran: ..., alt: ..., ust: ...}
```

- `sepet.kucuk_daire_primi_il` kira çarpanını il başına verir; `yok` 1,0'dır, kira `50 x kira_m2 x kucuk_konut_duzeltmesi x prim` olur, başka kalem değişmez.
- `hesapla`, `net_alt90`/`net_ust90`'ı kira aralığının uçlarını prim aralığının uçlarıyla çarparak hesaplar (gözlenen 74 ilde aralık yalnızca primden gelir).
- Karar "uygulanmaz" iken config `yok`tan farklıysa test başarısız olur (`test_gercek_veride_karar_ve_config_tutarli`), karar "uygula" iken `yok` ise de.
- `bolge` yöntemi İBBS-2 koduna göre çarpan okur; eksik bölgede sessiz 1,0 yerine hata verir. Mevcut kanıtta bölge kırılımı yoktur; bölge yöntemi şimdilik kullanılacak veri yoktur.

### 5.4 Sınırlar ve açık kalan

- Kaynakların ikisi de 2017-2020 verisidir ve ulusaldır; 2026 için il kırılımlı ya da oda kırılımlı bir TCMB/TÜİK/GYODER serisi yoktur (`gecim81/kucuk_daire_veri.py` başlığı ve `data/ham/kucuk_daire/oda_kirilimi_yok/`).
- Kural, kanıt kazanılırsa yeniden çalıştırılır: `data/kucuk_daire_prim.csv` ve taban kontrolüne en az 10 ilde, ham dosyası saklı, güncel (<= 36 ay) bir kaynak eklendiğinde `python -m gecim81.kucuk_daire` kararı kendisi verir. Bunun için gereken eksik: oda ya da büyüklük kırılımlı, il düzeyinde, 2024-2026 dönemi bir kira serisi.
- Yöntem uyarısı: HBS katsayısı (0,002) 3 ondalığa yuvarlanmıştır ve oda sayısı sabit tutulmuş bir koşullu (hedonik) etkidir; prim 1,88 bu yüzden Endeksa'nın 1,35-1,46 değerinden belirgin yüksektir ve yalnızca yön teyidi olarak okunmalıdır.
- Küçük daire kira primi dışında sepete dokunulmadı: gıda, ısınma, ulaşım ve diğer kalemler, lokanta/aidat/eğitim kararları aynıdır.

### 5.6 Kararın niteliği: kural bu kanıtla fiilen "yok" der, bu gerçek bir ürün kararıdır

Denetim bulgusu (yeniden üretildi, doğru): kural kanıt toplandıktan sonra yazıldığı için Ö2 ve Ö3 eşikleri eldeki iki kaynağın eksiklerine göre konmuştur. Ö3 yapısı gereği şunu yapar:

- HBS (Yayar ve Bursal, hedonik model, mevcut kiracı) için TCMB tabanıyla il bazında karşılaştırma yapılamaz: yayımlanmış bir model katsayısıdır, karşılaştırılacak il birim kirası yoktur. Ö3 HBS için bu veriyle sağlanamaz (`n_il_taban_kontrol` = 0).
- Endeksa için 10 ilde, ölçüm döneminin (2019-4Ç, 2020-1Ç) ilan verisi bulunamadığından Ö3 sağlanamaz; eldeki kontrol bugünkü Endeksa sayfasından 4 ildir.
- Sonuç: bu kanıtla kural "her zaman yok" demektir. Ö2'yi kaldırmak kararı değiştirmez (`test_gercek_veride_karar_guncellik_kosulu_olmadan_da_ayni`); karar yalnızca Ö3'e bağlıdır. Yalnız Ö1 (yön) ve Ö5 (veri türü) uygulansaydı karar "uygula" olurdu ve nokta oran 1,456 çıkardı (`test_gercek_veride_yalniz_yon_ve_veri_turu_olsaydi_prim_uygulanirdi`).
- "Prim yok" bir ölçüm değil, 1,0'lık örtük bir nokta tahminidir. İki bağımsız kaynağın aralık alt uçları 1,0'ın üstündedir (Endeksa 1,347; HBS 1,827); 1,0 iki aralığın da dışında kalır. Elde "prim sıfırdır" diyen hiçbir kanıt yoktur; elde "prim 1'den büyük, ama büyüklüğü ve 2026'ya taşınabilirliği ölçülemedi" diyen kanıt vardır.

Bu nedenle seçim bir mühendislik ayarı değil ürün kararıdır ve kullanıcıya bırakılır. Seçenekler (Bölüm 5.2 tablosundan; hiçbiri uygulanmadı, `config/sepet.yaml` `yok` olarak kaldı):

| Seçenek | Dayanak | Ankara net | 81 il ortanca net |
|---|---|---:|---:|
| A. Prim yok (şimdiki) | Kural sonucu: kanıt koşulları sağlanmadı; örtük oran 1,0 | 32.989 | 28.722 |
| B. Muhafazakâr prim 1,10 | Yön kanıtı var, büyüklük kanıtı yok; iki kaynağın alt uçlarının (1,347 ve 1,827) çok altında | 34.323 (+1.334, +%4,0) | 29.599 (+877, +%3,1) |
| C. Endeksa 50 m2 oranı 1,456 | Kaynağın kendi oranı; yaş 78 ay, tabanı TCMB'ye bağlanmamış | 39.069 (+6.080, +%18,4) | 32.776 (+4.054, +%14,1) |

B ya da C seçilirse bu, mevcut kuralın elle aşılması olarak değil, gerekçesiyle yazılmış yeni bir kural sürümü olarak (eski sürüm saklanarak; `config/sepet.yaml` `yontem: ulusal`) uygulanmalıdır. Hiçbir dış maaş rakamı (Türk-İş, asgari ücret) bu seçimin gerekçesi olamaz.

### 5.5 Sonuç raporu (yalnız bilgi)

Prim uygulanmadığı için çıktı değişmedi: Ankara neti 32.989 TL (brüt 40.446), İstanbul 45.369 (60.645), İzmir 35.472 (44.497), Ağrı 25.120 (29.553); 81 il ortanca neti 28.722 TL. Gereken net maaşın net asgari ücretin (28.075,50 TL) üstünde olduğu il sayısı 50/81. Türk-İş oranı (Ankara, yalnızca rapor) 0,647; ±%25 ölçütü sağlanmıyor ve gevşetilmedi (`tests/test_hesapla.py` xfail testine dokunulmadı).


### 5.7 Kullanıcı kararı (2026-12-20): B seçeneği, temkinli prim 1,10

Kanıt kuralı (Bölüm 3) değiştirilmedi ve kararı hâlâ "uygulanmaz"dır (`cikti/kucuk_daire_karar.csv`). Bölüm 5.6'daki seçenekler kullanıcıya sunuldu; kullanıcı **B'yi** seçti: ulusal prim **1,10**, aralık **alt 1,0** (prim yok) – **üst 1,456** (Endeksa 50 m2 eşdeğeri). Bu bir ürün kararıdır, kanıt kuralının geçmesi değildir; config'te `kullanici_karari` alanıyla kayıtlıdır ve test (`test_gercek_veride_karar_ve_config_tutarli`) kanıt kararı 'uygulanmaz' iken primi yalnızca bu kayıt varsa kabul eder.

Etki (hesapla çıktısı, net TL/ay): Ankara 32.989 → 34.323 (brüt 42.622), İstanbul 45.369 → 47.864, İzmir 35.472 → 37.023, Ağrı 25.120 → 25.703, Mardin 24.595 → 25.202; 81 il ortancası 28.722 → 29.599; net asgari ücretin üstünde kalan il 50 → 59. Prim aralığı nedeniyle gözlenen 74 ilde de `net_alt90`–`net_ust90` artık sıfır genişlikte değildir (Ankara 32.989–39.071). Rakamlar Bölüm 5.2 duyarlılık tablosundaki 1,10 satırıyla aynıdır.
