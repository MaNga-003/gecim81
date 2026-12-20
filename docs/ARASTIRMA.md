# 81 İl İçin Alım Gücüne Göre Optimum Maaş Modeli: Araştırma ve Yol Haritası

Tarih: 20 Aralık 2026 (denetlenmiş sürüm)

**İşaretler**
- **[D]**: önceki araştırma turunda bağımsız doğrulamadan geçti ya da düzeltilmiş haliyle yazıldı.
- **[H]**: bu denetimde kaynak dosyadan yeniden okundu ya da yeniden hesaplandı.
- **[B]**: belirsiz, doğrulanamadı.
- **[Ö]**: bu raporun önerisi; bir kaynağa dayanmaz.

---

## 0. Alınan kararlar ve ilk sürümün kapsamı

Kullanıcı kararları, 20 Aralık 2026. **Raporun geri kalanı bu kararlardan önce yazıldı; çelişki olursa bu bölüm geçerlidir.**

| Konu | Karar |
|---|---|
| Kim için | Tek kişi. Hane hesabı sonraki sürümde |
| Optimum maaş | O ilde insanca yaşamaya yetecek **minimum** maaş |
| Nasıl | Kira, gıda ve diğer yaşam masraflarından projede hesaplanır. Hazır maaş ya da yaşam ücreti rakamı alınmaz |
| Kullanım | Ticari değil |

**Onaylanan varsayımlar:** (1) Ham veriler dışarıdan çekilir, optimum maaş bunlardan üretilir. (2) Kişi yaklaşık 50 m² bir 1+1 evde yaşayan yeni kiracıdır. (3) ML aracı olarak AutoGluon denenecek; basit taban çizgilerini geçerse kullanılır. (4) Sonuç TÜİK ve benzeri kurumların çıktılarıyla karşılaştırılır.

**Rapora etkisi**
- Formül: `Net = [kira + enerji ve su + gıda + diğer kalemler] × 1,05`, ardından brütleştirme. Çalışan sayısı 1 olduğundan bölme adımı yoktur.
- "Üç hane tipi", 1,5 çalışan ve ailede brütleştirme maddeleri (2.3, 2.4, 8, 10) ertelendi. Kod, kişi sayısını sonradan alabilecek biçimde kurulur.
- Eşdeğer maaş hesaplayıcısı (2.1 b) ilk sürümde yoktur.
- Türk-İş bekâr çalışan tutarı (50.998,76 TL, Ankara, Kasım 2026) yalnızca sonucu karşılaştırmak içindir, hesaba girmez.
- Tek kişi için HBS paylarından TL'ye geçiş (5.3) ortalama haneye dayanır. Kira dışı kalemler bu yüzden tek kişiye göre normatif kurulmalıdır.

**Ham veriler:** Araştırmada indirilen dosyalar `data/ham/` klasöründedir (indirme tarihi 20 Aralık 2026). Kaynak adresleri raporun sonundadır.

---

## 1. Yönetici özeti

**Ana tez: "Optimum maaş" ölçülen bir büyüklük değil, normatif bir tanımdır.** Hiçbir veri setinde "doğru maaş" etiketi yoktur. Hangi hane, kaç çalışan, hangi yaşam standardı ve hangi konut sorularının yanıtı insan kararıdır. Makine öğrenmesi (ML) bu kararı veremez, yalnızca eksik girdileri tahmin eder.

| ML'nin çözdüğü | ML'nin çözmediği |
|---|---|
| Kira verisi olmayan 7 ilin kirasını tahmin etmek (nüfusun yaklaşık %1,8'i) [H] | "İnsanca yaşam" standardını belirlemek |
| 26 bölgelik resmi fiyat düzeyini 81 ile dağıtmayı denemek | Hane tipini ve çalışan sayısını seçmek |
| Tahminlerin belirsizlik aralığını vermek | Ücret ile fiyat arasında nedensellik kurmak |
| İlan verisi varsa kirayı konut özelliklerinden arındırmak | Kira dışı fiyatlarda bölge içi dağılımın doğruluğunu kanıtlamak (il düzeyinde resmi genel fiyat endeksi bulunamadı) |

**Altı temel bulgu**

1. **Fiyat düzeyi verisi var, ama il düzeyinde değil.** TÜİK'in Bölgesel Satınalma Gücü Paritesi (BSGP) 26 İBBS-2 bölgesi için yayımlanıyor. 2024'te İstanbul 112,6, Mardin-Batman-Şırnak-Siirt (TRC3) 91,5 (Türkiye=100). 2025 değerleri 111,8 ve 90,7; ancak 2025 yeni saha ölçümü değil, 2024'ten taşınmış değerdir. [H] [[BSGP genel]][bsgp-genel]
2. **İl düzeyinde resmi kira verisi artık var.** TCMB, değerlemesi yapılan konutların birim kirasını (TL/m²) 74 il için çeyreklik yayımlıyor. Ana boşluğun en değerli parçası bu. [H] [[TCMB kira tablosu]][tcmb-kira]
3. **Farkı büyük ölçüde konut yaratıyor.** 2024 konut endeksi İstanbul'da 147,3, Ağrı-Kars-Iğdır-Ardahan'da (TRA2) 73,8. Gıda yalnızca 95,1-106,0 aralığında. [H] [[BSGP gruplar]][bsgp-grup]
4. **Sonucu tanım kararları belirler.** Genel fiyat düzeyinde en pahalı bölge en ucuzundan yaklaşık %23 pahalı. Yeni kiracı kirasında İstanbul/Ağrı oranı ise yaklaşık 4,3. [H] "Kiracı mı, kaç m², kaç çalışan" kararı, algoritma seçiminden daha çok fark yaratabilir.
5. **Örneklem 81 değil.** Resmi fiyat düzeyi etiketi 26 bölgeden geliyor; bunların yalnızca üçü (İstanbul, Ankara, İzmir) tek illi. Karmaşık modeller bu veriyle aşırı öğrenir.
6. **Konut satış fiyatı, 66 göstergenin denenen bölümünden çok daha iyi bir kira tahmincisi.** İl dışarıda bırakılan denemede ortanca hata satış fiyatıyla %4,2, dört göstergeyle %9,8. [H] Kullanıcının dosyasına eklenecek ilk iki sütun TCMB kirası ve satış fiyatı olmalı.

**Öneri:** Maaşı doğrudan tahmin eden bir model kurmayın. Önce il fiyatlarını kurun, ardından şeffaf bir yaşam ücreti formülü uygulayın. Gerçekleşen ücretleri yalnızca karşılaştırma için kullanın.

---

## 2. Kavramsal çerçeve: hedef nasıl tanımlanmalı?

### 2.1 Üç seçenek

| Seçenek | Formül | Yanıtladığı soru | Güçlü yanı | Zayıf yanı |
|---|---|---|---|---|
| **(a) Yaşam ücreti** | (sepet maliyeti ÷ çalışan sayısı) + vergi ve SGK | Bu ilde geçinmek için ne gerekir? | Amaca en yakın, kalem kalem açıklanabilir | Normatif varsayımlara duyarlı |
| **(b) Eşdeğer maaş** | referans **net** maaş × (il fiyat düzeyi ÷ referans fiyat düzeyi) | Ankara'daki X TL'nin bu ildeki karşılığı nedir? | Basit, hızlı | Yeterliliği ölçmez; referans yetersizse sonuç da yetersizdir |
| **(c) Piyasa ücreti** | SGK il ortalamasının tahmini | Bu ilde ne ödeniyor? | 81 ilde gözlenen veri | Optimumu değil mevcut durumu öğrenir |

**(b) için iki uyarı**
- **Yön:** Doğru çarpan *hedef il ÷ referans ildir*. Basındaki "İstanbul'un 1.000 TL'si TRC3'te 1.231 TL" ifadesi alım gücünü anlatır. İstanbul'daki 1.000 TL'lik sepet TRC3'te yaklaşık **813 TL** tutar. [H] [[haber]][haber24]
- **Net üzerinden çalışır:** Vergi artan oranlı olduğu için çarpan brüte uygulanmaz. Önce nete çevrilir, çarpılır, sonra yeniden brütleştirilir.

Örnek: Net asgari ücret (28.075,50 TL) Türkiye ortalamasındaki alım gücü kabul edilirse, 2024 endeksiyle İstanbul karşılığı yaklaşık 31.613 TL, TRC3 karşılığı yaklaşık 25.689 TL olur. Bu yalnızca eşdeğerliktir, yeterlilik göstermez. BSGP ortalama hanenin sepetini yansıtır; yeni kiracı bir hane için iller arası fark bundan çok daha büyüktür.

### 2.2 (c) neden ana hedef olamaz?

- 2025'te 4/a sigortalılarının **%40,5'i taban kazançta** bildirildi. Yoksul illerde ortalama, yerel fiyatı değil ulusal asgari ücreti yansıtıyor. [D] [[SGK 2025]][sgk-zip]
- Özel sektör ortalama günlük kazancı Kocaeli'de 2.199 TL, Mardin'de 1.002 TL. Mardin ortalaması brüt asgari ücretin 1,16 katı. [D] [[SGK 2025]][sgk-zip]
- Prime esas kazanç *bildirilen* kazançtır. Eksik bildirim ve tavan kesmesi nedeniyle gerçek ücretten sapabilir.
- TEPAV, 2022'de İstanbul'un özel sektör tam zamanlı ücret sıralamasında 2. olduğunu, fiyat düzeltmesinden sonra 20. sıraya düştüğünü gösterdi. [D] [[TEPAV]][tepav]

### 2.3 Önerilen hibrit [Ö]

1. **Ana çıktı (a):** il × hane tipi için net ve brüt yaşam ücreti, belirsizlik aralığıyla.
2. **İkinci çıktı (b):** "Şu ildeki X TL'nin karşılığı" hesaplayıcısı. Aynı fiyat katmanını kullanır.
3. **Karşılaştırma (c):** `açık = yaşam ücreti ÷ SGK özel sektör ortalaması`. Her iki taraf da brüt ve aynı döneme ait olmalıdır.

**Formül**

```
Sepet(il, hane)  = [ Konut(il, hane) + Enerji_su(il, hane) + Σ_g Ulusal_g(hane) × PLI_g(il)/100 ] × 1,05
Net ihtiyaç      = Sepet ÷ tam zamanlı eşdeğer çalışan sayısı
Brüt maaş        = brütleştir(Net ihtiyaç, yılın vergi ve SGK kuralları)
```

- `PLI_g`: g harcama grubunun fiyat düzeyi endeksi (Türkiye=100). Toplamdaki g'ler **konut grubunu içermez**; konut, enerji ve su ayrı hesaplanır.
- `Ulusal_g`: Türkiye ortalama fiyatlarıyla TL tutar. Bölgesel harcama payları kullanılırsa fiyat farkı iki kez sayılır.
- `1,05`: beklenmedik gider payı. Anker ve WageIndicator yöntemlerinde de %5'tir. [D] [[Anker notu]][anker-not] [[WageIndicator]][wi]
- Çalışan sayısı: ILO yöntemi çok kişilik ailede varsayılan olarak 1,5 tam zamanlı yetişkin alıyor. [D] [[ILO]][ilo] Bu uluslararası bir varsayımdır. Kadın istihdamı düşük illerde gerçek duruma uymayabilir, bu yüzden duyarlılıkta 1,0 da gösterilir.
- Şablon: MIT modeli 12 hane tipi ve 8 gider kalemiyle çalışıyor, vergiyi yinelemeli ekliyor. [D] [[MIT teknik belge]][mit-doc]

### 2.4 Brütleştirme kuralları (2026)

| Parametre | Değer | Kaynak |
|---|---|---|
| Asgari ücret | brüt 33.030 TL, net 28.075,50 TL [H] | [[ÇSGB]][csgb] [[EY]][ey-asgari] |
| İşçi kesintisi | SGK %14 + işsizlik %1 [H] | [[oran tablosu]][sgk-prim] |
| İşveren payı | teşviksiz %23,75; imalat dışı teşvikli %21,75; imalat %18,75 [H] | [[oran tablosu]][sgk-prim] |
| Ücret gelir vergisi dilimleri | 190 bin TL'ye kadar %15; 400 bin %20; 1,5 milyon %27; 5,3 milyon %35; üstü %40 [H] | [[EY sirküler]][ey-sirk] |
| SGK tavanı | aylık 297.270 TL (brüt asgari ücretin 9 katı) [H] | [[EY]][ey-asgari] |
| İstisna (Ocak) | gelir vergisi 4.211,33 TL; damga vergisi 250,70 TL [H] | [[EY]][ey-asgari] |

- **Sağlama:** 33.030 × 0,85 = 28.075,50 TL, resmi netle aynı. 33.030 × 1,2175 = 40.214,03 TL, EY'nin imalat dışı işveren maliyetiyle aynı. [H]
- **Kümülatif vergi tuzağı:** Net maaş yıl içinde değişir. 50.000 TL brütün neti Ocak'ta 40.207,52 TL, Aralık'ta 36.511,30 TL, yıllık ortalaması **38.844,63 TL**'dir. [H] (Kendi hesabımız; bordro yazılımıyla karşılaştırılmadı.) Hedef **yıllık ortalama net** olmalıdır.
- **İstisna sabit değildir:** Asgari ücretin kendi kümülatif matrahı yılın ikinci yarısında %20 dilimine geçer, istisna da büyür. Ocak tutarını 12 ay sabit almak neti olduğundan düşük gösterir.
- **Çalışan başına ayrı vergi:** Her çalışanın dilimi ve istisnası ayrıdır. Hane netini tek kişi gibi brütleştirmeyin. "1,5 çalışan" bir tam ve bir yarım zamanlıysa iki ayrı bordro hesaplanır.
- **2027 parametreleri kodda sabitlenmemeli.** Bu denetimde 2027 asgari ücretine ilişkin karar bulunamadı. Bakan, 16 Aralık'ta üçüncü toplantının izleyen hafta yapılacağını söyledi. [H] [[BloombergHT]][asgari-2027]
- 2027 dilimleri için %27,83'lük yeniden değerleme oranı **geçici** varsayım olabilir; resmi tarife değildir. [[Alomaliye]][yeniden-deger]

---

## 3. Veri envanteri

### 3.1 Çekirdek kaynaklar

| Kaynak | Ne ölçer | Düzey | Son dönem | Erişim | Güvenilirlik ve sınır |
|---|---|---|---|---|---|
| [TÜİK BSGP genel][bsgp-genel] | Genel fiyat düzeyi | İBBS-2 (26) | 2025 | Açık .xls | Yüksek. Saha ölçümü yalnızca 2008, 2012, 2017, 2024; diğer yıllar taşınmış [H] |
| [TÜİK BSGP gruplar][bsgp-grup] | 12 harcama grubu endeksi | İBBS-2 | 2024 | Açık .xls | Yüksek. "Konut" grubu su ve enerjiyi de içerir [H] |
| [TCMB birim kira][tcmb-kira] | Ortanca kira, TL/m² | 74 il | 2026 Ç3 | EVDS `bie_bk`, `TP.BK.<İL>` | Yüksek. Değerleme uzmanı tahmini, yeni kiracı esaslı, kalite düzeltmesiz |
| [TCMB birim satış fiyatı][tcmb-satis] | Konut satış fiyatı, TL/m² | 76 il | 2026 Ç3 | EVDS `bie_birimfiyat` | Yüksek. Bingöl ve Şırnak'ı da kapsar [H] |
| [TÜİK HBS bölgesel][hbs-bolge] | Harcama payları | İBBS-2 | 2023-25 | Açık .xls | Yüksek. TL değil pay; küçük bölgelerde oynak |
| [TÜİK HBS gelir dilimi][hbs-dilim] | %20'lik dilime göre paylar | İBBS-1 (12) | 2023-25 | Açık .xls | Yüksek. Pay tablosu; 13 harcama grubu [H] |
| [TÜİK HBS ulusal TL düzeyi][hbs-tl] | Hane başına aylık harcama: 64.104 TL | Ulusal | 2025 | Haber aktarımı [H] | Orta. TÜİK bülteninden teyit edin |
| [Oda sayısına göre hane][oda] | Oda dağılımı, ortalama oda | 81 il | 2021 | Açık .xls [H] | Yüksek ama tek kesit. Ortalama oda Türkiye 3,6; Ankara 4,0; Ağrı 3,4 |
| [SGK Yıllığı 2025][sgk-zip] | Prime esas günlük kazanç (Tablo 1.17) | 81 il | 2025 | Açık zip; [2007-2025 arşivi][sgk-arsiv] | Yüksek. Taban yığılması var, medyan yok, işyeri iline göre |
| [Konut mülkiyeti][mulkiyet] | Kiracı ve ev sahibi oranı | 81 il | 2021 | Açık .xls | Yüksek ama tek kesit. Kiracı payı Türkiye %27,6 |
| [Isınma yakıtı][yakit] | En çok kullanılan yakıt | 81 il | 2021 | Açık .xls | Yüksek ama tek kesit. Doğalgaz Ankara %92,4, Ağrı %16,7 |
| [MGM gün-derece][mgm] | Isıtma ve soğutma ihtiyacı (HDD, CDD) | İstasyon (nokta) | 2026 Kasım; yıllık seri 1991'den | Web tablosu [H] | Yüksek. İl ortalaması değil; il merkezi istasyonu seçilmeli |
| [GYKA bölgesel gelir][gyka] | Eşdeğer fert geliri | İBBS-2 | 2025 (gelir yılı 2024) | Açık .xls | Yüksek. Doğrulama içindir, fiyat değildir |
| [Türk-İş][turkis] | Açlık ve yoksulluk sınırı | Ankara | Kasım 2026 | Haber, bülten | Orta. Sendika hesabı; yöntemi eleştiriliyor |
| [Akaryakıt il fiyatları][akaryakit] | Benzin, motorin, LPG | 82 fiyat bölgesi | Aralık 2026 | CSV | Orta. Üçüncü taraf derlemesi, seri Eylül 2026'da başlıyor |
| [HDX sınırları][hdx] | İl ve ilçe poligonları | 81 il, 973 ilçe | 2025 | Açık, CC BY-IGO | Yüksek. `TUR.034` kodundaki son üç hane plaka |

**Erişim notları**
- TÜİK portalının .xls uçları anahtarsız indi. [H] SDMX servisi ise anahtar istiyor (401). [D] [[SDMX belgesi]][tuik-sdmx]
- TCMB tablo sayfaları JavaScript ile yükleniyor; düz indirme boş bir kabuk döndürüyor. Üretim hattında EVDS API kullanın. [H]
- TCMB kira serisi 2018 Ç1'den 2026 Ç3'e 35 çeyrek. Kapsanan il sayısı 67'den 74'e çıkmış, yani panel dengesiz. [H] Geçmiş çeyrekler revize edilebildiği için indirme tarihini saklayın.
- TCMB'nin kira ve satış serilerinde il kodları aynı değil (`GAZIANTEP` / `ANTEP`, `SANLIURFA` / `URFA` gibi). Ad eşlemesi sessizce il düşürebilir; plaka koduyla birleştirin. [H]

### 3.2 Sınıflama uyumsuzluğu: BSGP 12 grup, HBS 13 grup [H]

Güncel HBS tablolarının grupları BSGP ile bire bir örtüşmüyor. Payı endeksle çarpmadan önce eşleme tablosu gerekir:

| HBS grubu | BSGP karşılığı [Ö] |
|---|---|
| Bilgi ve iletişim | Haberleşme (yaklaşık; kapsam tam aynı değil) |
| Sigorta ve finansal hizmetler + kişisel bakım ve çeşitli | Çeşitli mal ve hizmetler |
| Eğlence, spor ve kültür | Eğlence ve kültür (yaklaşık) |
| Diğer gruplar | Aynı adlı grup |

### 3.3 Koşullu kaynaklar

| Kaynak | Olası rol | Engel |
|---|---|---|
| [Market Fiyatı API'si][marketfiyati] | Sabit gıda sepetini fiyatlama | Belgelenmemiş, kullanım koşulu belirsiz. Ankara-Diyarbakır denemesinde 24 ortak üründen 22'si aynı fiyattaydı; zincir market il farkı sinyali zayıf |
| [Emlakjet ilan CSV'leri][emlakjet] | İlan düzeyinde kira modeli | Lisans yok. 79 il, Şırnak ve Iğdır'da birer ilan |
| [REIDIN][reidin] | TCMB'de eksik illerin kirası | Ücretli. Bülteni Şırnak ve Tunceli için de manşet veriyor |
| [Anker İstanbul 2026][ari] | Dış doğrulama | Var olduğu doğrulandı, rakamlar hesap girişi istiyor. Yalnızca üç ilçe |
| [TÜİK sosyoekonomik seviye][ses] | Karşılaştırma değişkeni | İl ve ilçe düzeyi, referans 2023; haberden doğrulandı [H]. Ücretle ilişkili olduğu için fiyat modeline girmemeli |
| [Meta göreli refah endeksi][rwi] | Yardımcı değişken | CC BY-NC 4.0, ticari kullanıma kapalı |

### 3.4 Belirsizler [B]: modele girmeden kontrol edin

| Konu | Belirsizlik |
|---|---|
| HBS "konut ve kira" payında izafi kira | Ev sahiplerinin varsayımsal kirasının dahil olup olmadığı teyit edilemedi. Dahilse paylar kiracının nakit giderini göstermez |
| Doğalgaz dağıtım bedellerinin tam il listesi | Bedel dağıtım şirketine göre değişiyor; yalnızca [birkaç şirket][gaz-dagitim] görüldü |
| İl kademe limitleri | Uygulama [haberle][botas] doğrulandı, resmi 81 il tablosu alınamadı |
| Toplu taşıma tarifeleri | 81 ili kapsayan bir derleme bulunmadı |
| [EPDK bayi fiyat bülteni][epdk] | 81 il kırılımı form sorgulanmadığı için görülmedi |
| [İPA İstanbul yaşam maliyeti][ipa] | Tutarlar doğrulanamadı |
| Belediye su tarifeleri | [30 büyükşehir derlemesi][su] var, kalan 51 il yok |
| HİA mikroverisinin erişim koşulu | TÜİK belgesinden doğrulanamadı |
| TÜİK [MEDAS][medas] bölgesel TÜFE | Kapsadığı düzey ve yıllar görülemedi |
| WageIndicator Türkiye il kırılımı | Doğrulanamadı, veri ücretli |
| TÜİK il düzeyinde medyan ücret | Aramada böyle bir bülten bulunamadı; yokluğu kanıtlanmadı |

### 3.5 Kullanılmaması gerekenler

- **Eurostat'ın Türkiye İBBS-1 kazanç verisi:** Çürütüldü; yalnızca ulusal değer var. [[Eurostat]][eurostat-ses]
- **BSGP'nin "SGP değeri" tablosu:** Fiyat endeksinin 100'e bölünmüş hali. Birlikte kullanım tam eşdoğrusallık yaratır. [[TÜİK]][bsgp-sgp]
- **Bölgesel yoksulluk sınırı (geçim çapası olarak):** Bölge medyanının sabit oranıdır. Model "az kazanan yerde az maaş yeter" sonucunu öğrenir. [[TÜİK]][yoksulluk]
- **Özel maaş siteleri:** En fazla 6 şehir var ve değerler yapay biçimde birbirine yakın. [[örnek]][secretcv]
- **SGK 4/b esnaf kazancı:** Neredeyse tamamı tabanda bildiriliyor.

---

## 4. Ana boşluk ve çözümü

### 4.1 Boşluk

- İl düzeyinde resmi genel fiyat düzeyi endeksi bulunamadı. Bulunan en ince resmi düzey İBBS-2.
- TÜFE metodolojisi endeksi "Türkiye geneli için tahmin veren" olarak tanımlıyor. [D] [[TÜFE yöntemi]][tufe-metod] Bölgesel TÜFE Nisan 2022'den sonra yayımlanmıyor. [D] [[T24]][t24]
- Aynı bölgedeki illere tek değer vermek büyük farkları siliyor. 2024'te birim kira Muğla'da 229, Denizli'de 104 TL/m²; ikisi de aynı bölgede. [H] [[TCMB]][tcmb-kira]

### 4.2 Çözüm yolları

| Yol | Nasıl | Değerlendirme |
|---|---|---|
| **A. Resmi kirayla indirme** | Konutta il kirası, diğer gruplarda bölge endeksi | **MVP için seçin.** Resmi veri, az varsayım |
| **B. Göstergelerle dağıtım** | Kira dışı gruplarda 66 göstergeden seçilmiş 1-3 değişken | **v1'de deneysel.** Bölge içi doğruluğu sınanamaz; kanıt yetersizse bölge değeri kalır |
| **C. Hedonik ilan endeksi** | İlan kirasını m², oda ve ilçeden arındırma | **v2.** Veri izni şart |
| **D. Market verisi** | Ortak ürünlerle il gıda endeksi | Kontrol ve TL fiyatlama için; il farkını açıklama gücü zayıf |

### 4.3 A yolunun hesabı

Bölge düzeyinde TCMB kirası ile BSGP konut endeksi arasında log korelasyon **0,96**, eğim **0,59** (standart hata 0,04; 26 bölge, 2024). Nüfusla ağırlıklandırınca eğim 0,58. [H] Eğim 1'in altında olduğu için kira oranı endekse bire bir aktarılmamalı:

```
PLI_konut(il) = k_bölge × PLI_konut(bölge) × [ kira(il) ÷ kira(bölge) ]^0,59
```

`k_bölge`, illerin ağırlıklı ortalamasını resmi bölge değerine eşitler.

**Varsayım açıkça yazılmalı:** 0,59 *bölgeler arası* farktan ölçüldü, *bölge içi* farka uygulanıyor. İkisinin eşit olduğu sınanamıyor. Küçük standart hata bu belirsizliği göstermez; duyarlılıkta 0,4-1,0 aralığı denenmelidir. [Ö]

**Çifte sayım uyarısı:** Kiracı bütçesinde kira doğrudan TL olarak giriyorsa `PLI_konut` kiraya tekrar uygulanmaz. İki ayrı kullanım vardır:

- **Eşdeğer maaş (b):** `PLI_konut(il)` kullanılır.
- **Yaşam ücreti (a):** kira = m² × TL/m². Enerji ve su ayrı kalemdir.

**m² varsayımı:** TL/m² ortancası küçük ve büyük konutlarda aynı değildir; küçük dairenin m² kirası genellikle daha yüksektir. Bekâr hanede doğrudan çarpım kirayı olduğundan düşük gösterebilir. v2'de hedonik modelle düzeltilir.

### 4.4 Eksik 7 ilin kirası

Ardahan, Bayburt, Bingöl, Gümüşhane, Hakkari, Şırnak ve Tunceli'de kira yok. 2026 Ç3 verisiyle yapılan deneme [H]:

| Yöntem (74 il, her seferinde il dışarıda) | Ortanca hata | Hataların %90'ı şunun altında |
|---|---|---|
| Ulusal ortanca | %17,1 | %36,1 |
| Aynı bölgedeki diğer illerin ortalaması | %12,2 | %30,7 |
| Ridge, 4 gösterge (yoğunluk, şehirleşme, yükseköğretim, turizm yatağı) | %9,8 | %28,4 |
| Ridge, yalnızca satış fiyatı | **%4,2** | **%9,5** |

- **Bingöl ve Şırnak:** satış fiyatı mevcut; kira bundan tahmin edilir. Basit regresyon yeterli.
- **Diğer beş il:** satış fiyatı da yok; bölge ve göstergelerle tahmin edilir. Aralık geniş olur ve arayüzde "tahmin" etiketi taşır.
- **İki ihtiyat payı:** Kira ve satış fiyatı aynı değerleme sürecinden geldiği için aralarındaki uyum kısmen yapısal olabilir. Eksik iller ayrıca rastgele eksik değildir: çoğu küçük ve konut piyasası ince. Gerçek hata tablodakinden büyük olabilir.

### 4.5 Bölge içi dağıtım gerçekten işe yarıyor mu? [H]

Kirada hem bölge hem il değeri bilindiği için yöntem burada sınanabilir. Bölge ortalaması verilip il sapması tahmin edildi (71 il, test edilen bölge eğitim dışında):

| Yöntem | Ortanca hata | Ortalama hata | Hataların %90'ı şunun altında |
|---|---|---|---|
| Bölge değerini aynen atama | %8,3 | %8,7 | %18,1 |
| 4 göstergeyle dağıtım | %5,9 | %7,5 | %17,8 |
| Satış fiyatıyla dağıtım | %3,0 | %3,2 | %7,2 |

Genel göstergeler ortanca hatayı düşürüyor, büyük hataları neredeyse hiç azaltmıyor. Bu sonuç kira içindir. Sağlık, eğitim ya da lokantada aynı kazancın olacağını göstermez.

### 4.6 Fay-Herriot hakkında düzeltme

Fay-Herriot küçük alan modeli, **il düzeyinde doğrudan bir ölçüm ve onun örnekleme varyansını** ister. BSGP'de il ölçümü yok; TCMB kirası için yayımlanmış bir varyans da bulunmadı. 26 değeri 81 ile dağıtmak Fay-Herriot değil, **kısıtlı mekânsal dağıtım** problemidir. Fay-Herriot ancak ilan verisinden varyanslı il endeksi üretilirse (v2) uygundur.

### 4.7 Yöntemin uluslararası dayanağı

| Örnek | Projeye katkısı |
|---|---|
| [BEA, ABD][bea] | Kirayı ayrı veri kaynağından tahmin edip diğer gruplarla birleştirir |
| [ISTAT, İtalya][istat] | Kirada hedonik regresyon, bölgesel parite hesabı |
| [IW/BBSR, Almanya][iw] | 400 ilçe endeksi; ilan kirasından mevcut kiraya geçiş modeli |
| [Rokicki ve Hewings, Polonya][polonya] | 16 bölgeden 66 alt bölgeye iniş; 26→81 probleminin en yakın benzeri |
| [OECD 2019][oecd] | Uyarı: yalnızca gelir ve sektör yapısına dayalı model Ankara'yı İstanbul'dan pahalı buluyor ve alt ucu aşırı açıyor |

---

## 5. Model mimarisi

### 5.1 Akış

```
Ham veri → Fiyat katmanı (il × grup) → Sepet (il × hane) → Çalışan sayısı → Brütleştirme → Maaş ve aralık
                ↑ ML burada                ↑ normatif         ↑ normatif       ↑ mevzuat
```

### 5.2 Bileşenler

| Bileşen | Veri | Model | Gerekçe |
|---|---|---|---|
| **Kira** | TCMB il kirası, satış fiyatı | 74 ilde gözlem; 2 ilde satış fiyatı regresyonu; 5 ilde bölge + gösterge ridge'i | En büyük fark burada, gözlem de var |
| **Gıda** | BSGP gıda endeksi, normatif sepet | Bölge değeri, il düzeltmesi yok | Aralık dar; ML'nin kazancı sınırlı |
| **Ulaşım** | BSGP ulaştırma endeksi, akaryakıt; v1'de toplu taşıma tarifeleri | Bölge değeri + gözlenen tarifeler | Akaryakıtta iller arası fark yaklaşık %4-5 |
| **Enerji ve ısınma** | Yakıt türü, MGM gün-derece, gaz kademesi ve dağıtım bedeli | Kural tabanlı: ihtiyaç × yakıt karması × fiyat | Hem tüketim hem birim fiyat ile göre değişiyor |
| **Sağlık, eğitim, lokanta** | BSGP grup endeksleri, 1-3 il göstergesi | Varsayılan bölge değeri; v1'de deneysel dağıtım | Bölge farkı geniş: sağlık 73,6-136,8; eğitim 58,6-138,8 [H]; bütçe payları ise küçük |
| **Diğer** | BSGP grupları | Bölge değeri | Haberleşme ve tütünde fark yok denecek kadar az |

**Doğalgaz tek fiyatlı değildir.** [H]
- 4 Nisan 2026'dan beri iki kademe var ve limitler ile göre değişiyor. Limit aşılırsa **tüketimin tümü** ikinci kademeden faturalanıyor. Ekim'de Ankara'da kademeler 17,36 ve 26,21 TL/m³ idi. [[Alomaliye]][gaz-kademe]
- Dağıtım bedeli de şirkete göre farklı. Şubat 2026 haberinde Antalya 5,21, Erzurum 4,87, İzmir 3,77, İstanbul 2,15 TL. [[Evrensel]][gaz-dagitim]

### 5.3 Sepet TL tutarı

Bölgesel HBS tabloları yalnızca pay verir. Ulusal TL düzeyi ise vardır: 2025'te hane başına aylık 64.104 TL, bunun %17,3'ü gıda (yaklaşık 11.090 TL). [H] [[rakamlar]][hbs-tl]

1. **Gıda (normatif):** Besin ölçütlü sepet TL olarak fiyatlanır.
2. **Konut (normatif):** hane tipine göre m² × il kirası.
3. **Diğerleri (göreli):** `gıda TL × (grup payı ÷ gıda payı)`. Paylar **ulusal** gelir dilimi tablosundan alınır; bölgesel paylar yerel fiyatı zaten içerir.

**Türk-İş tutarını göreli adımın çapası yapmayın.** Türk-İş'in gıda tutarı (Kasım 2026, 4 kişi: 39.507,96 TL [H]) HBS'deki fiili gıda harcamasının çok üstünde; dönem ve hane farkı bu açığın yalnızca bir bölümünü açıklayabilir. Bu tutar %17,3'lük ortalama gıda payına bölünürse toplam sepet yaklaşık 228.000 TL çıkar. Oysa Türk-İş'in kendi yoksulluk sınırı 128.690 TL'dir. Yüksek bir gıda çapasını düşük bir gıda payıyla bölmek sepeti şişirir. TEPAV da Türk-İş yöntemini eleştiriyor. [[Türk-İş]][turkis] [[TEPAV]][tepav]

**Koruma önlemleri [Ö]**
- Göreli kalemler iki yoldan hesaplanır: gıda çapasıyla ve güncellenmiş HBS TL düzeyiyle. Fark %20'yi aşarsa varsayım gözden geçirilir.
- Ulaştırma payı araç alımını da içerebilir ve dilime çok duyarlıdır (İstanbul'da en düşük dilimde %9,1, en yüksekte %26,0 [H]). Ulaşım, mümkünse abonman ya da yakıt üzerinden normatif kurulur.

Bu kurgu, ILO'nun "gıda ve konut normatif, diğerleri göreli" ayrımıyla uyumludur. [[ILO]][ilo]

**Dilim seçimi önemli:** İstanbul'da en düşük %20'lik grup bütçesinin %39,5'ini konuta, %21,2'sini gıdaya ayırıyor. En yüksek grupta bu paylar %26,7 ve %10,0. [H] [[HBS dilim]][hbs-dilim]

### 5.4 Zaman güncellemesi

- Kira dışı gruplar: 2024 uzamsal deseni sabit tutulur, düzey ulusal TÜFE grubuyla taşınır.
- Kira: son TCMB çeyreği kullanılır. Aylık Yeni Kiracı Kira Endeksi il değil, 19 bölgesel tabaka düzeyindedir. [D] [[TCMB yöntem]][tcmb-blog]
- Mevcut kiracı senaryosu: yenilemede yasal üst sınır TÜFE'nin 12 aylık ortalamasıdır; Aralık 2026 için %31,13. [H] [[haber]][kira-sinir]
- Sabit desen varsayımı zayıftır: gıdada en pahalı bölge 2017'de İstanbul (111,0), 2024'te TR22 (106,0) idi. [H] [[BSGP gruplar]][bsgp-grup] Hata geçmişe dönük testle ölçülür (Bölüm 6).

### 5.5 Algoritma tercihleri

| Algoritma | Karar | Neden |
|---|---|---|
| Bölge değerini aynen atama | **Zorunlu taban çizgisi** | Geçilemeyen model kullanılmaz |
| Tek değişkenli log regresyon (kira ~ satış fiyatı) | **MVP** | Ortanca hata %4,2; daha karmaşığına gerek görünmüyor |
| Ridge / elastic net | **v1 ilk model** | Az değişkenle 26-74 satırda kararlı |
| Hiyerarşik Bayes (il ⊂ bölge) | **v1, ridge'i geçerse** | Bölge toplamı kısıtını ve belirsizliği birlikte taşır; sonuç ön dağılıma duyarlıdır |
| Uzamsal etki (BYM/ICAR) | Koşullu | Artıklarda anlamlı uzamsal yapı varsa |
| LightGBM / CatBoost | **Yalnızca ilan düzeyinde (v2)** | On binlerce satır ister |
| MGWR, derin öğrenme | Kullanmayın | n=81 için kararsız |
| Kümeleme (3-5 grup) | Yalnızca sunum | Ücret düzeyi üretmez |

### 5.6 Az örnek sorunu

- **Değişken sayısı sınırlanır.** 26 bölgeyle 1-3, 74 illik kira modelinde en çok 3-6. Adaylar veri görülmeden, ekonomik gerekçeyle yazılır.
- **66 göstergenin çoğu tekrar eder.** Dosyada GSYH hem dolar hem TL, kredi ve mevduat hem toplam hem pay ya da kişi başı olarak duruyor. "TR içindeki pay" sütunları il büyüklüğünü ölçer; turizm yatağı gibi olanlar önce nüfusa bölünmelidir. [H]
- **Eski BSGP turları dikkatle havuzlanır.** Dört saha yılı 104 satır verir ama bunlar bağımsız değildir. TÜFE ile taşınmış ara yıllar yeni gözlem sayılmaz.
- **Hedef sızıntısı önlenir.** Standartlaştırma ve değişken seçimi her katın içinde yapılır.
- **Bölge dışarıda bırakılarak doğrulanır.** Rastgele bölme komşu iller yüzünden hatayı düşük gösterebilir.
- **Tanımlanamayan kısım açıkça söylenir.** Bölge ortalamaları, kira dışı fiyatların *bölge içi* farkını belirleyemez. Bu fark göstergelerden ve ön dağılımdan gelir; aralık bunu yansıtmalıdır.

### 5.7 Endojenlik tuzağı (ücret → fiyat → ücret)

Yüksek ücret kirayı yükseltir, yüksek kira da ücret talebini artırır. Moretti'nin modeli bu ortak dengeyi ele alır ve reel ücretin refahla bire bir örtüşmediğini vurgular. [D] [[Moretti]][moretti] Fiyatı ücretten tahmin edip sonra o fiyatla ücret önermek döngüseldir.

| Mevcut göstergeler | Fiyat modelinde kullanım |
|---|---|
| Prime esas kazanç, kadın/erkek kazanç oranı | **Dışarıda.** Yalnızca karşılaştırma |
| Kişi başı GSYH, mevduat, kredi, otomobil, İGE | **Ana modelde yok.** Duyarlılık testinde denenir |
| Konut satış sayısı, net göç | Dikkatli; talep göstergesi |
| Nüfus yoğunluğu, şehirleşme, kişi başı turizm yatağı, nüfus | **Öncelikli adaylar** |
| Yükseköğretim oranı | Koşullu; gelirle ilişkili |
| Hane büyüklüğü, bağımlılık oranları | Fiyat modelinde değil, **hane katmanında** |
| İstihdam oranı | Çalışan sayısı için yardımcı gösterge |

Bu seçim döngüselliği azaltır, tamamen kaldırmaz. Çıktı nedensel değil, betimleyici sunulmalıdır.

---

## 6. Ölçülebilir doğrulama planı

**Eşikler öneridir [Ö].** 4 ve 5 numaralı eşikler bu denetimde ölçülen taban çizgilerine göre ayarlandı. Diğerleri ilk ölçümden sonra sabitlenip kalıcı teste bağlanmalıdır.

### 6.1 Otomatik testler

| # | Test | Metrik | Eşik |
|---|---|---|---|
| 1 | Bölge tutarlılığı | İllerin ağırlıklı ortalaması − resmi BSGP | ≤ 0,1 puan |
| 2 | Sepet ağırlığı | Grup endekslerinden kurulan genel endeks − resmi genel endeks (26 bölge) | Ort. mutlak hata ≤ 2 puan |
| 3a | Göstergenin bölgeler arası gücü | Bölge dışarıda bırakılarak grup endeksi hatası | Ulusal ortalama (100) tahmininden en az %10 düşük, fark bootstrap aralığında sıfırı içermez |
| 3b | Bölge içi dağıtım yöntemi | Kirada sözde deney (Bölüm 4.5) | Bölge değerinden (%8,3) düşük ortanca hata |
| 4 | Kira tahmini, satış fiyatı var | 74 ilde, il dışarıda bırakılarak ortanca mutlak yüzde hata | ≤ %6; hataların %90'ı ≤ %12 |
| 5 | Kira tahmini, satış fiyatı gizli | Aynı test | ≤ %11 ve bölge ortalamasından (%12,2) iyi |
| 6 | Aralık kapsaması (%90) | Kirada 74 il | 62-71 il aralıkta |
| 7 | Aralık kapsaması (%90) | Fiyat endeksinde 26 bölge | En az 21 bölge |
| 8 | Zaman taşıma | 2017 desenini 2024'e taşıma hatası | Ölçülür, aralığa eklenir |
| 9 | Artıklarda uzamsal yapı | Moran's I, permütasyon p değeri | p ≤ 0,05 ise uzamsal terim denenir. p > 0,05 yapı olmadığını kanıtlamaz; n küçük |
| 10a | Brütleştirme, asgari ücret | 33.030 TL brüt → 28.075,50 TL net, 12 ay | ≤ 0,01 TL |
| 10b | Brütleştirme, dilim geçişi | 50.000 TL brüt → yıllık ortalama 38.844,63 TL net | ≤ 0,01 TL; önce bordro programıyla teyit |
| 10c | Gidiş-dönüş | net → brüt → net; SGK tavanı üstü dahil | ≤ 0,01 TL |
| 11 | SGK veri alımı | Mardin özel sektör günlük kazanç × 30 | 30.074 TL ± 1 |
| 12 | Yön testi | Kira ya da endeks artınca maaş | Asla düşmez |
| 13 | İl eşleme | Her tabloda plaka kodu sayısı | 81 benzersiz il; eksikler açık listede |

**Test 1 doğruluk kanıtı değildir.** Model zaten bu eşitliğe zorlanır; yalnızca kod hatasını yakalar.

**Test 3 neden ikiye ayrıldı?** "Bölge değerini atama" BSGP'ye karşı sınanamaz: kendi etiketiyle karşılaştırılınca hatası tanım gereği sıfırdır, bölge dışarıda bırakılınca da değeri yoktur. 3a göstergenin bölgeler arası gücünü, 3b yöntemin bölge içi gücünü ölçer. İkisi birlikte bile kira dışı grupların il farkını kanıtlamaz.

### 6.2 Dış karşılaştırmalar (geçti/kaldı değil, fark açıklaması)

| Karşılaştırma | Beklenti |
|---|---|
| Türk-İş, Ankara, 4 kişi: **128.690,42 TL**; bekâr çalışan: **50.998,76 TL** (Kasım 2026) [H] [[kaynak]][turkis] | Aynı hane ve dönem için fark ±%25'i aşarsa kalem kalem açıklanır |
| TEPAV: İstanbul'un reel ücret sırası nominal sırasından çok düşük | SGK verisiyle aynı yön görülmeli |
| Anker İstanbul 2026 | Rakama erişilirse üç ilçe kapsamı dikkate alınarak kıyaslanır |
| Anker kentsel Türkiye (Haziran 2023: brüt 13.087 TL) [[PDF]][anker-2023] | Eski ve ulusal; yalnızca büyüklük mertebesi |

Türk-İş yoksulluk sınırı hanenin **toplam** harcamasıdır. Çalışan başına maaşla değil, sepet toplamıyla karşılaştırılmalıdır.

### 6.3 Duyarlılık raporu

Her sürümde şu değişikliklerin maaşa ve il sıralamasına (Spearman ρ) etkisi yayımlanır:

- çalışan sayısı: 1,0 / 1,5 / 2,0
- kiracı / ev sahibi
- konut büyüklüğü ±20 m²
- referans gelir dilimi: 1., 2., 3.
- kira esnekliği: 0,4 / 0,59 / 1,0
- göreli kalemlerin çapası: gıda / HBS TL düzeyi

**Neden gerekli:** 2026 Ç3'te 100 m² için yeni kiracı kirası İstanbul'da yaklaşık 47.523 TL, Ankara'da 25.407 TL, Ağrı'da 11.110 TL. Bunlar net asgari ücretin sırasıyla yaklaşık %169, %90 ve %40'ı. [H] Konut varsayımı sonucu kolayca domine eder.

### 6.4 Doğrulanamayan kısım

Kira dışı fiyatların **bölge içi** il farkını sınayacak resmi veri bulunamadı. Yalnızca üç tek illi bölge gerçek il gözlemi sağlıyor. Bu sınır kullanıcı arayüzünde de yazmalıdır.

---

## 7. Açık kaynak araç seti

| Araç | Dil | Rol | Not |
|---|---|---|---|
| [evds][evds] / [evdspy][evdspy] | Python | TCMB kira ve fiyat serileri | Ücretsiz EVDS anahtarı gerekir |
| [tuiksdmx][tuiksdmx] | R | TÜİK SDMX erişimi | TÜİK anahtarı gerekir |
| [pysdmx][pysdmx] / [sdmx1][sdmx1] | Python | Genel SDMX istemcisi | TÜİK için kimlik doğrulama eklenmeli |
| pandas, `xlrd` | Python | .xls okuma | `xlrd` ayrıca kurulmalı; `openpyxl` .xls okumaz |
| scikit-learn | Python | Ridge, elastic net, gruplu doğrulama | v1 temel modeller |
| [PyMC][pymc] | Python | Hiyerarşik Bayes, toplam kısıtı | v1, gerekirse |
| [PySAL][pysal] | Python | Komşuluk matrisi, Moran's I | Artık testi |
| [MAPIE][mapie] | Python | Konformal aralık | Az veride jackknife+ ya da CV+; eksik iller farklı yapıdaysa kapsama garantisi zayıflar |
| [pyfixest][pyfixest] | Python | Hedonik kira ve ürün-il regresyonu | v2 |
| [pricelevels][pricelevels] | R | CPD, GEKS, Geary-Khamis (`gkhamis()`) | v2; Python karşılığı bulunamadı |
| [emdi][emdi], [sae][sae] | R | Fay-Herriot | v2; il gözlemi ve varyansı şart |
| [svy-sae][svysae] | Python | Küçük alan tahmini | Çekirdek `svy` değil, ayrı paket |
| [LightGBM][lgbm] + [SHAP][shap] | Python | İlan düzeyinde kira modeli | v2 |
| [HDX sınırları][hdx] | Veri | Harita ve komşuluk | Ad yerine plaka koduyla eşleyin |

- Hazır bir açık kaynak yaşam ücreti hesaplayıcısı bulunamadı; bu katman projede yazılmalı.
- [tuik-mcp][tuikmcp] README'de MIT diyor ama LICENSE dosyası yok. Kod almadan önce teyit isteyin.

---

## 8. Aşamalı yol haritası

### MVP: resmi veriyle, en az modelle

**İşler**
1. BSGP, HBS, TCMB kira ve satış, SGK, konut mülkiyeti ve oda sayısı tablolarını indirip sürümlemek.
2. İl-plaka-İBBS anahtar tablosunu ve BSGP-HBS grup eşlemesini kurmak.
3. A yolunu uygulamak; Bingöl ve Şırnak'ta satış fiyatı regresyonu, kalan beş ilde bölge + gösterge tahmini kullanmak.
4. Üç hane tipi için sepet ve 2026 brütleştirmesini kodlamak. Enerji kalemi bu aşamada BSGP konut endeksine bağlı kaba bir tahmin olur ve öyle etiketlenir.
5. 1, 2, 4, 5, 10a-c, 11, 12 ve 13 numaralı testleri bağlamak.

**Çıktı:** 81 il × 3 hane tipi için net ve brüt tablo, kalem dökümü, duyarlılık raporu.
**Geçiş koşulu:** Bu testler yeşil; Türk-İş Ankara farkı kalem kalem açıklanmış.

### v1: belirsizlik ve deneysel dağıtım

**İşler**
1. İl bazında kira aralıkları (önce jackknife+, gerekirse hiyerarşik Bayes).
2. Isınma modeli: gün-derece, yakıt türü, gaz kademesi ve dağıtım bedeli. Toplu taşıma ve su kalemleri.
3. Sağlık, eğitim ve lokanta gruplarında deneysel dağıtım.
4. 2017→2024 taşıma testi.
5. SGK'nın il × faaliyet tablosuyla sektör karmasından arındırılmış ücret karşılaştırması.

**Çıktı:** Aralıklı il tahminleri, model kartı, "yaşam ücreti ÷ ortalama ücret" göstergesi.
**Geçiş koşulu:** 3a, 3b, 6 ve 7 numaralı testler geçiyor. Geçemeyen grupta bölge değeri kalır.

### v2: mikro veri ve ürün

**İşler**
1. İzinli ilan verisiyle hedonik kira, ardından Fay-Herriot.
2. Yeni kiracı kirasından mevcut kiraya geçiş modeli.
3. İzin alınırsa market sepetinin düzenli fiyatlanması.
4. Etkileşimli hane hesaplayıcısı, çeyreklik güncelleme hattı.

**Çıktı:** Yöntem belgesi ve sürüm geçmişi olan, güncellenen uygulama.

### İlk yapılacaklar

- [ ] EVDS ve TÜİK API anahtarlarını almak
- [ ] Bölüm 10'daki ilk dört kararı vermek
- [ ] HBS'de izafi kiranın dahil olup olmadığını TÜİK metaverisinden ya da bilgi talebiyle öğrenmek
- [ ] Brütleştirmeyi bir bordro programıyla karşılaştırmak
- [ ] Anker Research Institute hesabıyla İstanbul 2026 rakamlarını denemek
- [ ] Market Fiyatı verisi için TÜBİTAK BİLGEM'e yazılı izin sormak
- [ ] 2027 asgari ücretini ve vergi tarifesini Resmî Gazete'den izlemek

---

## 9. Riskler, etik ve yasal konular

| Risk | Etki | Önlem |
|---|---|---|
| **Sonucun resmi sanılması** | İşveren ya da çalışan yanlış karar verir | Her ekranda "deneysel tahmin, resmi istatistik değildir" ibaresi; aralık ve yöntem bağlantısı |
| **Düşük ücreti gerekçelendirme** | "Ucuz ilde az öde" argümanı | Yaşam ücretini taban olarak sunmak; ucuz illerde büyük hane ve düşük istihdam etkisini göstermek |
| **Siyasi hassasiyet** | Bölgesel asgari ücret tartışmasında taraf sayılmak | Asgari ücret önerisi olmadığını belirtmek. Sendikalar bölgesel uygulamaya karşı ([haber][cumhuriyet]) |
| **Aşırı kesinlik** | 100 TL'lik farklar gerçek sanılır | Yuvarlama; aralıkları örtüşen illeri sıralamamak |
| **Yeni kiracı yanlılığı** | Mevcut kiracının gideri olduğundan yüksek çıkar | İki senaryo göstermek; değerlemeye dayalı olduğunu yazmak |
| **İl içi farkın gizlenmesi** | İl ortancası pahalı ve ucuz ilçeyi birlikte temsil eder | "İl ortancası" etiketi; v2'de ilçe düzeyi |
| **Veri revizyonu ve erişim kaybı** | Sonuç yeniden üretilemez | Ham dosya, indirme tarihi ve özet değeri saklamak |

**Yasal noktalar** (hukuki görüş değildir; ticari kullanımdan önce uzmana danışın)

- **Kazıma:** sahibinden.com otomatik isteklere 403 dönüyor, Endeksa robots.txt'i ilgili yolları kısıtlıyor. [[Endeksa]][endeksa] Engel aşmaya çalışmayın. Kullanım koşulları ve veri tabanı hakları ayrıca incelenmeli; emsal karar bulunamadı.
- **KVKK:** İlanlarda ad, telefon ve açık adres olabilir. Bu alanları hiç toplamayın; m², oda, ilçe ve fiyat yeterlidir.
- **Kullanıcı verisi:** Hesaplayıcıda girilen maaş ve hane bilgisini mümkünse cihazda işleyin, saklamayın.
- **MIT verisi:** 10'dan fazla konum için kazıma ve dışa aktarma yasak. Yalnızca yöntemi örnek alın. [[MIT SSS]][mit-faq]
- **TCMB/EVDS:** Kaynak göstererek kullanılabilir. [[koşullar]][evds-sart]

---

## 10. Kullanıcıya sorulacak ürün kararları

| # | Karar | Seçenekler | Önerilen varsayılan |
|---|---|---|---|
| 1 | **Hane tipi** | Bekâr / çift / 2 yetişkin + 2 çocuk / ilin ortalama hanesi | Üç sabit tip. İl ortalamasını ana ekrana koymayın; fiyat farkıyla hane farkını karıştırır |
| 2 | **Çalışan sayısı** | 1,0 / 1,5 / 2,0 / ile özgü | Bekârda 1,0; ailede 1,5; kullanıcı değiştirebilsin |
| 3 | **Yaşam standardı** | Temel geçim / insanca yaşam / orta gelir | İnsanca yaşam; 2. gelir dilimi sepeti |
| 4 | **Konut durumu** | Yeni kiracı / mevcut kiracı / ev sahibi | Yeni kiracı; ev sahibi ayrı senaryo. 2021'de hanelerin yalnızca %27,6'sı kiracıydı, bu yüzden iki senaryo yan yana gösterilmeli |
| 5 | **Net mi, brüt mü?** | Net / brüt / işveren maliyeti | Yıllık ortalama net ana değer, brüt yanında |
| 6 | **Hedef kitle** | Çalışan / işveren / araştırmacı | Çalışan; işveren seçilirse sektöre göre teşvikli prim de gerekir |
| 7 | **Güncelleme sıklığı** | Aylık / çeyreklik / yıllık | Çeyreklik (TCMB il kirasıyla uyumlu) + Ocak'ta mevzuat |
| 8 | **Ticari kullanım** | Evet / hayır | Baştan netleştirin; bazı lisansları dışarıda bırakır |
| 9 | **Sunum** | Tek rakam / aralık / 3-5 bant | Aralık ve orta değer |

**Önce 1-4 numaralı kararlar gerekli.** Formülün sonucunu bunlar belirler; diğerleri geliştirme sırasında da verilebilir.

---

## Denetim notları

**Düzeltilen hatalar**
- **Kira testi eşikleri çok gevşekti.** Eski %20 eşiğini yalnızca ulusal ortancayı atayan bir tahmin bile geçiyordu (hata %17,1). 4. testin eşiği %15'ten %6'ya, 5. testinki %20'den %11'e indi; gerekçe Bölüm 4.4'teki ölçüm.
- **3 numaralı test uygulanamazdı.** "Bölge değerini atama" bölge dışarıda bırakılınca tanımsız kalıyor. Test 3a ve 3b olarak yeniden kuruldu.
- **"HBS yalnızca pay verir" ifadesi eksikti.** Ulusal TL düzeyi var (64.104 TL). Türk-İş gıdasıyla göreli hesabın sepeti şişirdiği örnekle gösterildi.
- **Enerjide "ulusal tarifeler" varsayımı yanlıştı.** Doğalgazda il kademe limitleri ve şirkete göre değişen dağıtım bedeli var.
- **Oda sayısı tablosu belirsizlerden çıkarıldı.** Dosya açıldı; 81 il düzeyinde ve 2021 yılına ait.

**Eklenen eksikler**
- BSGP (12 grup) ile HBS (13 grup) sınıflama uyumsuzluğu ve eşleme tablosu.
- Isınma modelinin kaynaksız kalan iklim girdisi için MGM gün-derece verisi; istasyon düzeyinde olduğu uyarısıyla.
- 2026 işveren prim oranları, yıl içinde büyüyen vergi istisnası, çalışan başına ayrı brütleştirme ve eşdeğer maaşın net üzerinden hesaplanması.
- Kirada bölge içi dağıtım denemesi (Bölüm 4.5). Genel göstergelerin büyük hataları azaltmadığını gösterdiği için B yolu "deneysel" düzeye indirildi, değişken sayısı 1-3'e çekildi.
- 0,59 eğiminin standart hatası ve bölgeler arası eğimin bölge içine taşınmasının sınanamadığı uyarısı.
- Dosyadaki tekrar eden ve il büyüklüğünü ölçen sütunlar, TCMB serilerindeki farklı il kodları, izafi kira belirsizliği, il içi fark riski.
- TÜİK sosyoekonomik seviye verisi, yalnızca karşılaştırma için.

**Bu denetimde yeniden doğrulananlar:** BSGP genel ve grup değerleri, TCMB kira ve satış kapsamı, 0,96 korelasyon ve 0,59 eğim, İstanbul HBS payları, 2026 vergi ve SGK parametreleri, 50.000 TL brüt örneği, Türk-İş Kasım 2026 rakamları. TCMB verisi önceki turda indirilen JSON dosyasından okundu.

**Yeniden denetlenmeyenler:** Yalnızca [D] taşıyan maddeler önceki turun doğrulamasına dayanıyor (TEPAV, SGK %40,5, ILO, MIT, Anker, Moretti ve benzerleri). Uluslararası örnekler, yazılım paketleri ve lisans bilgileri de bu turda tekrar açılmadı. Doğalgaz, kira sınırı, sosyoekonomik seviye ve 64.104 TL bilgileri haber ya da ikincil kaynaktan; resmi belgeyle teyit edilmeli.

---

[bsgp-genel]: https://veriportali.tuik.gov.tr/api/tr/data/statistical-table/e681d67d-99b1-42ba-a8be-715f1db86f77/download
[bsgp-grup]: https://veriportali.tuik.gov.tr/api/tr/data/statistical-table/978150e2-d4b8-4868-bf88-6ed78e7e7249/download
[bsgp-sgp]: https://veriportali.tuik.gov.tr/api/tr/data/statistical-table/19f2319f-f829-42ff-96c6-48614f340a46/download
[tcmb-kira]: https://evds3.tcmb.gov.tr/charts/portlet/Njk5NDEzNTFjNjAxMWY0MDU2MDdmZjJm/tr
[tcmb-satis]: https://evds3.tcmb.gov.tr/charts/portlet/Njk3OWZjOTJjYmJhMzQwMGNjZmMzNGRh/tr
[tcmb-blog]: https://www.tcmb.gov.tr/wps/wcm/connect/blog/tr/main%2Bmenu/analizler/kiralar%2Bicin%2Byeni%2Bbir%2Bgosterge%2Byeni%2Bkiraci%2Bkira%2Bendeksi
[evds-sart]: https://evds3.tcmb.gov.tr/igmevdsms-dis/documents/showDocument?docId=18
[hbs-bolge]: https://veriportali.tuik.gov.tr/api/tr/data/statistical-table/7b3090bd-2c48-4a2f-a0fd-6518e09e83bd/download
[hbs-dilim]: https://veriportali.tuik.gov.tr/api/tr/data/statistical-table/7a42c7ae-8b14-4dbc-bf71-33bbf1233420/download
[hbs-tl]: https://www.alomaliye.com/2026/08/07/rakamlarla-turkiye-2025/
[sgk-zip]: https://www.sgk.gov.tr/download/downloadfile?f=cebae149-a5ac-41ba-8a5a-cbaf2af17dcb.zip&d=b449b3c3-1c9f-4c33-bc21-d317d29e97a4
[sgk-arsiv]: https://www.sgk.gov.tr/Istatistik/Yillik/fcd5e59b-6af9-4d90-a451-ee7500eb1cb4/
[sgk-prim]: https://www.alomaliye.com/2025/12/21/2025-2026-isveren-tesvik-ve-sgk-prim-oranlari-karsilastirma-tablosu/
[mulkiyet]: https://veriportali.tuik.gov.tr/api/tr/data/statistical-table/481df5ef-d9e6-4aa1-8f00-7da0476e33d1/download
[yakit]: https://veriportali.tuik.gov.tr/api/tr/data/statistical-table/5b0f19b0-7467-4e63-bdd7-57a1d83a23ee/download
[oda]: https://veriportali.tuik.gov.tr/api/tr/data/statistical-table/67971707-6746-49a0-9c6b-e93993196060/download
[mgm]: https://www.mgm.gov.tr/veridegerlendirme/gun-derece.aspx
[gyka]: https://veriportali.tuik.gov.tr/api/tr/data/statistical-table/bdc69e5b-df95-4910-af06-cf4f57eeff09/download
[yoksulluk]: https://veriportali.tuik.gov.tr/api/tr/data/statistical-table/09b651c6-9ee8-4687-b20d-c844b5e0d9e0/download
[tufe-metod]: https://veriportali.tuik.gov.tr/api/tr/data/report/6a21735a-66ef-4526-aaa4-a37428ec5acc/download
[tuik-sdmx]: https://veriportali.tuik.gov.tr/tr/sdmx-web-service-documentation
[medas]: http://biruni.tuik.gov.tr/medas/?kn=84&locale=tr
[turkis]: https://www.bloomberght.com/turk-is-yoksulluk-siniri-128-bin-690-tlye-yukseldi-3796049
[tepav]: https://www.tepav.org.tr/upload/files/1702442244-2.Turkiye___nin_ucret_sorunu_Bolgesel_gecinme_maliyeti_farklarini_ne_yapalim.pdf
[haber24]: https://www.24saatgazetesi.com/istanbulun-1000-tlsi-sirnakta-1231-tl-tuik-turkiyenin-ekonomik-ucurum-haritasini-yayinladi
[t24]: https://t24.com.tr/haber/prof-dr-kamil-yilmaz-yazdi-enflasyon-verileri-ve-tuik-in-guvenilirligi,1148601
[akaryakit]: https://huggingface.co/datasets/guncelakaryakitfiyatlari/turkey-fuel-prices-epdk
[hdx]: https://data.humdata.org/dataset/cod-ab-tur
[marketfiyati]: https://marketfiyati.org.tr/
[emlakjet]: https://github.com/vinnipukh/08_Communication/tree/main/InflationItems/Datas/04_Housing/Emlakjet
[reidin]: https://reidin.com/wp-content/uploads/2026/05/REIDIN-EMLAK-ENDEKS_202604.pdf
[endeksa]: https://www.endeksa.com/robots.txt
[rwi]: https://data.humdata.org/dataset/relative-wealth-index
[ses]: https://www.cnnturk.com/ekonomi/turkiyede-sosyoekonomik-seviyesi-en-yuksek-il-ve-ilce-belli-oldu-2324805
[ari]: https://www.ankerresearchinstitute.org/turkiye-home
[anker-not]: https://static1.squarespace.com/static/63e128dff6c16159094155ea/t/69398ffd72a25e5b0ce5f971/1765380093733/Anker+Reference+Value+_Methodological+Note+-Updated+December+2025.pdf
[anker-2023]: https://www.globallivingwage.org/wp-content/uploads/2023/07/Update-report_-Turkiye_Urban_2023_JUNE.pdf
[wi]: https://wageindicator.org/media/documents/Living_Wages_Living_Income_Living_Tariff__Worldwide_-_Update_May_2026.pdf
[ilo]: https://www.ilo.org/publications/methodology-estimate-needs-workers-and-their-families-purpose-wage-setting
[mit-doc]: https://livingwage.mit.edu/resources/living_wage_technical_documentation.pdf
[mit-faq]: https://livingwage.mit.edu/pages/faqs
[csgb]: https://www.csgb.gov.tr/adsp/haberler/23122025/
[ey-asgari]: https://www.ey.com/tr_tr/insights/tax/2026-asgari-ucret
[ey-sirk]: https://www.ey.com/tr_tr/services/tax/sosyal-guvenlikte-gundem/sirkuler/2026/sirkuler-no-1
[asgari-2027]: https://www.bloomberght.com/asgari-ucrette-3-toplanti-tarihi-belli-oldu-3797870
[yeniden-deger]: https://www.alomaliye.com/2026/11/24/2026-yili-yeniden-degerleme-orani/
[kira-sinir]: https://paratic.com/aralik-2026-kira-artis-orani-belli-oldu-yuzde-31-13/
[epdk]: https://bildirim.epdk.gov.tr/bildirim-portal/faces/pages/tarife/petrol/yonetim/bultenSorgula.xhtml
[botas]: https://www.bloomberght.com/dogalgazda-konut-tuketicileri-icin-il-bazli-kademeli-tuketim-limitleri-belirlendi-3773790
[gaz-kademe]: https://www.alomaliye.com/2026/11/04/konutlarda-tuketilen-dogal-gaz-bedellerinde-kademelendirme/
[gaz-dagitim]: https://www.evrensel.net/haber/5969634/istanbul-da-19-antalya-da-49-kat-fark-var
[ipa]: https://ipa.istanbul/?p=9891
[su]: https://www.yeniasir.com.tr/izmir/2026/11/26/izmirde-su-faturalarinda-yuzde-70e-varan-indirim-sevinci
[eurostat-ses]: https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/earn_ses18_rann?format=JSON&lang=EN
[secretcv]: https://www.secretcv.com/pozisyon-rehberi/sekreter/maas
[cumhuriyet]: https://www.cumhuriyet.com.tr/ekonomi/bolgesel-asgari-ucret-tartismasi-yeniden-isitiliyor-sendikalara-gore-amac-zamdan-kacmak-2524069
[bea]: https://www.bea.gov/sites/default/files/methodologies/Methodology-for-Regional-Price-Parities_0.pdf
[istat]: https://www.istat.it/wp-content/uploads/2026/12/Risultati-e-nota-metodologica.pdf
[iw]: https://www.iwkoeln.de/fileadmin/user_upload/Studien/Gutachten/PDF/2023/Gutachten_Regionaler_Preisindex_2023.pdf
[polonya]: https://ideas.repec.org/a/taf/specan/v14y2019i1p88-105.html
[oecd]: https://www.oecd.org/content/dam/oecd/en/publications/reports/2019/12/subnational-purchasing-power-of-parity-in-oecd-countries_f72bd17d/3d8f5f51-en.pdf
[moretti]: https://eml.berkeley.edu/~moretti/inequality.pdf
[evds]: https://github.com/fatihmete/evds
[evdspy]: https://pypi.org/project/evdspy/
[tuiksdmx]: https://github.com/MFatihTuzen/tuiksdmx
[tuikmcp]: https://github.com/orhoncan/tuik-mcp
[pysdmx]: https://pypi.org/project/pysdmx/
[sdmx1]: https://github.com/khaeru/sdmx
[pymc]: https://github.com/pymc-devs/pymc
[pysal]: https://github.com/pysal/pysal
[mapie]: https://github.com/scikit-learn-contrib/MAPIE
[pyfixest]: https://pypi.org/project/pyfixest/
[pricelevels]: https://cran.r-project.org/web/packages/pricelevels/refman/pricelevels.html
[emdi]: https://cran.r-project.org/web/packages/emdi/index.html
[sae]: https://cran.r-project.org/web/packages/sae/index.html
[svysae]: https://pypi.org/project/svy-sae/
[lgbm]: https://github.com/lightgbm-org/LightGBM
[shap]: https://github.com/shap/shap