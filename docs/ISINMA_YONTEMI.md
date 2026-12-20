# Doğalgazda il bazında ısınma ölçeklemesi

Bu belge `config/sepet.yaml` > `enerji_su.dogalgaz.iklim_olcekleme` ve `gecim81/isinma.py` için yöntem kararlarını ve ölçümlerini taşır. Bölüm 1-4 aday hataları HESAPLANMADAN önce yazıldı (karar önce, sonuç sonra); Bölüm 5 sonuçlardır ve 1-4'ü değiştirmez. Önceden bilinen tek şey veri raporundaki açıklayıcı özetti: il HDD'si ile il hane başı tüketimi arasında pozitif ilişki (Pearson 0,79) ve yüksek bir kesişim. Hiçbir adayın hatası bu kararlar yazılırken hesaplanmamıştı.

## 1. Sorun

`enerji_su.dogalgaz` bugün her ilde aynı: 48,1 m3/ay x 19,5571 TL = 940,70 TL (ulusal hane ortalaması 85,9 m3/ay x 0,5603 oda oranı). Erzurum ile Antalya aynı gazı yakar. Soğuk illerde enerji kalemi eksik, ılıman illerde fazla sayılır.

## 2. Kural

```
gaz_il (m3/ay) = taban + isinma_ulusal x f(HDD_il)
taban          = t x 48,1             (yaz tüketiminden gelen sıcak su + pişirme; İLE GÖRE ÖLÇEKLENMEZ)
isinma_ulusal  = (1 - t) x 48,1
```

- `t` (taban payı) = GAZBİR ULUSAL hane başı konut tüketiminin Temmuz-Ağustos ortalaması x 12 / yıllık toplam, son 12 ay (Ekim 2025 - Eylül 2026; `data/isinma_gaz_bolge_ozet.csv`, ULUSAL satırı, `yaz_taban_tem_agu_m3_ay`, `yillik_m3`). Temmuz-Ağustos seçildi çünkü ısınmasız aylardır; Haziran-Eylül'de soğuk bölgelerde ısınma kalır (bölge farkı bunu gösterir). Değer koda yazılmaz, dosyadan okunur.
- `isinma_ulusal` = ulusal hane başı ortalamanın taban dışındaki kısmı.
- `HDD_il` = `data/isinma_hdd_il.csv` > `hdd` (MGM gün-derece, il merkezi istasyonu, 2011-2025 ortalaması).
- 48,1 m3 (`miktar_aylik_yillik_ortalama`) DEĞİŞMEZ; ulusal düzey korunur, yalnızca iller arası dağılım değişir.

### 2.1 Adaylar

| Aday | f(HDD_il) | Serbest parametre |
|---|---|---|
| A0 | 1 (bugünkü sabit değer; `sabit_ulusal`) | yok |
| A1 | HDD_il / HDD_ref (orantılı; `orantili_hdd`) | yok |
| A2 | (HDD_il / HDD_ref)^b (`us_hdd`) | b |

A2, b=0'da A0'ı ve b=1'de A1'i içerir (iç içe aileler). Bu yüzden A2 eğitim içi hatada hiçbir zaman A1'den kötü olamaz; karar bu yüzden dışarıda-bırakmalı hataya göre verilir (Bölüm 3).

### 2.2 HDD_ref ve ulusal ortalamanın korunması

HDD_ref her aday için, ulusal ortalamayı koruyacak biçimde kurulur: ağırlık `w_il` = TÜİK 2021 doğalgazlı hane sayısı (`data/ham/tuik_isinma_yakiti_2021.xls`, `hane_sayisi x dogalgaz_pay`; `veri.oku_isinma_yakiti()`), ve

```
sum_il w_il x f(HDD_il) / sum_il w_il = 1       =>   HDD_ref(b) = ( sum w x HDD^b / sum w )^(1/b)     (b=1: ağırlıklı HDD ortalaması)
```

Böylece `sum w x gaz_il / sum w` = 48,1 m3. Test: ağırlıklı ortalama 48,1'i 0,1 m3 içinde korur. Gaz kullanmayan illerin ağırlığı küçüktür ama sıfır değildir; hepsi formülü aynen alır (Bölüm 6).

## 3. Seçim ölçütü (önceden yazıldı)

### 3.1 Gözlem

**Birincil gözlem:** EPDK 2025 Doğal Gaz Piyasası Gelişim Raporu Eki, il bazında konut satışı (Tablo 13) / yıl sonu toplam abone (Tablo 8) = il hane başı yıllık konut tüketimi (`data/isinma_gaz_il.csv`, `hane_basi_m3_yil`), 81 il, n=81. Göreli biçim: `obs_il / G`, `G = sum(konut) / sum(abone)` (ulusal, abone ağırlıklı). `G` iki yönde de ulusal bilinen girdi sayılır (48,1'in dayanağı olan ulusal düzey), il düzeyinde uydurulan parametre değildir.

**İkincil gözlem:** GAZBİR 7 coğrafi bölge, son 12 ay yıllık hane başı m3 / ULUSAL (`data/isinma_gaz_bolge_ozet.csv`, n=7). Bölge tahmini: bölgedeki illerin aday tahminlerinin `w` ağırlıklı ortalaması (`data/isinma_gaz_bolge_iller.csv`).

Tahmin (göreli): `tahmin_il = t + (1 - t) x f(HDD_il)`; yani `gaz_il / 48,1`. Bu, ürünün (sepete giren) tam olarak kendisidir: ek bir yeniden normalleştirme yapılmaz.

### 3.2 Ölçüt

Dışarıda-bırakmalı (leave-one-out) ortalama mutlak yüzde hata:

```
MAPE = ortalama_i( |tahmin_i - gozlem_i| / gozlem_i ) x 100
```

- Birincil: her il sırayla dışarıda bırakılır; A2'nin `b`'si kalan 80 ilde, eğitim MAPE'sini en küçük yapan değer olarak seçilir (b ızgarası: [0, 2], adım 0,01; HDD_ref bu b için yeniden kurulur). A0 ve A1'de parametre yoktur: LOO hatası düz hatadır.
- İkincil: her bölge sırayla dışarıda bırakılır, b kalan 6 bölgede uydurulur (aynı ızgara ve ölçüt).
- Ayrıca raporlanır, KARARA GİRMEZ: abone ağırlıklı birincil MAPE, takvim 2025 bölge gözlemiyle ikincil MAPE, b'nin il-dışarıda dağılımı (min-maks), A0'a göre eşli (paired) mutlak hata farkının bootstrap %95 aralığı.

### 3.3 Karar kuralı

1. Bir ölçekleme (A1 ya da A2) yalnızca şu koşulda kullanılabilir: birincil LOO MAPE'si A0'ınkinden KÜÇÜK ve ikincil LOO MAPE'si A0'ınkinden büyük DEĞİL.
2. A2, A1'den sonra gelir: A2 yalnızca hem A0'ı hem A1'i birincilde geçerse ve ikincilde A1'den kötü değilse kullanılır.
3. Hiçbir aday koşulu sağlamazsa `sabit_ulusal` kalır.
4. Eşit hata durumunda sadelik: parametresiz olan seçilir.

Eşik ve ızgara sonuç görüldükten sonra değiştirilmez. Kural kod olarak `isinma.secim()` içindedir; `config/sepet.yaml`'daki yöntem anahtarının bu kuralın çıktısıyla aynı olduğunu testler ölçer.

## 4. Gözlemin sınırları (baştan)

- **Gözlem sayısı.** Birincil n=81 (il), ikincil n=7 (bölge); ikincili 6 bölgede b uydurmak çok zayıf bir sınamadır. Karar iki gözlemle de uyumlu olmalıdır ama birincil daha güçlüdür.
- Il gözlemi tek yıl (2025), HDD ise 2011-2025 ortalamasıdır; 2025 hava yılı ortalamadan sapabilir.
- EPDK il hane başı değerinin PAYDASI toplam aboneyi (ticari dahil) ve yıl SONU abone sayısını içerir (yıl içinde yaklaşık %4 artar): il tüketimi abone başına hafif düşük çıkar, ticari abone payı il ilden değişir. Konut abone sayısı il bazında yayımlanmaz.
- Doğalgaz ağı illerde farklı olgunlukta; yeni bağlanan ilde abone başı tüketim düşük olabilir (bağlı hanenin tamamı ısınmıyor olabilir).
- Il HDD'si il merkezi istasyonudur; il içi iklim farkı (Muğla, Antalya yüksek kesimleri) yoktur. Muğla için bu varsayım ayrıca sınandı (Bölüm 10): kural istisna önermedi, duyarlılık -158 ile -289 TL/ay.
- Veri raporuna göre il HDD'si ile hane başı tüketim arasında Spearman 0,645, Pearson 0,787: tüketimin bir kısmı HDD ile açıklanamaz. Bu, A0'dan iyi olmanın kolay olduğu anlamına GELMEZ; MAPE bu gürültüyü de sayar.

## 5. Sonuçlar

Üretim: `python -m gecim81.isinma` (tablo `cikti/isinma_aday_hatalari.csv`). Taban payı `t` = 0,1820 (Tem-Ağu 15,69 m3/ay x 12 / 1.034,5 m3/yıl; taban = 8,75 m3/ay), ulusal G = 950,2 m3/yıl (EPDK).

| Aday | Birincil LOO MAPE (il, n=81) | İkincil LOO MAPE (bölge, n=7) | Abone ağırlıklı birincil | İkincil, takvim 2025 | Eğitim içi MAPE |
|---|---:|---:|---:|---:|---:|
| A0 sabit_ulusal | %12,52 | %8,80 | %9,23 | %9,13 | %12,52 |
| A1 orantili_hdd | %22,68 | %15,43 | %16,87 | %13,11 | %22,68 |
| A2 us_hdd (b=0,35) | %9,24 | %7,49 | %6,86 | %7,15 | %9,11 |

- **A1, A0'dan kötü** (22,7 > 12,5): HDD'ye tam orantılı ölçekleme eğimi gözlenenden çok daha dik. Kural 1 gereği A1 kullanılmaz. A0'a göre eşli mutlak hata farkının (bootstrap, 2.000 çekiliş, yüzde puan) ortalaması +10,16, %95 aralığı [+5,56, +14,97].
- **A2, hem A0'ı hem A1'i geçer** (9,24 < 12,52 < 22,68; bölge: 7,49 < 8,80 < 15,43). A0'a göre fark -3,28 puan, %95 aralığı [-5,80, -0,84] (sıfırı içermiyor). Abone ağırlıklı ve takvim 2025 duyarlılıkları da aynı sıralamayı verir (karara girmez).
- **b = 0,35** (tüm 81 ilde); dışarıda-bırakmalı b her katta 0,34-0,35; yani tek bir ile bağlı değil, ızgara sınırına (0 ve 2) uzak. A2'nin eğitim içi hatası (9,11) LOO hatasına (9,24) çok yakın: aşırı uydurma belirtisi yok.
- **Seçim (`isinma.secim()`): `us_hdd`.** `config/sepet.yaml` > `iklim_olcekleme.yontem: "us_hdd"`; testler anahtarın kuralın çıktısıyla aynı olduğunu ölçer.

b = 0,35 küçük bir üstür: HDD iki katına çıkınca ısınma payı yalnızca 2^0,35 = 1,27 kat artar. Erzurum/Antalya HDD oranı 5,6; gaz miktarı oranı 63,9/39,0 = 1,64 (taban dahil). Sonuç miktarları: en düşük Mersin 35,7 m3, en yüksek Ardahan 65,0 m3; Ankara 52,5, İstanbul 45,8, Erzurum 63,9, Antalya 39,0. 27 il ulusal 48,1'in altındadır. Bölge çarpanları (miktar / 48,1, `w` ağırlıklı): Doğu Anadolu 1,168, İç Anadolu 1,110, Karadeniz 1,025, Güneydoğu 0,993, Marmara 0,962, Ege 0,919, Akdeniz 0,873. Doğu çarpanı >= 1 testi geçer (GAZBİR son 12 ay gözlemi 1,276; model gözleme göre biraz aşağıda).

### 5.1 Karar sonrası yan gözlem (karara girmedi)

Kademeli tarife limit tablosu (Bölüm 7) indirildikten SONRA, limitler `aylık ortalama tüketimin %75 fazlası` olarak tanımlandığından il kış tüketiminin bağımsız bir göstergesi olarak baktım: Aralık 2026 limitiyle model miktarı Spearman 0,962 (Pearson 0,966), HDD ile Spearman 0,962; EPDK yıllık il gözlemiyle Spearman 0,663. Yani il sıralaması kış ayı için HDD ile çok uyumlu; EPDK yıllık gözlemdeki gürültü (ticari abone karışımı, yıl sonu abone sayısı) b'yi aşağı çekmiş olabilir. Aralık limitinin Erzurum/Antalya oranı 4,41 iken modelin yıllık oranı 1,64'tür; bu iki oran aynı şey değildir (biri tek kış ayı, öbürü taban dahil yıllık ortalama) ve doğrudan karşılaştırılmaz. Seçim kuralı bu bakıştan sonra DEĞİŞTİRİLMEDİ, b yeniden uydurulmadı; olası etki yönü: gerçek eğim daha dikse soğuk illerde enerji hâlâ eksik, sıcak illerde fazla sayılıyor demektir (yani bu sürüm farkı olduğundan küçük gösteriyor olabilir).

## 6. Gaz kullanmayan iller

TÜİK 2021'de 81 ilin 48'inde doğalgaz payı %50'nin altındaydı (Artvin %5,3, Hakkari %8,5, Ağrı %16,7). `config/sepet.yaml` > `yakit_alternatifi` basitleştirmesi sürer: her il, fiilen ne yaktığına bakılmaksızın, aynı doğalgaz-eşdeğeri formülünü alır (`taban + ısınma x f`). Kömür, odun ve ev tüpünün TÜFE fiyatı olmadığından ayrı modellenmez. Bu illerin `w` ağırlığı küçüktür (HDD_ref ve ulusal ortalama büyük ölçüde gazlı illerce belirlenir), ama formül onlar için de uygulanır; gerçek yakıt maliyeti doğalgaz eşdeğerinden farklı olabilir. Gözlem tarafında EPDK il hane başı değeri yalnızca doğalgaz abonelerini kapsar; gaz ağı olmayan ilde gözlem küçük bir abone kümesine dayanır (en az 12.600 abone).

## 7. Kademeli tarife (yalnızca rapor; hesaba girmez)

Kaynak: BOTAŞ, "Konut tüketicileri için aylık ortalama tüketim miktarlarının %75 fazlası olacak şekilde belirlenen kademeli fiyat uygulamasına esas il bazında aylık doğalgaz tüketim limitleri (Sm3)" (Kasım 2026 ve Aralık 2026 sütunları): `https://www.botas.gov.tr/uploads/dosyaYoneticisi/188939-aylik-tuketim-limitleri1.pdf`. Ham dosya `data/ham/isinma/botas_limit/`, temiz tablo `data/isinma_botas_limit.csv` (81 il), ayrıştırma `python -m gecim81.isinma --kademe`. Aynı sitedeki ikinci PDF (`kfu_limitler.pdf`, 12 aylık) daha eski bir sürümdür (Aralık limitleri bugünküyle uyuşmuyor) ve kullanılmadı. Ocak 2027 limiti bu tabloda yok.

Rapor (`cikti/isinma_kademe_kontrol.csv`): 1+1 tüketimi = `taban_ay + (ulusal_ay - taban_ay) x f(HDD_il)`, `ulusal_ay` = GAZBİR ULUSAL hane başı m3 x 0,5603.

| Karşılaştırma | Limiti aşan il | En yüksek oran (tüketim / limit) |
|---|---:|---|
| Aralık 2025 tüketimi, Aralık 2026 limiti (yapılandırılan yöntem) | 0 / 81 | Mersin 0,42 |
| Ocak 2026 tüketimi, Aralık 2026 limiti (üst sınır: Ocak limiti yok) | 0 / 81 | Mersin 0,74 |
| Ocak 2026 tüketimi, Aralık limiti, `sabit_ulusal` (her ilde 48,1 ölçeği) | 1 / 81 | Mersin 1,05 |

Yani ılıman, düşük limitli illerde (Mersin 106,4 m3, Antalya 157,9, Adana 155,9) tek kişilik 1+1'in kış tüketimi limitin altında kalır; sabit ulusal değer Mersin'de Ocak için limiti aşardı, il bazlı ölçekleme bunu da gideriyor. Kasım limitleri çok daha düşüktür (Mersin 24,7 m3); Kasım tüketimi bu raporda hesaplanmadı (ay profili yöntemin dışında). Kademe aşımı maaş hesabına katılmadı; aşım olsaydı o ayın tüm tüketimi ikinci kademe fiyatından faturalanırdı (BOTAŞ toptan Kademe-1 10,625, Kademe-2 18,000 TL; abone fiyatı farklıdır).

## 8. Sınırlar (özet)

- Il gözlemi tek yıl (2025) ve gürültülü; b'nin güven aralığı geniştir (LOO b'leri dar ama aynı veriye dayanır). Bölge sınaması 7 gözlemdir.
- Taban sabit tutuldu (ulusal 8,75 m3/ay); Doğu Anadolu'da yaz tabanı 18,65, Akdeniz'de 10,65 m3/ay (hane başı), yani taban da bölgeye göre değişir ama kural gereği ölçeklenmedi. Ayrıca kışın soğuk şebeke suyu sıcak su ihtiyacını artırır; taban yaz değeriyle sabit kabul edildi.
- 48,1 m3 kendisi 2025 Ocak-Ekim ve 2024 Kasım-Aralık gözlemine dayanır; GAZBİR son 12 ay 1.034,5 m3 (config 1.031) ile uyumlu, ulusal düzey bu iş kapsamında DEĞİŞTİRİLMEDİ.
- Il HDD'si il merkezi istasyonudur; Muğla'da MUĞLA istasyonu iç kesimdir (HDD 1.698,9; kıyı ilçeleri 470-900). Önceden yazılan ölçütle sınandı ve istisna uygulanmadı (Bölüm 10); Muğla neti kıyı HDD'siyle 158-289 TL/ay daha düşük olurdu.
- Kullanıcı kararı gereği Türk-İş ya da başka bir maaş/yaşam maliyeti rakamı yöntem seçiminde ve ayarda kullanılmadı.

## 9. Geri dönüş ve tekrar üretme

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma            # aday hata tablosu (cikti/isinma_aday_hatalari.csv)
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma --kademe   # BOTAŞ limit tablosu + kademe kontrolü
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma --mugla    # Muğla istasyon temsil sınaması (cikti/isinma_mugla_duyarlilik.csv)
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.hesapla           # maaş çıktısı
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma --etki     # cikti/isinma_etkisi.csv (önce/sonra)
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.karsilastir
```

Eski davranışa dönmek için `config/sepet.yaml` > `iklim_olcekleme.yontem` değerini `sabit_ulusal` yapın ve `hesapla` ile `karsilastir`'i yeniden çalıştırın; çıktı `cikti/isinma_oncesi_maas.csv` ile bayt bayt aynıdır (`tests/test_isinma.py::test_sabit_ulusal_eski_ciktiyi_birebir_verir`). Bu durumda `secim()` ile config uyuşmaz ve `test_config_yontemi_onceden_yazilan_kuralin_cikti` bilinçli olarak uyarır. Yeni veri (GAZBİR/EPDK/MGM) gelirse `gecim81.isinma_veri` yeniden çalıştırılır, `python -m gecim81.isinma` kuralı yeniden uygular.

## 10. Muğla istasyon temsil sınaması (denetim bulgusu)

Bu bölümün 10.1-10.3 kısmı sonuçlar HESAPLANMADAN önce yazıldı; 10.4 sonuçlardır ve öncekileri değiştirmez. Bölüm 3'teki seçim ölçütü (birincil/ikincil LOO MAPE) değişmedi; burada aynı ölçüt istasyon seçimine uygulanır.

### 10.1 Bulgu ve sorun

Il merkezi kuralında Muğla için istasyon `MUĞLA` (Menteşe, kıyıdan uzak iç kesim; HDD 1.698,9). Ilin kıyı ilçelerinin (Fethiye, Marmaris, Bodrum, Dalaman, Datça) HDD'si bunun yaklaşık yarısıdır. Veri aşaması bunu çapraz kontrolde (oran 0,44) not etmişti. Kira kalemi (TCMB il düzeyi birim kira) il genelinin değerlenmiş konutlarını yansıtır; ısınma yalnızca Menteşe'yi yansıtıyorsa iki kalem aynı ili anlatmaz.

### 10.2 Aday ve kural (önceden)

- Aday: Muğla HDD'si = ilçelerin HDD'sinin 2025 ADNKS ilçe nüfusuna göre ağırlıklı ortalaması. Her ilçenin HDD'si aynı adlı MGM istasyonundan, Bölüm 2'deki aynı kuralla (2011-2025 ortalaması, en az 10 tam yıl). Menteşe için istasyon `MUĞLA`. MGM tablosunda istasyonu olmayan ilçeler (Ortaca, Seydikemer, Ula, Kavaklıdere) dışarıda kalır, ağırlıklar kalanlar üzerinde yeniden ölçeklenir; kapsanan nüfus payı raporlanır ve %70'in altındaysa aday kullanılamaz.
- Nüfus yalnızca bu ağırlık için kullanılır; ilçe nüfus dosyası indirilen ham dosyadır (`data/ham/isinma/ilce_nufus/`), değer kodda yazılmaz.
- Hakem: Bölüm 3'ün aynı ölçütü. Aday HDD ile (b her seferinde yeniden uydurulur, HDD_ref yeniden kurulur) birincil LOO MAPE (il, n=81) ve ikincil LOO MAPE (bölge, n=7) hesaplanır.
- Karar: istisna YALNIZCA şu üç koşulun üçü de sağlanırsa uygulanır: (a) aday HDD şehir istasyonu HDD'sinden en az %20 küçük (temsil sorunu maddi), (b) aday birincil LOO MAPE'si mevcudundan KESİN küçük, (c) aday ikincil LOO MAPE'si mevcudundan büyük değil. Aksi halde mevcut il merkezi kuralı kalır ve duyarlılık belgelenir. Eşitlikte sadelik: mevcut kural.
- Türk-İş ya da herhangi bir maaş rakamı bu kararda kullanılmaz; net maaş etkisi karardan SONRA raporlanır.
- Eşik ve ölçüt sonuç görüldükten sonra değiştirilmez.

### 10.3 Sınırlar (baştan)

EPDK Muğla gözlemi yalnızca gaz abonelerini kapsar; Muğla'da doğalgaz ağı il nüfusunun küçük bir bölümüne ulaşır (55.561 abone), yani gözlem il geneli iklimini değil gaz şebekesinin ulaştığı ilçeleri yansıtır. Bu, hakemin hem lehine hem aleyhine olabilecek bir sınırdır; kural yine de baştan yazıldığı gibi uygulanır.

### 10.4 Sonuçlar (kural uygulandı: istisna UYGULANMADI)

Üretim: `python -m gecim81.isinma --mugla` (`cikti/isinma_mugla_duyarlilik.csv`). İlçe nüfusu: 2025 ADNKS, 13 ilçe, toplam 1.099.547 (ulusal toplamlar 85.664.944 [2024] ve 86.092.168 [2025] ile dosya doğrulandı, testli). İstasyonu olan ilçeler (Bodrum, Fethiye, Milas, Menteşe, Marmaris, Dalaman, Yatağan, Köyceğiz, Datça) nüfusun %85,2'sini kapsar; Ortaca, Seydikemer, Ula ve Kavaklıdere dışarıda kaldı.

| Varyant | Muğla HDD | b | Birincil LOO MAPE | İkincil LOO MAPE | Muğla gazı (m3) | Muğla net farkı (TL/ay) |
|---|---:|---:|---:|---:|---:|---:|
| Il merkezi istasyonu (MUĞLA), mevcut | 1.698,9 | 0,35 | %9,240 | %7,493 | 48,32 | 0 |
| Nüfus ağırlıklı ilçe HDD'si (aday) | 897,0 | 0,34 | %9,406 | %7,557 | 40,61 | -158 |
| Fethiye | 849,9 | 0,34 | %9,422 | %7,562 | 40,04 | -170 |
| Marmaris | 706,2 | 0,34 | %9,435 | %7,587 | 38,13 | -209 |
| Bodrum | 533,6 | 0,34 | %9,507 | %7,609 | 35,47 | -264 |
| Datça (en düşük) | 466,3 | 0,34 | %9,544 | %7,618 | 34,27 | -289 |
| Yatağan (en yüksek ilçe) | 1.394,7 | 0,34 | %9,332 | %7,514 | 45,76 | -53 |

Koşullar: (a) aday HDD şehir HDD'sinin %52,8'i, en az %20 küçük: SAĞLANDI; (b) birincil MAPE 9,406 < 9,240: SAĞLANMADI; (c) ikincil MAPE 7,557 <= 7,493: SAĞLANMADI; (d) kapsam %85,2 >= %70: SAĞLANDI. Karar: **istisna uygulanmaz**, `config/sepet.yaml` > `iklim_olcekleme.istasyon_istisnasi.mugla_ilce_agirlikli: false`; testler ayarın kuralın çıktısına eşit olduğunu ölçer. Tek tek ilçe istasyonları da (Yatağan dahil) aynı sırayı verir: şehir istasyonu en düşük hatalıdır.

Okuma:
- **Bulgunun ölçüm kısmı doğru.** Kıyı ilçe istasyonlarının HDD'si MUĞLA şehir istasyonunun yarısı kadardır (Fethiye 850, Marmaris 706, Bodrum 534; denetimin 849,9 / 708,0 / 525,0 değerleri bu projenin tam yıl kuralıyla 849,9 / 706,2 / 533,6 çıktı; fark Marmaris ve Bodrum'un 14 tam yılının ortalaması). Bu, bu belgenin 8. bölümünde zaten sınır olarak yazılıydı.
- **Önerilen düzeltme sınamadan geçmedi.** EPDK'ya göre Muğla'nın gaz abonesi hane başı tüketimi ulusalın 1,015 katıdır (964,6 m3/yıl). Şehir istasyonuyla model 1,005 verir (hata %1,0); ağırlıklı ilçe HDD'siyle 0,844 verir (hata %16,8). Il genelinde HDD düşük olduğu halde gaz kullanan hane ortalama kadar yakıyor; gaz şebekesi ilin 55.561 abonesine ulaşır ve büyük olasılıkla soğuk iç kesim ilçelerde yoğundur, yani gözlem gaz kullanan hane kümesi içindir (10.3'teki sınır). Hakem ölçüt bu yüzden adayı ölçütten geçirmedi; gözlemi destekleyen yön şehir istasyonudur. Ölçüt Türk-İş'e ya da bir maaş rakamına bakmaz.
- **Duyarlılık (belgelenen sınır):** Muğla neti il merkezi kuralıyla 40.222 TL; ilçe istasyonları kullanılsaydı yaklaşık 158 (nüfus ağırlıklı) ile 289 (Datça) TL/ay aşağıda olurdu (net maaşın %0,4-0,7'si); tek ilde etki, sıralamada Muğla ikinci kalırdı. Karar bu duyarlılığa değil, önceden yazılan ölçüte dayanır.
- **Açık kalan:** Muğla'da kira (il düzeyi, kıyı ilçeleri ağırlıklı) ile gaz (gaz abonesi hane) farklı kümeleri anlatır. Gaz abonesi ilçe dağılımı il bazında yayımlanmadığından bu fark ölçülemedi; yeni EPDK ilçe ya da konut abone verisi gelirse `--mugla` yeniden çalıştırılır.
