# Normatif sepet yöntemi (tek kişi, 1+1 kiracı)

Tarih: 20 Aralık 2026. Eşlik eden dosya: `config/sepet.yaml` (sayılar orada, gerekçeler burada).

**İşaretler:** [D] dosyadan okundu ve yeniden hesaplandı. [R] resmi yayından alındı. [İ] ikincil kaynak (haber ya da kurum raporu aktarımı), resmi belgeyle teyit edilmeli. [Ö] bu projenin normatif varsayımı, kaynağa dayanmaz.

---

## 1. En önemli bulgu: TÜFE ortalama fiyat tablosu 6 maddelidir

`data/ham/tuik_tufe_ortalama_fiyat.xlsx` (sayfa `Tablo5`, 2005 Ocak - 2026 Kasım, 2025=100 tabanı) yalnızca şu 6 satırı içerir [D]:

| Kod | Madde adı (tablodaki gibi) | Kasım 2026 | Varsayılan birim |
|---|---|---|---|
| 0451001 | Elektrik | 3,8838 | TL/kWh |
| 0452101 | Doğalgaz | 19,5571 | TL/m3 |
| 0452102 | Doğalgaz abonelik ücreti | 9.755,67 | TL (tek seferlik) |
| 0722201 | Benzin | 73,4716 | TL/L |
| 0722301 | LPG ücreti (taşıtlar için) | 49,6826 | TL/L |
| 0722101 | Motorin (mazot) | 93,7882 | TL/L |

Dosyada ekmek, süt, yumurta, sebze, su, toplu taşıma gibi madde yoktur. Bu görev tanımındaki "her besini tablodaki bir maddeye eşle" ve "tablodaki şehir içi ulaşım maddesi" adımları bu yüzden yapılamadı. Dosya yarım inmemiştir: 11.500 satırlık boş biçim alanı var ama dolu satır yalnızca 6'dır, veri son sütun olan Kasım 2026'ya kadar eksiksizdir. Bir haber de TÜİK'in madde düzeyinde ortalama fiyat yayımlamayı Nisan 2022'den sonra bıraktığını, yalnızca ana grup düzeyinde yayımladığını söylüyor [İ] ([borsagundem](https://www.borsagundem.com.tr/iste-tuikin-devlet-sirri-gibi-sakladigi-madde-fiyatlari)). Bu, dosyadaki durumu açıklıyor ama haberi resmi bir duyuruyla teyit etmedim.

**Sonuç:**
- Tablonun gerçekten karşıladığı kalemler: **elektrik** ve **doğalgaz**.
- Gıdada her satırın `tufe_maddesi` alanı `null`'dır; ayrı `aranacak_madde` alanı dış fiyat kaynağında hangi ürünün aranacağını söyler.
- Su ve toplu taşıma da `null`'dır.
- Gıda fiyatı bağlanmadan gıda, su ve (çapa gıda olduğundan) göreli kalemlerin TL tutarı hesaplanamaz. **Sessizce tahmini değer yazılmamalıdır.** Çözüm yolları `config/sepet.yaml` içinde `fiyat_acigi` bölümünde sıralıdır.

Kullanılmayan maddeler: benzin, motorin, LPG (araç yakıtı; aracı olmayan tek kişi), doğalgaz abonelik ücreti (yeni kiracının bir kez ödediği açılış bedeli; aylık sepete girmez, raporda ayrıca gösterilir).

**Fiyat ayı:** tablodaki en son sütun, **2026 Kasım**. Kod sabit ay yazmamalı; değeri dolu olan en son sütunu bulmalıdır.

---

## 2. Formül ve sepetin bölümleri

```
Net = [ kira + aidat + elektrik + doğalgaz + su
        + gıda_TL_ulusal x PLI_gıda(il)/100
        + Σ_g ( gıda_TL_ulusal x oran_g ) x PLI_g(il)/100 ] x 1,05
```

- `kira(il) = 50 m2 x TCMB birim kira(il)`. Kira il verisidir, BSGP ile ölçeklenmez.
- Elektrik, doğalgaz ve su ulusal tarifeyle hesaplanır; BSGP ile ölçeklenmez (gerekçe bölüm 4).
- `gıda_TL_ulusal`, gıda kalemlerinin **ulusal** fiyatlarla toplamıdır. Bölgesel ölçekleme (`PLI`) bunun üstüne bir kez uygulanır. Göreli kalemlerin çapası **ölçeklenmemiş** ulusal tutardır; ölçeklenmiş tutar çapa alınırsa gıda fiyat düzeyi iki kez sayılır.
- `1,05` beklenmedik gider payıdır (kullanıcı kararı).
- Her kalemde `olcek` alanı (`kisi_basi`, `hane_basi`, `karma`) hane için kişi sayısıyla nasıl büyüyeceğini söyler; hane ölçekleri bölüm 9a'dadır. `kisi_sayisi` eski parametredir (yalnızca 1); hane `hane_tipi` ile seçilir.

---

## 3. Konut

**Alan: 50 m2 (1+1).** Bu bir kullanıcı kararıdır [Ö]; resmi bir "1+1 ortalama alanı" tablosu bulunamadı. TÜİK yapı izin bültenleri oda sayısına göre alan vermiyor. Planlı Alanlar İmar Yönetmeliği'ndeki en küçük daire tabanı net 28,5 m2'dir [İ]; 50 m2 bunun üstündedir ve tek kişi için yeterli sayılır.

**Oda tanımı [D].** `tuik_oda_sayisi_2021.xls` oda sayısını salon dahil, mutfak-banyo-wc hariç sayar. 1+1 = 2 oda, tablonun "1-2" sınıfıdır. Türkiye'de bu sınıfın payı %6,66, ortalama oda sayısı 3,5696'dır (2021). Yani 1+1 küçük konuttur, tipik değildir.

**Kira.** Alan x TCMB birim kira (TL/m2, `tcmb_birim_kira.json`, en son çeyrek 2026 Ç3). Eksik 7 ilin kirası ML modülünden gelir. TCMB ortancası her büyüklükteki konutu kapsar; küçük dairelerin TL/m2 değeri daha yüksek olabileceğinden kira **aşağı yanlı** olabilir. Kira `alan x TCMB birim kira x kucuk_konut_duzeltmesi (1,0) x küçük daire primi` biçiminde kurulur; prim `config/sepet.yaml` > `konut.kucuk_daire_primi` (`yok` | `ulusal` | `bolge`) anahtarıyla bağlıdır ve **şimdi `ulusal` 1,10'dur (kullanıcı kararı 2026-12-20; aralık 1,0-1,456)**. Karar kuralı maaş sonuçlarından önce ama kanıt toplandıktan sonra yazıldı; bu kanıtla fiilen "yok" der, yani gerçek bir ürün kararıdır (`docs/KUCUK_DAIRE_KIRA.md` bölüm 5.6): iki bağımsız kaynak 1'in üstünde (Endeksa ilan 1,35-1,46, HBS 1,88) ama ikisi de 2017-2020 verisidir ve TCMB tabanına ölçülerek bağlanamadı (Endeksa için 4 il, en az 10 gerekir), bu yüzden prim uygulanmadı. Hesaba girmeyen duyarlılık: prim 1,10 / 1,20 / 1,30 için Ankara net +%4,0 / +%8,1 / +%12,1. Prim uygulanırsa `net_alt90`/`net_ust90` kira aralığının uçları prim aralığının uçlarıyla çarpılır.

**Aidat: 0 TL [Ö].** Güvenilir, il bazında düz apartman aidatı kaynağı bulunamadı. Bulunan tek derleme (Apsiyon 2025, Muğla 8.710 TL, İstanbul 6.629 TL, Uşak 1.061 TL [İ]) site ve rezidans ağırlıklıdır ve aidata ısınma, sıcak su, elektrik de dahildir; eklemek enerji kalemini ikinci kez saymaktır. Kişi, merkezi ısıtmasız düz apartmanda oturur varsayılır. Sonuç aşağı yanlıdır; duyarlılıkta 0 / 500 / 1.500 TL denenmelidir.

**Tek seferlik giderler** (aylık sepete girmez): doğalgaz abonelik ücreti (Kasım 2026: 9.755,67 TL), depozito, taşınma, komisyon.

---

## 4. Enerji ve su

### 4.1 Ölçek oranı (iki kalem için ortak)

Ulusal **hane** ortalamasını 1+1 konuta indirmek için tek bir oran kullanılır: `2 oda / 3,5696 ortalama oda = 0,5603` [D]. Oda sayısı hem ısıtılan hacmin hem hane büyüklüğünün kaba göstergesidir. Serbest parametre yoktur, oran dosyadan hesaplanır. Bu bilinçli bir basitleştirmedir: elektrikte buzdolabı gibi sabit yükler olduğundan oran alt sınır etkisi yapar, sıcak su ve pişirme kişi sayısına bağlıdır, ısınma yalnızca hacme.

### 4.2 Elektrik: 132 kWh/ay

- Ulusal hane ortalaması: EMO'nun EPDK 2024 verisine (mesken toplamı 75,09 milyar kWh) ve TÜİK hane sayısına dayanan aktarımına göre yıllık ~2.824 kWh, yani 235,3 kWh/ay [İ] ([BirGün](https://www.birgun.net/haber/emodan-gizli-elektrik-zammi-uyarisi-665387)).
- 235,3 x 0,5603 = 131,9, yani **132 kWh/ay**.
- Payda mesken abone sayısı (44,2 milyon) olsaydı ortalama ~1.700 kWh/yıl (142 kWh/ay) çıkar, ölçekle ~79 kWh. Medyada dolaşan "~200 kWh/ay" ise kaynağı belirsiz. Duyarlılık aralığı: **79 / 132 / 200**. Hane tabanlı değer üst taraftadır, bu yüzden "insanca yaşam" yönünde temkinli seçildi.
- Fiyat: TÜFE `Elektrik`. Tarife ülke genelinde tektir; `bsgp_grubu: null`.

### 4.3 Doğalgaz: ortalama 48,1 m3/ay (yıllık 577,7 m3)

Kaynak: GAZBİR aylık sektör raporları (EPDK verisine dayanır), "ortalama hane başı konut tüketimi" (konut abonesi başına m3) [İ]. Rapor adresleri: `https://gazbir.org.tr/uploads/file/<Ay>-<Yıl>-Sektor-Raporu.pdf` (ör. `Ocak-2026-Sektor-Raporu.pdf`).

| Ay | Ocak | Şubat | Mart | Nisan | Mayıs | Haziran | Temmuz | Ağustos | Eylül | Ekim | Kasım | Aralık |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Hane m3 | 176 | 179 | 181 | 112 | 70 | 24 | 16 | 13 | 14 | 25 | 75 | 146 |
| Yıl | 2025 | 2025 | 2025 | 2025 | 2025 | 2025 | 2025 | 2025 | 2025 | 2025 | 2024 | 2024 |
| 1+1 (x 0,5603) | 98,6 | 100,3 | 101,4 | 62,8 | 39,2 | 13,4 | 9,0 | 7,3 | 7,8 | 14,0 | 42,0 | 81,8 |

- Yıllık hane toplamı 1.031 m3, ay ortalaması 85,9; x 0,5603 = **48,1 m3/ay**. Maaş hedefi yıllık ortalama olduğundan bu değer kullanılır. Kış ayı faturası ortalamanın yaklaşık iki katıdır; bu nakit akışı notu olarak raporda yazılmalıdır.
- 2025 Kasım ve Aralık raporları bulunamadı (sitede 404), bu iki ay 2024 değeridir. Karşılaştırma: Ocak-Eylül 2026'nın Nisan hariç 8 ayı 699 m3, 2025'in aynı ayları 673 m3, yani %3,9 daha yüksek. Sıcaklık yıla göre değiştiğinden bu bir belirsizlik payıdır.
- Fiyat: TÜFE `Doğalgaz` (19,5571 TL/m3). Hesap kademeli tarifeyi bilmez: 4 Nisan 2026'dan beri limit aşılırsa **tüm** tüketim ikinci kademeden faturalanır ve limit il ve aya göre değişir (Mersin Kasım limiti 24,71 m3, Ardahan 520,45 m3 [İ]). Tek kişilik 1+1'in kış tüketimi (100 m3 civarı) çoğu ilin limitinin altındadır ama düşük limitli illerde (ılıman iller) aşılabilir. Ölçüm (`docs/ISINMA_YONTEMI.md` bölüm 7, yalnızca rapor): BOTAŞ resmi Aralık 2026 limit tablosuna göre il bazlı ölçeklenmiş 1+1 tüketimi Aralık 2025 ve Ocak 2026 için hiçbir ilde limiti aşmaz (en yüksek oran Mersin 0,74); sabit ulusal değerle Mersin'de Ocak aşardı.
- Sıcak su ve yemek pişirme bu tüketimin içindedir, ayrı kalem yok.

**Isınmada ölçekleme (UYGULANDI): il bazında HDD, `us_hdd`.** Ayrıntı, aday hata tablosu ve sınırlar `docs/ISINMA_YONTEMI.md`. Kural: `gaz_il = taban + ısınma_ulusal x (HDD_il / HDD_ref)^b`; `taban = t x 48,1` (t = 0,182, yaz Tem-Ağu payı, ölçeklenmez); `HDD_ref` doğalgazlı hane ağırlıklı ortalamayı 48,1 m3'te tutar (0,1 m3 içinde, testli); `b = 0,35` il hane başı tüketiminden (EPDK 2025, 81 il) en küçük hatayla uydurulur. Adaylar dışarıda-bırakmalı hata (MAPE): sabit ulusal %12,5, orantılı HDD %22,7 (A0'dan kötü, kullanılmadı), üslü HDD %9,2 (ikisini de geçti, kullanıldı); bölge sınaması (n=7) aynı sıralamayı verir. Sonuç: Mersin 35,7 m3, Antalya 39,0, İstanbul 45,8, Ankara 52,5, Erzurum 63,9, Ardahan 65,0 (ulusal 48,1). Muğla'da il merkezi istasyonu iç kesimdedir (HDD 1.698,9, kıyı ilçeleri 470-900); nüfus ağırlıklı ilçe HDD'si aynı ölçütle sınandı ve uygulanmadı (`docs/ISINMA_YONTEMI.md` bölüm 10; duyarlılık -158 ile -289 TL/ay net). Geri dönüş: `config/sepet.yaml` > `iklim_olcekleme.yontem: sabit_ulusal` eski çıktıyı bayt bayt verir. Fiyat hâlâ ulusal tekdir. Gaz kullanmayan illerde de aynı doğalgaz-eşdeğeri formül uygulanır.

Aşağıdaki gerekçe BSGP "Konut" endeksiyle ölçeklemenin neden kullanılmadığını anlatır:

- Konut grubu kira ağırlıklıdır. 2024: İstanbul 147,3, Ağrı-Kars-Iğdır-Ardahan (TRA2) 73,8 [D].
- Isınma tüketimi ise tersine eğilir: GAZBİR Ocak 2026'da Doğu Anadolu 247,1 m3, İç Anadolu 202,1, Marmara 180,8, ulusal 199 [İ]. Doğu, ulusalın 1,24 katı tüketiyor; BSGP konut endeksi o bölgeye 0,74 çarpanı verirdi. **Yön tersine döner.**
- Kalıcı test: "soğuk doğu bölgesi için ısınma çarpanı >= 1,0". BSGP konut ölçeklemesi bunu geçemez.

(Tarihsel not: önceki MVP sabit ulusal değerdi ve soğuk illerde aşağı, sıcak illerde yukarı yanlıydı; MGM gün-derece ile il ölçekleme artık uygulandı.)

**Yakıt alternatifi (tüp, odun, kömür).** 2021'de 81 ilin 48'inde doğalgaz payı %50'nin altındaydı (ulusal %59,6; Artvin %5,3, Hakkari %8,5, Ağrı %16,7) [D, `tuik_isinma_yakiti_2021.xls`]; doğalgaz ağı o tarihten sonra genişledi. TÜFE tablosunda kömür, odun ve ev tüpü fiyatı yoktur; `LPG ücreti (taşıtlar için)` araç yakıtıdır, ev tüpü fiyatı olarak kullanılmamalıdır. v1'de her il için doğalgaz-eşdeğeri enerji maliyeti kullanılır (normatif basitleştirme). Odun-kömür kullanılan illerde gerçek maliyet farklı olabilir.

### 4.4 Su: 4,4 m3/ay, fiyat YOK

- Miktar: kişi başı günlük 146 L x 30,4167 = 4,44 m3/ay [İ]. TÜİK 2024 belediye şebeke çekişi 255 L/kişi/gün'dür ([Alomaliye](https://www.alomaliye.com/2025/12/09/su-ve-atiksu-istatistikleri-2024/)) ama bu kayıp-kaçağı ve tüm kullanımı içerir, hane tüketimi değildir. 146 L, ASKİ ölçümüne dayalı bir haber aktarımıdır; resmi hanehalkı tablosuyla teyit edilmeli.
- Fiyat: TÜFE tablosunda su yok. Belediye tarifeleri 81 il için derlenmedi. Yalnızca büyüklük göstergesi: Kasım 2026 "30 büyükşehir 10 m3 fatura" karşılaştırması (atıksu dahil, haber aktarımı): İstanbul 669,10, Ankara 593,60, Bursa 626, Muğla 729,50 TL; yaklaşık 59-73 TL/m3. Bu değerler hesaba girmez. Bu kalem toplamın küçük bir kısmıdır (4,4 m3 x ~65 TL = ~290 TL).

---

## 5. Gıda

### 5.1 Dayanak ve enerji hedefi

**Dayanak:** T.C. Sağlık Bakanlığı Halk Sağlığı Genel Müdürlüğü, Türkiye Beslenme Rehberi (TÜBER). Porsiyon sayıları ve gramajlar resmi İngilizce baskının (TÜBER 2015, 2016 basımı, [PDF](https://hsgm.saglik.gov.tr/depo/birimler/saglikli-beslenme-ve-hareketli-hayat-db/Dokumanlar/Kitaplar/Turkiye-Beslenme-Rehberi-ingilizce.pdf)) Ek 3.1.1 (enerji düzeyine göre günlük ve haftalık porsiyon) ve Ek 2.1.1-2.1.9 (standart porsiyon ölçüleri) tablolarından okundu [R].

**Önemli uyarı:** İstenen TÜBER 2022 metni (`turkiye-beslenme-rehberi-2022.pdf`) bu ortamda indirilebildi ama metin olarak okunamıyor: dosya Prof. Pekcan'ın 52 slaytlık 2022 rehberi özet sunumu ve tablolar görsel. Yalnızca genel aralıklar okunabildi (süt 2-3, et-tavuk-balık-yumurta 1/4-2, ekmek-tahıl 2,5-8, sebze 1-4, meyve 1,5-3 porsiyon/gün). Seçilen 2.200 kcal değerlerinin hepsi bu aralıkların içindedir ama **2022 baskısının 2.200 kcal satırı elle teyit edilmedi**. 2022 baskısı 2015 desenlerini TBSA 2017 verisiyle güncellemiştir; sayıların küçük farklarla değişmiş olması mümkündür.

**Enerji hedefi: 2.200 kcal/gün.** TÜBER Tablo 9.1 enerji harcamasını hafif etkin erkek için 2.500, hafif etkin kadın için 2.100, orta etkin kadın için 2.300 kcal verir. Cinsiyetten bağımsız tek kişi için istenen 2.200-2.500 aralığının alt ucu seçildi: asgari ama yeterli. TÜBER 2.200 kcal deseni ~1.990-2.165 kcal "gerekli" enerji ile ~210-235 kcal isteğe bağlı enerjiden (şeker ve yağ) oluşur. Üst uç (2.500 kcal) seçilseydi TÜBER deseninde ekmek-tahıl porsiyonu artardı (2.400 kcal sütununda 6, 2.600'de 7); bu duyarlılık olarak ayrıca denenebilir.

### 5.2 TÜBER 2.200 kcal deseni (Ek 3.1.1)

| Grup | Desen | Seçilen kalemler | Kontrol (kod içi test) |
|---|---|---|---|
| Süt, yoğurt, peynir | 3 por/gün | süt 1 + yoğurt 1 + beyaz peynir 1 | günlük toplam = 3,0 |
| Et, tavuk, balık, yumurta | 1,5 por/gün | balık 2/hafta, yumurta 2,5/hafta, kalan ikiye bölündü | 1,5 |
| Kuru baklagil | 3 por/hafta | fasulye, nohut, mercimek | 0,43 por/gün |
| Kuruyemiş | 1/2 por/gün | fındık | 0,5 |
| Ekmek ve tahıl | 5 por/gün | ekmek 3 + pirinç 0,75 + bulgur 0,5 + makarna 0,75 | 5,0 |
| Sebze | 3,5 por/gün (24,5/hafta) | renk sınıfları: yeşil yapraklı 4, diğer yeşil 4, kırmızı-turuncu-mor 8, beyaz 5, nişastalı 3,5 | 3,5 |
| Meyve | 2,5 por/gün | elma, portakal, muz eşit | 2,5 |
| Yağ | 35 g/gün | zeytinyağı 17,5 + ayçiçek yağı 17,5 | 35 g |
| Eklenen şeker | 35 g/gün | toz şeker | 35 g |

`config/sepet.yaml` içindeki 30 satırın porsiyon toplamlarını yukarıdaki sütunla karşılaştıran bir script ile doğruladım; sonuç: süt grubu 3,000, et grubu 1,500, ekmek-tahıl 5,000, sebze 3,500, meyve 2,500, kuruyemiş 0,500, baklagil 0,429 porsiyon/gün. Aynı denetim `tests/` altında kalıcı teste çevrilmelidir.

**Okuma belirsizlikleri:**
- Ek 3.1.1'de yağ satırının PDF'ten çıkan metni "35 15 15 20 25 30 35 40 40 45 50 50" biçimindedir, 12 enerji sütununa 12 sayı düşer ve ilk sayı (1000 kcal sütunu) beklenmeyen biçimde 35 çıkar; 2.200 sütunu 35 alındı (komşular 30 ve 40). Baskıdan elle teyit önerilir.
- Baklagil için günlük satır 1/2 (3,5/hafta), haftalık satır 3'tür; küçük değer (3) alındı.
- Kırmızı et - tavuk bölüşümü (50/50), pilav-makarna-ekmek bölüşümü ve her renk sınıfındaki temsilci ürün [Ö]: TÜBER bunları belirtmez.

### 5.3 Aylık miktarlar (30,4167 gün, 4,3452 hafta)

| Kalem | Aylık miktar | Porsiyon ölçüsü (TÜBER) |
|---|---|---|
| Süt | 7,30 L | 240 mL |
| Yoğurt | 6,08 kg | 200 g |
| Beyaz peynir | 1,83 kg | 60 g |
| Yumurta | 21,7 adet | 2 yumurta = 100 g |
| Balık (temizlenmemiş) | 2,39 kg | 150 g pişmiş = 250-300 g (275 g) |
| Kırmızı et | 1,30 kg | 100 g çiğ bütün |
| Tavuk (kemikli) | 2,15 kg | 165 g çiğ kemikli |
| Kuru fasulye / nohut / kırmızı mercimek | 0,22 kg x 3 | 50 g çiğ |
| Fındık | 0,46 kg | 30 g |
| Ekmek | 4,56 kg | 50 g |
| Pirinç / bulgur / makarna | 0,68 / 0,38 / 0,68 kg | 30 / 25 / 30 g çiğ |
| Marul | 1,30 kg | 75 g çiğ |
| Salatalık / yeşil biber | 1,30 kg x 2 | 150 g |
| Domates / havuç | 2,61 kg x 2 | 150 g |
| Kuru soğan / beyaz lahana | 1,63 kg x 2 | 150 g |
| Patates | 1,37 kg | 90 g |
| Elma / portakal | 3,80 kg x 2 | 150 g |
| Muz | 2,53 kg | 100 g |
| Ayçiçek yağı / zeytinyağı | 0,58 L x 2 | 35 g toplam/gün, 0,915 kg/L |
| Toz şeker | 1,06 kg | 35 g/gün |
| Çay (kuru) | 0,30 kg | [Ö] 4 bardak x 2,5 g |

**Çay** TÜBER'de yoktur [Ö]; Türkiye'de sosyal ve kültürel olarak temel içecek olduğundan ve HBS "gıda ve alkolsüz içecekler" payının içinde olduğundan eklendi (günde ~10 g kuru çay).

### 5.4 Fiyat eşlemesi

Her satırın `tufe_maddesi` alanı `null`'dır (bölüm 1). Dış kaynakta aranacak ad `aranacak_madde` alanındadır (ör. "Süt, UHT, yarım yağlı", "Beyaz peynir, tam yağlı", "Ekmek, beyaz"). Fiyat kaynağı bağlandıktan sonra eşleme tablosu tarih ve URL ile birlikte `data/` altına eklenmelidir.

**Kapsam dışı gıdalar** (gıda_TL'yi aşağı yanlı kılar): tuz, salça, baharat, sirke, reçel-bal, hazır gıda, şebeke suyu ve dışarıda yemek (lokanta ayrı kalem). Sebze-meyvede kabuk-sap kaybı da eklenmedi (`ayiklama_kaybi: 1.0`); gerçek satın alma miktarı %10-30 fazla olabilir.

---

## 6. Göreli yöntem (tabloda fiyatı olmayan kalemler)

Giyim, ev eşyası-bakım, sağlık, ulaşım, iletişim, sosyal-kültür ve kişisel bakım-çeşitli için madde fiyatı yoktur (6 maddelik tabloda hiçbiri yok). Bu kalemler aşağıdaki kuralla hesaplanır:

```
tutar_ulusal_g = gıda_TL_ulusal x oran_g          oran_g = Pay_g / Pay_gıda
tutar_il_g     = tutar_ulusal_g x PLI_g(il) / 100
```

### 6.1 Hangi tablo, hangi satır, hangi sütun

- **Dosya:** `data/ham/tuik_hbs_gelir_dilimi.xls`, sayfa `t36`: "Gelire göre sıralı %20'lik gruplarda tüketim harcamasının türlerine göre dağılımı, **İBBS 1. Düzey**, 2024-2025".
- **Tablo ulusal değildir.** 12 İBBS-1 bölgesi için ayrı ayrı pay verir; her bölgenin %20'lik dilimleri o bölgenin kendi gelir sıralamasındandır.
- **Dilim:** "2.%20 - 2nd20%". Görev "en düşük 2. %20'lik dilim" dedi; **2. dilim** olarak okundu (ARASTIRMA.md bölüm 10, karar 3: "2. gelir dilimi sepeti"). Alternatif okuma (1. ve 2. dilimin ortalaması) duyarlılık olarak aşağıda verilmiştir.
- **Dönem:** 2023-25 (dosyadaki iki dönemin güncel olanı).
- **Sütun (0 tabanlı, `header=None` okuma):** 2. dilim 2022-24 = 5, **2. dilim 2023-25 = 6**. (Toplam 1-2, 1. dilim 3-4, 3. dilim 7-8.)
- **Bölge ortalaması:** 12 bölgenin payı **eşit ağırlıklı** aritmetik ortalaması alınır, sonra `oran_g = Pay_g / Pay_gıda` hesaplanır (oranların ortalaması değil, ortalamaların oranı). Dosyada nüfus ya da hane ağırlığı yok; ağırlık için il-bölge eşlemesi ve hane sayısı gerekir (zayıflık).
- **Satır bulma:** bölge başlığı sütun 1'de `TR` + rakam/harf + boşlukla başlayan metindir; harcama satırının adı sütun 0 metninin " - " öncesidir. Her bölgede 13 grubun toplamı 100 olmalıdır (test).

### 6.2 Sonuç [D]

| HBS satırı | Pay (%) | Oran (Pay/Pay_gıda) | Kalem | BSGP grubu |
|---|---|---|---|---|
| Gıda ve alkolsüz içecekler | 27,418 | 1,0000 | çapa | Gıda ve alkolsüz içecekler |
| Giyim ve ayakkabı | 4,838 | 0,1765 | giyim | Giyim ve ayakkabı |
| Mobilya, ev aletleri ve ev bakım hizmetleri | 5,558 | 0,2027 | ev eşyası, temizlik, bakım | Ev eşyası |
| Sağlık | 1,905 | 0,0695 | sağlık (cepten) | Sağlık |
| Ulaştırma | 13,543 | 0,4940 | ulaşım | Ulaştırma |
| Bilgi ve iletişim | 3,779 | 0,1378 | iletişim | Haberleşme |
| Eğlence, spor ve kültür | 1,246 | 0,0454 | sosyal-kültür | Eğlence ve kültür |
| Kişisel bakım, sosyal koruma ve çeşitli mal ve hizmetler | 2,661 | 0,0970 | kişisel bakım-çeşitli | Çeşitli mal ve hizmetler |
| Eğitim hizmetleri | 0,428 | 0,0156 | **0 (uygulanmaz)** | Eğitim |
| Lokantalar ve konaklama hizmetleri | 4,383 | 0,1599 | **dahil değil** (v1) | Lokanta ve oteller |
| Konut ve kira | 30,342 | 1,1066 | kullanılmaz (yalnızca kontrol) | |
| Alkollü içecekler, tütün ve tütün ürünleri | 3,346 | 0,1220 | kullanılmaz | |
| Sigorta ve finansal hizmetler | 0,554 | 0,0202 | kullanılmaz | |

Toplam oran (dahil edilen 7 kalem): 0,1765 + 0,2027 + 0,0695 + 0,4940 + 0,1378 + 0,0454 + 0,0970 = **1,2229** x gıda_TL.

**Duyarlılık (hesaba girmez, raporda gösterilir):**

| Okuma | Gıda payı | Ulaştırma oranı | Konut oranı |
|---|---|---|---|
| 2.%20, 2023-25 (kullanılan) | 27,42 | 0,4940 | 1,1066 |
| 2.%20, 2022-24 | 30,08 | 0,4725 | 0,8787 |
| 1. ve 2.%20 ortalaması, 2023-25 | 30,18 | 0,3828 | 1,0348 |

Alternatif okumada göreli kalemlerin toplamı küçülür (ulaştırma oranı 0,49'dan 0,38'e). Oranların ortalaması alınsaydı ulaştırma 0,5267 olurdu; yöntem seçimi göreli kalemlerin toplamını fark edilir ölçüde oynatır.

### 6.2a Neden 2. %20 dilimi? (gerekçe, gelirle ilişki ve sonuca etkisi)

**Gelirle ilişkili girdi.** Göreli kalemlerin oranları (giyim, ev eşyası, sağlık, ulaşım, iletişim, sosyal-kültür, kişisel bakım-çeşitli) gelire göre sıralı hanelerin 2. %20'lik grubunun FİİLİ harcama paylarından gelir. Ham gelir tutarı hesaba girmez, ama gelire göre sıralı bir grubun tüketim davranışı normatif sepete girer; bu, projenin "gelir girdisi yok" ilkesinin ince bir istisnasıdır ve açıkça adlandırılır. Bu kalemler Ankara ara toplamının yaklaşık %30'udur ve hepsi gıda TL'sine çapalıdır; bu yüzden gıda fiyatı %10 oynayınca net %5,4 oynar (yalnız gıda kalemi oynasaydı %2,4).

**Dilimin nereden geldiği.** 2. %20, HBS sütunları okunmadan önce yazılan görev tanımından ("en düşük 2. %20'lik dilim") ve `docs/ARASTIRMA.md` bölüm 10 karar 3 önerisinden ("insanca yaşam; 2. gelir dilimi sepeti") gelir; oranlar seçimden sonra hesaplandı, sonuca bakılarak dilim seçilmedi. Bunu dosyalardan ispatlayamam: araştırma aşamasında dilimler arası farkın büyüklüğü (İstanbul'da en düşük %20'de konut %39,5, gıda %21,2; `docs/ARASTIRMA.md` satır 320) zaten biliniyordu ve bölüm 10 önerisi bu bilgiden bağımsız olduğunu göstermez. Dayanak, kullanıcının "insanca yaşam" kararıdır ([Ö]).

**Normatif gerekçe [Ö].** 1. %20 dilimi bütçe kısıtı altında karşılanamayan ya da ertelenen gereksinimleri (giyim, sağlık, ulaşım, iletişim) düşük gösterebilir; "yaşamaya yetecek" ile "fiilen harcayabildiği" aynı şey değildir. 3. ve üstü dilimler tasarruf, araç sahipliği ve tercih harcaması barındırır; "minimum" ilkesine uymaz. 2. dilim, yoksulluk düzeyinin hemen üstündeki ama sıkışık olmayan grubu temsil eder. Bu bir ölçülmüş doğrulama değil bir yöntem tercihidir.

**Sonuca etkisi (ölçülmüş).** Dilim seçimi sonucu oynatır: 1. ve 2. %20 ortalaması alınırsa ulaşım oranı 0,494'ten 0,383'e iner ve Ankara neti -%2,7 (-887 TL) değişir (`docs/KARSILASTIRMA.md` bölüm 6). 2022-24 sütunuyla ulaşım oranı 0,4725 olur. Yani dilim ve dönem seçimi ulaşım kaleminde birkaç yüz TL oynatır; en büyük belirsizlik ulaşımın araç içeren kapsamıdır (bölüm 6.3, `README.md` bilinen sınırlar).

### 6.3 Kalem kalem kararlar

- **Ulaşım (en çok dikkat gereken kalem).** HBS "Ulaştırma" payı araç alımı, yakıt, bakım ve sigortayı içerir. Araç sahibi olmayan tek kişi için göreli yöntem ulaşımı **fazla gösterir (üst sınır)**. Örnek: gıda_TL = 6.000 TL ise ulaşım 2.964 TL; 44 biniş x 25 TL = 1.100 TL. İki rakam [Ö] örnek değerlerdir, gerçek fiyat değildir. Normatif alternatif YAML'da hazırdır (`normatif_alternatif`: 22 iş günü x 2 = 44 biniş, `etkin: false`) ama toplu taşıma tarifesi 81 il için derlenmediği ve TÜFE tablosunda olmadığı için kapalıdır. Tarifeler derlenince göreli yöntem kapatılıp biniş yöntemine geçilmelidir. Bu, sonuç üzerinde en büyük tek düzeltmedir.
- **İletişim.** 1 mobil hat ve sabit ev interneti normatif niyetidir; fiyatı yoktur, göreli (gıda_TL x 0,1378). `olcek: karma` (mobil kişi başı, internet hane başı).
- **Giyim, sağlık, kişisel bakım, sosyal-kültür.** Göreli. Sağlıkta niyet cepten giderdir (SGK primi zorunlu sağlık sigortasını karşılar).
- **Ev eşyası ve temizlik.** Deterjan ve temizlik ürünleri COICOP'ta bu grubun içinde olduğundan ayrı "temizlik" kalemi açılmadı.
- **Eğitim: 0.** Çalışan tek yetişkin için zorunlu eğitim gideri yok. Payı göreli yöntemle %1,6 gıda_TL'dir (~100 TL); sonucu etkilemez ama karar açıkça yazılı.
- **Lokanta: dahil değil (kullanıcı kararı, 2026-12-20; aidat ve eğitim de eklenmez).** Kullanıcı listesinde yok; "minimum" ilkesiyle dışarıda. Dahil edilirse gıda_TL'nin %16'sı eklenir (gıda 6.000 TL ise ~960 TL). Ürün kararı olduğu için duyarlılık raporunda ayrı satır olmalı.
- **Konut grubu (HBS "Konut ve kira") kullanılmaz.** Kira ve enerji-su ayrı hesaplandığı için çifte sayım olurdu. Kontrol amacıyla: göreli yöntem konutu 1,1066 x gıda_TL verirdi; gıda_TL ~6.000 TL ise yaklaşık 6.640 TL; normatif konut (kira + enerji + su) bu mertebeyle karşılaştırılıp açıklanmalıdır. (HBS payı izafi kirayı içerebilir, ARASTIRMA.md bölüm 3.4.)
- **Alkol-tütün ve sigorta-finansal hizmet** normatif sepette yok (v1).

---

## 7. BSGP eşlemesi

BSGP 12 grupludur (`tuik_bsgp_grup.xls`, TR=100). Adlar dosyanın sütun başlıklarının Türkçe kısmıdır; kod satır başı Türkçe metni kullanmalıdır.

| Kalem | bsgp_grubu | Ölçeklenir mi? |
|---|---|---|
| Kira | - | **Hayır** (il verisi) |
| Elektrik, doğalgaz | - | **Hayır** (ulusal tek tarife; doğalgaz miktarı HDD ile il bazında ölçeklenir, bölüm 4.3) |
| Su | - | **Hayır** (belediye tarifesi 81 il için yok; BSGP "Konut" kira ağırlıklı) |
| Tüm gıda | Gıda ve alkolsüz içecekler | Evet |
| Giyim | Giyim ve ayakkabı | Evet |
| Ev eşyası, temizlik, bakım | Ev eşyası | Evet |
| Sağlık | Sağlık | Evet |
| Ulaşım | Ulaştırma | Evet |
| İletişim | Haberleşme | Evet |
| Sosyal-kültür | Eğlence ve kültür | Evet |
| Kişisel bakım-çeşitli | Çeşitli mal ve hizmetler | Evet |
| Eğitim, lokanta (v1 dışı) | Eğitim, Lokanta ve oteller | Evet (dahil edilirse) |

**"Konut" grubu bu sepette hiçbir kalemi ölçeklemez.** Çifte sayımı önlemek için kira ve enerji-su bu grupla çarpılmaz (ARASTIRMA.md bölüm 4.3).

BSGP en son saha ölçümü 2024'tür; 2025 değerleri taşınmıştır. HBS 13 grupla çalışır; BSGP'ye eşleme ARASTIRMA.md bölüm 3.2'deki tablodadır.

---

## 8. Bilinen zayıflıklar

Sonucu **aşağı** çekenler:
1. Aidat 0.
2. Kira küçük konut primi olarak ulusal 1,10 içerir (kullanıcı kararı; kanıt kuralı 'uygulanmaz' dedi, `docs/KUCUK_DAIRE_KIRA.md` 5.7). Primin büyüklüğü güncel veriyle doğrulanamadı. 1+1'in TL/m2'si ortancadan yüksek olabilir; yön kira ve net için aşağı yanlıdır, büyüklük 1,10 primde Ankara +1.334 TL net, 1,30 primde +4.002 TL net kadar olabilir (ölçülmüş duyarlılık, hesaba girmez).
3. Gıda kapsamı dar: tuz, salça, baharat, hazır gıda, kabuk kaybı yok.
4. Eğitim 0, lokanta yok, sosyal-kültür oranı çok küçük (%1,2 pay).
5. Isınma il bazındadır ama b = 0,35 gibi zayıf bir üsle ve tek yıllık gürültülü il gözlemiyle uydurulmuştur; gerçek eğim daha dikse soğuk illerde enerji hâlâ eksik, sıcak illerde fazla sayılır (`docs/ISINMA_YONTEMI.md`).
6. Doğalgaz kademe aşımı ve dağıtım bedeli farkı modellenmedi (kademe aşımı yalnızca raporlandı: BOTAŞ Aralık 2026 limitine göre 0/81 il aşar).
7. Odun-kömür kullanılan illerde gerçek ısınma gideri farklı olabilir.

Sonucu **yukarı** çekenler:
1. Ulaşım göreli yöntemle araç harcamasını içerir (üst sınır); normatif biniş yöntemine geçilince düşer.
2. Elektrik hane tabanlı alınmıştır (132 kWh).
3. Göreli kalemlerin çapası gıda_TL'dir; gıda sepeti pahalı çıkarsa (ör. balık-fındık gibi pahalı seçimler) bütün göreli kalemler büyür.

Belirsiz (yön bilinmiyor):
1. 50 m2 doğrulanmış bir istatistik değil kullanıcı kararıdır.
2. Elektrik, doğalgaz ve su miktarları ikincil kaynaklara ve tek bir oda-oranı ölçeğine dayanır.
3. Bölge payları eşit ağırlıklıdır; HBS payı kişi başı değil hane başıdır.
4. TÜBER 2022 2.200 kcal satırı elle teyit edilmedi (bölüm 5.1); dayanak 2015 desenidir. Yağ satırının okunması belirsiz.
5. Bölüşümler (et, tahıl, sebze temsilcileri) [Ö]: fiyatlandıktan sonra gıda_TL'yi yaklaşık %5-10 oynatabilir.
6. Fiyat yılı karışıklığı: elektrik ve doğalgaz Kasım 2026, doğalgaz tüketimi 2024-2025, HBS payları 2023-25, oda sayısı 2021.

**Çözülmemiş engel:** gıda ve su için fiyat kaynağı (bölüm 1). Bu kapanmadan sepetin TL tutarı yoktur.

---

## 9. Ölçülebilir kontroller (kod yazılınca teste çevrilecek)

| # | Kontrol | Beklenen |
|---|---|---|
| S1 | `fiyat_tablosu.maddeler` altındaki 6 madde adı, tablodaki Türkçe ad ile birebir | evet |
| S2 | Her maddenin Kasım 2026 değeri YAML'daki ile aynı | evet (6/6 doğrulandı) |
| S3 | Elektrik 1-10 TL/kWh, doğalgaz 5-60 TL/m3 aralığında (birim varsayımı) | evet |
| S4 | Gıda satırlarında TÜBER grup porsiyon toplamı | süt 3, et 1,5, ekmek-tahıl 5, sebze 3,5, meyve 2,5, kuruyemiş 0,5 (tolerans 0,01) |
| S5 | Her gıda satırında `tufe_maddesi` ya tablodaki bir ad ya da `null`; tablo dışı ad olamaz | evet |
| S6 | HBS ayrıştırması: 12 bölge, her bölgede 13 grup toplamı 100 (+-0,1) | evet |
| S7 | `referans_paylar_2_dilim_2023_25` dosyadan yeniden hesaplanan değerle eşleşir | tolerans 0,01 puan |
| S8 | Oda sayısı Türkiye ortalaması 3,5696 ve ölçek oranı 0,5603 | tolerans 1e-4 |
| S9 | Isınma yön testi: doğu bölgesi çarpanı >= 1,0 | BSGP konutla ölçekleme geçemez; `tests/test_isinma.py::test_dogu_carpani_en_az_bir` (doğu 1,168) |
| S10 | Göreli kalemler çapa olarak ölçeklenmemiş `gıda_TL_ulusal`'ı kullanır | evet (çifte sayım testi: PLI_gıda'yı ikiye katla, göreli tutar değişmemeli) |
| S11 | Fiyat kaynağı bağlı değilken hesap hata verir, 0 ya da tahmin üretmez | evet |
| S12 | Dışarıdaki kontrol: gıda_TL, HBS ulusal gıda harcamasıyla (~11.090 TL/hane, [İ]) aynı mertebede | fiyat bağlanınca |

Bu dosyalar yazılırken yapılan kontroller: S1, S2 (6/6), S4 (YAML'daki 30 satırdan), S7 (dosyadan yeniden hesaplanan paylar). Diğerleri kod yazıldığında bağlanacak.

---

## 9a. Hane (yetişkin 1 ya da 2, çocuk 0-4)

Sepet hattı 10 hane tipi için de çalışır: `sepet.il_sepeti(..., hane_tipi='y2c2')`, `hesapla.hesapla(kira, hane_tipi='y2c2')`. Varsayılan `y1c0` (tek kişi) bu belgenin yukarıdaki hesabını AYNEN çalıştırır; hiçbir ölçek uygulanmaz ve `maas_81_il.csv` ile `kalem_dokumu.csv` hane eklenmeden önceki çıktıyla bayt bayt aynıdır (`tests/test_hane.py` T1; anlık görüntü `cikti/hane_oncesi_*.csv`). Yöntem, gerekçe ve ölçümler `docs/HANE_YONTEMI.md`, girdiler `config/hane.yaml`, kod `gecim81/hane.py`. Hane çıktısı `cikti/hane_81_il.csv`.

Bu belgedeki kalem türleri hanede şöyle ölçeklenir (n = yetişkin + çocuk; epsilon = 0,5149, ulusal hane büyüklüğünden ve iki elektrik uç noktasından türetilir):

| Kalem | Hane kuralı |
|---|---|
| Kira | m2 x aynı il TCMB birim kirası x m2'ye göre sönümlü küçük daire primi; oda = 1 + 1 + ceil(çocuk/2), m2: 1+1 50 (kullanıcı kararı), 2+1 59,1, 3+1 72,5 |
| Elektrik | 132 kWh x n^epsilon x aynı ulusal tarife |
| Doğalgaz | taban x n^epsilon + ısınma(il HDD) x m2/50 (il HDD ölçeklemesi aynen sürer) |
| Su | 4,4 m3 x n x aynı fiyat |
| Gıda | aynı 30 kalem ve ulusal fiyat, TÜBER grup porsiyon oranlarıyla (çocuk 1800 kcal, ikinci yetişkin 2200 kcal); PLI aynı |
| Giyim, sağlık, sosyal ve kültür, kişisel bakım | çapa TEK kişilik ulusal gıda (bölüm 6, değişmez) x oran x PLI x gıda katsayısı (hane gıdası / tek kişi gıdası) |
| Ulaşım | çapa aynı, ölçek yetişkin sayısı (çocuk araç gideri doğurmaz; HBS 'Ulaştırma' yöntemi değişmedi) |
| Ev eşyası ve bakım, iletişim | çapa aynı, ölçek n^epsilon |
| Eğitim, lokanta, aidat | 0 / dahil değil / 0 (kullanıcı kararı) |
| Beklenmedik pay | hane ara toplamı x 1,05 |

Çifte sayım yok: göreli kalemlerin çapası hane değil tek kişi gıdasıdır, hane büyüklüğü yalnızca ölçek çarpanında bir kez girer (S10'un hane karşılığı: `tests/test_hane.py` T6). Ankara'dan örnek (TL/ay, ham): y1c0 kira 13.974, gıda 7.406, enerji-su 1.825, ulaşım 3.762, ara toplam 32.688, net 34.323; y2c2 kira 16.265, gıda 28.016, enerji-su 3.546, ulaşım 7.524, ara toplam 72.583, net 76.212.

---

## 10. Kaynaklar

- TÜİK TÜFE seçilmiş maddeler ortalama fiyatlar: `data/ham/tuik_tufe_ortalama_fiyat.xlsx` [D]
- TÜİK HBS gelir dilimi (İBBS-1): `data/ham/tuik_hbs_gelir_dilimi.xls` [D]
- TÜİK oda sayısı 2021, ısınma yakıtı 2021: `data/ham/tuik_oda_sayisi_2021.xls`, `data/ham/tuik_isinma_yakiti_2021.xls` [D]
- TÜİK BSGP grup endeksleri: `data/ham/tuik_bsgp_grup.xls` [D]
- T.C. Sağlık Bakanlığı, Türkiye Beslenme Rehberi: [TÜBER İngilizce baskı](https://hsgm.saglik.gov.tr/depo/birimler/saglikli-beslenme-ve-hareketli-hayat-db/Dokumanlar/Kitaplar/Turkiye-Beslenme-Rehberi-ingilizce.pdf), [TÜBER 2022 sunum özeti](https://hsgm.saglik.gov.tr/media/attachments/2025/05/12/turkiye-beslenme-rehberi-2022.pdf) [R]
- GAZBİR aylık doğal gaz sektör raporları, ör. [Ocak 2026](https://gazbir.org.tr/uploads/file/Ocak-2026-Sektor-Raporu.pdf), [Haziran 2026](https://gazbir.org.tr/uploads/file/Haziran-2026-Sektor-Raporu.pdf) [İ]
- EMO elektrik tüketimi aktarımı: [BirGün](https://www.birgun.net/haber/emodan-gizli-elektrik-zammi-uyarisi-665387) [İ]
- TÜİK su ve atıksu istatistikleri 2024: [Alomaliye aktarımı](https://www.alomaliye.com/2025/12/09/su-ve-atiksu-istatistikleri-2024/) [İ]
- TÜİK'in madde fiyatı yayımlamayı bırakması: [Borsagündem](https://www.borsagundem.com.tr/iste-tuikin-devlet-sirri-gibi-sakladigi-madde-fiyatlari) [İ]
- Proje araştırma raporu: `docs/ARASTIRMA.md` (bölüm 0, 3, 4, 5.3)
