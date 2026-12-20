# Dış çıktılarla karşılaştırma

Bu belge `python -m gecim81.karsilastir` ile üretilir (yeniden üretilebilir; elle düzenlemeyin). Karşılaştırılan dış değerlerin hiçbiri hesaba girmez; kaynakları `config/karsilastirma.yaml` ve `docs/ARASTIRMA.md` içindedir. Sayılar ham (yuvarlanmamış) değerlerden hesaplanır; sunumda tutarlar 10 TL'ye yuvarlıdır.

Bu bir geçti/kaldı sınavı değildir: dış değerlerin her biri farklı bir şeyi ölçer (hane, kapsam, dönem). Amaç, farkın büyüklüğünü ve yönünü sayıyla görmek, sapmayı da nedeniyle açıklamaktır.

## 1. Türk-İş: bekâr çalışanın aylık yaşama maliyeti (Ankara, Kasım 2026)

Kaynak: Türk-İş açlık ve yoksulluk sınırı, Kasım 2026 (docs/ARASTIRMA.md 6.2; https://www.bloomberght.com/turk-is-yoksulluk-siniri-128-bin-690-tlye-yukseldi-3796049).

| Ölçüt | Değer |
|---|---|
| Türk-İş bekâr çalışan aylık yaşama maliyeti | 50.998,76 TL |
| Bizim Ankara net maaşı (x1,05 dahil) | 34.323 TL |
| Oran (bizim / Türk-İş) | 0,673 |
| Fark | -16.676 TL (-32,7%) |
| Oran, beklenmedik gider payı öncesi ara toplamla | 0,641 |
| Eşik | ±%25 |
| Eşik içinde mi | HAYIR (sonuç dışarıdan doğrulanmadı) |

Bizim Ankara kalemleri (TL/ay, ham):

| Kalem | Tutar | Ara toplam içindeki payı |
|---|---:|---:|
| kira | 13.974 | %42,7 |
| gıda | 7.406 | %22,7 |
| elektrik-doğalgaz-su | 1.825 | %5,6 |
| ulaşım | 3.762 | %11,5 |
| giyim | 1.412 | %4,3 |
| ev eşyası ve bakım | 1.494 | %4,6 |
| sağlık | 669 | %2,0 |
| iletişim | 1.043 | %3,2 |
| sosyal ve kültür | 347 | %1,1 |
| kişisel bakım ve çeşitli | 759 | %2,3 |
| eğitim | 0 | %0,0 |
| aidat | 0 | %0,0 |

Gıda karşılaştırması (kaba): Türk-İş 4 kişilik mutfak tutarı 39.507,96 TL, kişi başına 9.877 TL. Bizim tek kişilik gıdamız 7.406 TL; oran 0,750. (Türk-İş yaş ve cinsiyete göre ağırlık kullanır; basit bölme kabadır.)

**Sonuç:** oran 0,673; fark ±%25 eşiğinin DIŞINDA (bizim değer düşük). Önceden konan ölçüt sağlanmadığından Ankara sonucu **dışarıdan doğrulanmadı**; eşik gevşetilmedi (`tests/test_hesapla.py::test_turkis_esik_yuzde25_disaridan_dogrulanmadi`, xfail strict). Olası nedenler:

- Türk-İş'in bekâr çalışan tutarının kalem dökümü elimizdeki kaynakta (docs/ARASTIRMA.md) yok. Bu yüzden kalem karşılaştırması yalnızca gıda için (4 kişilik mutfak tutarı / 4, kaba) yapılabildi; diğer nedenler yöntem farkından çıkarılan olasılıklardır, ölçülmüş değil.
- Kapsam: bizim sepette lokanta-kafe yok (config lokanta dahil:false), eğitim 0 ve aidat 0; Türk-İş sepeti bunları barındırabilir. Bizde eğitim 0 TL, aidat 0 TL.
- Normatif ve asgari tutum: gıda TÜBER 2.200 kcal örüntüsüyle, kira 50 m2 TCMB ortanca birim kirayla hesaplanır; Türk-İş'in sepeti fiili tüketim alışkanlığını yansıtır ve daha geniştir.
- Kira: TCMB birim kira göstergesi (50 m2 ile çarpılır) yeni kiracının güncel ilan fiyatından düşük kalıyor olabilir (varsayım, bu çalışmada ölçülmedi); Ankara için bizim kira_m2 254,1 TL/m2.
- Dönem: Türk-İş değeri Kasım 2026; bizim enerji fiyatları Kasım 2026 TÜFE tablosundan, gıda fiyatları çekim tarihli market verisinden, BSGP deseni 2024'ten gelir.

## 2. TÜİK BSGP genel fiyat düzeyi (26 İBBS-2 bölgesi)

Bizim bölge net maaş endeksi: bölgedeki illerin net maaşlarının nüfus ağırlıklı ortalaması, Türkiye nüfus ağırlıklı ortalamasına bölünür (TR=100). Nüfus: kullanıcı göstergelerindeki 'Nüfus (yardımcı)'. BSGP: 2024 saha ölçümü 'Genel' fiyat düzeyi endeksi (TR=100).

**Bağımsızlık uyarısı:** Bu karşılaştırma kısmen bağımsız DEĞİLDİR. Kira dışı kalemlerin çoğu (gıda ve 7 göreli kalem) BSGP grup endeksleriyle ölçeklenir (config/sepet.yaml); yani kira dışı kısım BSGP'yi kendi içinde taşır. Bağımsız olan tek parça kiradır (TCMB, BSGP kullanılmaz). Bu yüzden korelasyon üç ayrı bileşenle verilir.

| Bileşen | n | Spearman rho | p | Pearson r (log) | p |
|---|---:|---:|---:|---:|---:|
| Net maaş (tüm sepet x1,05) | 26 | 0,971 | 2.4e-16 | 0,943 | 5.6e-13 |
| Yalnız kira dışı kalemler | 26 | 0,859 | 1.9e-08 | 0,869 | 8.8e-09 |
| Yalnız kira bileşeni (BSGP Genel ile) | 26 | 0,961 | 6.6e-15 | 0,946 | 3.2e-13 |
| Yalnız kira bileşeni (BSGP Konut ile) | 26 | 0,954 | 5.3e-14 | 0,944 | 4.6e-13 |
| Yalnız BSGP ile ölçeklenen kalemler (gıda + göreli; neredeyse döngüsel) | 26 | 0,928 | 8.6e-12 | 0,930 | 6.8e-12 |

Ek: net endeksi ile kira endeksi arasında Spearman rho 0,988, Pearson r (log) 0,993 (kira, net maaş farkının ne kadarını taşıyor).

Yorum: Bağımsız olan kira bileşeninin BSGP Genel ile uyumu, hesabın fiyat düzeyi sıralamasını dışarıdan doğrulayan asıl bilgidir. Net maaş ve kira dışı bileşenin yüksek korelasyonu kısmen tanım gereğidir; tek başına kanıt sayılmaz. BSGP 2025 değerleri yeni ölçüm değil, 2024 çalışmasının TÜFE ile ileri çekilmesidir; desen aynıdır.

Bölge tablosu (endeksler TR=100):

| İBBS-2 | Nüfus | Net endeksi | Kira endeksi | Kira dışı endeksi | BSGP Genel | BSGP Konut |
|---|---:|---:|---:|---:|---:|---:|
| TR10 | 15.754.053 | 138,8 | 185,4 | 103,8 | 112,6 | 147,3 |
| TR21 | 2.010.474 | 97,8 | 91,5 | 102,7 | 104,2 | 104,8 |
| TR22 | 1.858.493 | 101,1 | 97,9 | 103,5 | 108,0 | 120,9 |
| TR31 | 4.504.185 | 107,4 | 115,3 | 101,4 | 110,1 | 143,9 |
| TR32 | 3.332.629 | 106,1 | 111,9 | 101,8 | 106,3 | 122,7 |
| TR33 | 3.174.447 | 88,0 | 74,9 | 97,9 | 97,4 | 94,4 |
| TR41 | 4.419.962 | 94,4 | 85,2 | 101,4 | 102,5 | 105,0 |
| TR42 | 4.339.294 | 97,2 | 91,2 | 101,7 | 102,6 | 100,2 |
| TR51 | 5.910.320 | 99,5 | 99,1 | 99,9 | 104,4 | 121,6 |
| TR52 | 2.605.764 | 86,9 | 73,1 | 97,2 | 97,5 | 96,8 |
| TR61 | 3.500.206 | 101,2 | 101,5 | 101,0 | 104,4 | 112,2 |
| TR62 | 4.240.037 | 91,0 | 81,7 | 97,9 | 102,3 | 111,9 |
| TR63 | 3.287.932 | 80,7 | 59,8 | 96,4 | 96,6 | 92,9 |
| TR71 | 1.661.385 | 80,8 | 60,2 | 96,3 | 93,8 | 83,1 |
| TR72 | 2.503.600 | 80,9 | 58,3 | 97,9 | 96,0 | 86,1 |
| TR81 | 1.041.480 | 93,2 | 83,4 | 100,5 | 100,8 | 97,7 |
| TR82 | 806.331 | 86,3 | 69,9 | 98,7 | 97,3 | 88,5 |
| TR83 | 2.868.376 | 87,8 | 72,5 | 99,4 | 99,0 | 91,9 |
| TR90 | 2.699.769 | 88,6 | 71,3 | 101,5 | 101,8 | 96,4 |
| TRA1 | 1.059.338 | 83,3 | 61,2 | 100,0 | 97,1 | 84,8 |
| TRA2 | 1.055.943 | 77,9 | 51,3 | 97,9 | 92,8 | 73,8 |
| TRB1 | 1.728.914 | 80,7 | 57,6 | 98,0 | 95,6 | 83,5 |
| TRB2 | 2.141.244 | 81,0 | 58,8 | 97,7 | 94,0 | 78,3 |
| TRC1 | 2.997.599 | 83,5 | 66,6 | 96,3 | 96,6 | 94,8 |
| TRC2 | 4.118.156 | 83,7 | 68,3 | 95,3 | 94,8 | 89,4 |
| TRC3 | 2.472.237 | 76,3 | 52,5 | 94,2 | 91,5 | 77,2 |

## 3. Net asgari ücret

Net asgari ücret (2026, config/vergi_2026.yaml): 28.075,50 TL. Hesaba girmez.

- Gereken net maaşın asgari ücretin ÜSTÜNDE olduğu il sayısı: **59 / 81**.
- Kira aralığının alt ucuyla 46, üst ucuyla 79 il.
- Medyan il: asgari ücretin 1,054 katı.
- En düşük: Mardin 25.202 TL; en yüksek: İstanbul 47.864 TL.
- Asgari ücretin altında ya da eşit kalan iller (22): Adıyaman, Ağrı, Bitlis, Elazığ, Hakkari, Kars, Kayseri, Kırşehir, Malatya, Kahramanmaraş, Mardin, Muş, Siirt, Şanlıurfa, Yozgat, Aksaray, Kırıkkale, Batman, Şırnak, Iğdır, Kilis, Osmaniye.

Yorum: Yaşamaya yetecek asgari net tutar asgari ücretin üstündeyse, tek başına asgari ücretle bu sepetin karşılanamadığı anlamına gelir; bu bir ürün sonucudur, hata göstergesi değildir. Yine de çok büyük ya da çok küçük oranlar sepet kapsamını (lokanta, eğitim, aidat dahil değil) gözden geçirmeyi gerektirir.

## 4. SGK 2025 özel sektör ortalama günlük kazanç x 30

SGK Yıllığı 2025 Tablo 1.17: il bazında özel sektör prime esas ortalama günlük kazanç (brüt, TL) x 30 = aylık brüt. Bizim brüt aylık maaşla oranlanır (oran > 1: bizim hesapladığımız brüt, ildeki ortalama özel sektör kazancının üstünde).

**Yıl farkı:** SGK değerleri 2025 yılı kazançlarıdır; bizim sepetimiz Kasım 2026 fiyatlarıyla, brüt maaşlar 2026 vergi-SGK kurallarıyla hesaplanır. 2025'ten 2026'ya nominal ücret artışı uygulanmamıştır; ham oran bu yüzden yukarı yanlıdır (2026 ortalama kazancı SGK'nın 2025 değerinden yüksek olacaktır). SGK değeri ayrıca prime esas kazanç tavanı ve taban yığılmasından etkilenir, medyan değil ortalamadır, işyeri iline göredir (ARASTIRMA.md).

| Ölçüt | Değer |
|---|---:|
| İl sayısı | 81 |
| Oran medyanı | 0,892 |
| Oran en düşük / en yüksek | 0,636 / 1,264 |
| Oranın 1'i aştığı il sayısı | 20 |
| Spearman rho (bizim brüt, SGK özel) | 0,528 (p 4.1e-07) |
| Pearson r (log) | 0,567 (p 3.4e-08) |

En büyük açıklar (bizim brüt SGK ortalamasından en çok yüksek olan 10 il):

| İl | Bizim brüt | SGK özel x 30 | Oran | Özel sektör sigortalısı |
|---|---:|---:|---:|---:|
| Muğla | 55.531 | 43.923 | 1,264 | 211.860 |
| Sinop | 37.390 | 32.557 | 1,148 | 24.260 |
| Tunceli | 36.849 | 33.006 | 1,116 | 6.523 |
| Ordu | 37.861 | 33.929 | 1,116 | 88.555 |
| Edirne | 41.707 | 37.910 | 1,100 | 57.281 |
| Aydın | 43.432 | 39.588 | 1,097 | 160.828 |
| Van | 35.034 | 32.408 | 1,081 | 81.623 |
| İstanbul | 64.716 | 59.868 | 1,081 | 4.165.506 |
| Bartın | 40.879 | 38.013 | 1,075 | 27.431 |
| Tokat | 35.634 | 33.238 | 1,072 | 57.321 |

En küçük oranlı 5 il (SGK ortalaması bizim brütümüze en yakın ya da üstünde):

| İl | Bizim brüt | SGK özel x 30 | Oran | Özel sektör sigortalısı |
|---|---:|---:|---:|---:|
| Çankırı | 34.300 | 53.927 | 0,636 | 27.201 |
| Kırşehir | 31.420 | 48.557 | 0,647 | 23.358 |
| Kocaeli | 43.013 | 65.982 | 0,652 | 557.481 |
| Kırıkkale | 32.873 | 49.776 | 0,660 | 33.387 |
| Bilecik | 36.635 | 53.331 | 0,687 | 44.242 |

## 5. TÜİK GYKA bölgesel yoksulluk sınırı (yalnızca bağlam)

Ham dosya (`data/ham/tuik_gyka_bolge.xls`) bu projede yok; TÜİK veri portalı bağlantısı (docs/ARASTIRMA.md) otomatik istekte HTTP 403 verdi. Bu yüzden sayısal karşılaştırma yapılmadı. Yöntem farkı: GYKA yoksulluk sınırı eşdeğer fert medyan gelirinin %50'sidir (göreli yoksulluk, gelir tabanlı, hane ölçeği düzeltmeli); bizim sayı ise tek kişinin normatif tüketim sepetinin maliyetidir (mutlak, fiyat tabanlı). İkisi aynı şeyi ölçmez; bölgesel sıralama dışında sayısal karşılaştırılmaz.

## 6. Duyarlılık: varsayımlar değişirse net maaş ne kadar oynar?

Her senaryo sepet hattını yeniden çalıştırır (`gecim81/duyarlilik.py`; çıktı `cikti/duyarlilik.csv`). Net, x1,05 dahil aylık tutardır. 'Ulusal ortanca' 81 ilin net maaşlarının ortancasıdır (nüfus ağırlıksız). Senaryolar hesaba girmez; yalnızca sonucun ne kadar oynayabileceğini gösterir. Son sütun, Ankara netinin Türk-İş tutarına (50.998,76 TL) oranıdır: bu oranın 1 ± 0,25 içine girip girmediğine bakılır.

| Senaryo | Ankara net | Fark | Ulusal ortanca net | Fark | Ankara / Türk-İş |
|---|---:|---:|---:|---:|---:|
| Taban | 34.323 |  | 29.599 |  | 0,673 |
| Kira -%10 (kira_m2 x 0,9) | 32.856 | -1.467 TL (-%4,3) | 28.634 | -964 TL (-%3,3) | 0,644 |
| Kira +%10 (kira_m2 x 1,1) | 35.790 | 1.467 TL (+%4,3) | 30.600 | 1.001 TL (+%3,4) | 0,702 |
| Gıda fiyatları -%10 (göreli kalemler gıdaya çapalı, onlar da oynar) | 32.549 | -1.773 TL (-%5,2) | 27.837 | -1.762 TL (-%6,0) | 0,638 |
| Gıda fiyatları +%10 (göreli kalemler gıdaya çapalı, onlar da oynar) | 36.096 | 1.773 TL (+%5,2) | 31.417 | 1.818 TL (+%6,1) | 0,708 |
| Yalnız gıda kalemi -%10 (göreli kalemler taban değerinde) | 33.545 | -778 TL (-%2,3) | 28.790 | -809 TL (-%2,7) | 0,658 |
| Yalnız gıda kalemi +%10 (göreli kalemler taban değerinde) | 35.100 | 778 TL (+%2,3) | 30.420 | 821 TL (+%2,8) | 0,688 |
| Ulaşım/gıda oranı 0,383 (taban 0,494) | 33.436 | -887 TL (-%2,6) | 28.692 | -907 TL (-%3,1) | 0,656 |
| Gıda: 30 kalemin hepsi kendi P25 fiyatında | 31.215 | -3.108 TL (-%9,1) | 26.483 | -3.116 TL (-%10,5) | 0,612 |
| Gıda: 30 kalemin hepsi kendi P75 fiyatında | 37.632 | 3.309 TL (+%9,6) | 32.991 | 3.392 TL (+%11,5) | 0,738 |

En yüksek Ankara neti (Gıda: 30 kalemin hepsi kendi P75 fiyatında): 37.632 TL, Türk-İş oranı 0,738; tek bir senaryo bile ±%25 eşiğine ulaştırmaz: Türk-İş farkı bu varsayımlardan biriyle kapanmıyor.

Notlar: (1) Gıda senaryosunda göreli kalemler (giyim, ulaşım, sağlık, ...) gıda TL'sine çapalı olduğu için onlar da oynar; 'yalnız gıda kalemi' satırları yalnızca mutfak payını oynatır. (2) Gıda P25/P75 senaryosu 30 kalemin hepsini aynı anda kendi çeyrek değerine çeker; uç bir durumdur. (3) Ulaşım oranı 0,383, config'teki 1. ve 2. %20 gelir dilimi ortalamasıdır (taban 0,494 = 2. %20, 2023-25).

### 6.1 Kira modeli seçimi (satış fiyatı olmayan model-tahminli iller)

Seçim kuralı bu illerde AutoGluon AG2'yi seçti, ama AG2'nin B3'e (ridge) üstünlüğü il-dışarıda ortanca hatada yalnız 0,11 puandır (%9,77 / %9,88); p90'daki üstünlük 3 puandır (docs/KIRA_DENEYI.md bölüm 5). AG2 süre sınırlı olduğundan tam tekrarlanabilir değildir (iki ek tekrarda üstünlük korundu: ortancada 0,45 ve 0,57 puan; bölüm 5 tekrarlanabilirlik ölçümü). Aynı illerin kirası B3 ile de tahmin edilip sepet hattı yeniden çalıştırıldığında net şu kadar oynar (hesaba girmez; ham tablo `cikti/kira_modeli_etkisi.csv`):

| İl | Seçilen model | Kira TL/m² (seçilen) | Kira TL/m² (B3) | Net (seçilen) | Net (B3) | Fark (B3 - seçilen) | Net %90 aralığı |
|---|---|---:|---:|---:|---:|---:|---:|
| Gümüşhane | AG2_satis_yok | 164,5 | 155,4 | 29.669 | 29.140 | -529 TL | 27.235 - 32.942 |
| Hakkari | AG2_satis_yok | 124,5 | 138,0 | 26.403 | 27.184 | 782 TL | 24.561 - 28.879 |
| Tunceli | AG2_satis_yok | 196,2 | 175,8 | 30.644 | 29.463 | -1.180 TL | 27.740 - 34.547 |
| Bayburt | AG2_satis_yok | 160,8 | 160,9 | 28.934 | 28.934 | 0 TL | 26.554 - 32.134 |
| Ardahan | AG2_satis_yok | 159,8 | 149,4 | 28.570 | 27.964 | -606 TL | 26.205 - 31.749 |

**Okuma:** model seçimi bu illerde neti en çok 1.180 TL oynatır (yaklaşık ±1.200 TL). Bu illerde tek bir net rakamı yerine `net_alt90` / `net_ust90` aralığı esas alınmalıdır; aralığın kendisi model seçiminden daha geniştir. Gözlenen 74 ilde bu belirsizlik yoktur (TCMB değeri aynen kullanılır).

### 6.2 Isınma ölçeklemesi (doğalgaz miktarı il HDD'sine bağlı)

Doğalgaz miktarı her ilde 48,1 m3 yerine `taban + ısınma_ulusal x f(HDD_il)` ile hesaplanır; yöntem, aday hataları ve sınırlar `docs/ISINMA_YONTEMI.md` içindedir. Yalnızca doğalgaz kalemi ve ondan türeyen toplamlar değişir (kira ve gıda aynı). Önceki çıktı `cikti/isinma_oncesi_maas.csv`, il il fark `cikti/isinma_etkisi.csv`.

| Aday | Birincil LOO MAPE (il, n=81) | İkincil LOO MAPE (bölge, n=7) |
|---|---:|---:|
| A0 (sabit_ulusal) | %12,52 | %8,80 |
| A1 (orantili_hdd) | %22,68 | %15,43 |
| A2 (us_hdd) | %9,24 | %7,49 |

Net maaş farkı (yeni - eski): ortalama 51 TL, en çok artan Ardahan (+346 TL), en çok azalan Mersin (-256 TL); net sırası değişen il sayısı 40/81.

### 6.3 Küçük daire kira primi (karar: UYGULANMADI, yalnızca duyarlılık)

Kira `50 m2 x TCMB birim kira` olarak hesaplanır; TCMB değeri tüm daire büyüklüklerinin ortancasıdır, küçük dairenin TL/m2 kirası daha yüksek olabilir. Kanıt, sonuçtan önce yazılan bir kurala göre değerlendirildi (`docs/KUCUK_DAIRE_KIRA.md`; karar tablosu `cikti/kucuk_daire_karar.csv`). Aşağıdaki senaryolar sepet hattını gerçekten yeniden çalıştırır; prim uygulanmadığı sürece hesaba GİRMEZ.

| Senaryo | Ankara kira | Ankara net | Ankara net farkı | Ortanca net (81 il) | Ortanca net farkı |
|---|---:|---:|---:|---:|---:|
| Prim yok (taban) | 12.704 | 32.989 | 0 TL (+%0,0) | 28.722 | 0 TL (+%0,0) |
| Ulusal prim 1,1 | 13.974 | 34.323 | 1.334 TL (+%4,0) | 29.599 | 877 TL (+%3,1) |
| Ulusal prim 1,2 | 15.244 | 35.657 | 2.668 TL (+%8,1) | 30.507 | 1.785 TL (+%6,2) |
| Ulusal prim 1,3 | 16.515 | 36.991 | 4.002 TL (+%12,1) | 31.397 | 2.674 TL (+%9,3) |
| Kaynağın kendi oranı (endeksa_ilan, 1,456) | 18.494 | 39.069 | 6.080 TL (+%18,4) | 32.776 | 4.054 TL (+%14,1) |
| Kaynağın kendi oranı (hbs_anket, 1,878) | 23.857 | 44.700 | 11.711 TL (+%35,5) | 36.785 | 8.063 TL (+%28,1) |

## 7. Hane (yetişkin 1 ya da 2, çocuk 0-4)

Hane hesabı `docs/HANE_YONTEMI.md` yöntemidir; çıktı `cikti/hane_81_il.csv`. Aşağıdaki dış ölçüler HESABA GİRMEZ: TÜİK eşdeğer fert (OECD-değiştirilmiş) ölçeği ve Türk-İş tutarları yalnızca burada okunur; onlara yaklaşmak için hiçbir ayar yapılmadı. Eşikler (±%25) ölçümden önce `docs/HANE_YONTEMI.md` bölüm 8'de yazıldı ve gevşetilmedi.

### 7.1 C1: hane/tek oranı ve eşdeğer ölçek (81 il ortancası)

Ölçek = 1 + 0,5 x (ikinci yetişkin) + 0,3 x çocuk. Oran = net(hane) / net(tek yetişkin), her il için, sonra 81 il ortancası. Ölçüt: ortanca oran / ölçek 1 ± 0,25 içinde. 'Bant dışı il', aynı oranın il düzeyinde bandın dışına çıktığı il sayısıdır (rapor).

| Hane | Ölçek | Ortanca oran | Oran / ölçek | Aralık (il) | Bant dışı il | Ölçüt |
|---|---:|---:|---:|---|---:|---|
| y1c1 | 1,3 | 1,452 | 1,117 | 1,042-1,143 | 0 | geçti |
| y1c2 | 1,6 | 1,831 | 1,145 | 1,003-1,194 | 0 | geçti |
| y1c3 | 1,9 | 2,292 | 1,206 | 1,047-1,261 | 5 | geçti |
| y1c4 | 2,2 | 2,662 | 1,210 | 1,015-1,277 | 6 | geçti |
| y2c0 | 1,5 | 1,562 | 1,041 | 0,913-1,087 | 0 | geçti |
| y2c1 | 1,8 | 2,003 | 1,113 | 0,954-1,169 | 0 | geçti |
| y2c2 | 2,1 | 2,377 | 1,132 | 0,935-1,200 | 0 | geçti |
| y2c3 | 2,4 | 2,834 | 1,181 | 0,977-1,251 | 1 | geçti |
| y2c4 | 2,7 | 3,202 | 1,186 | 0,959-1,264 | 4 | geçti |

C1: 9/9 hane tipinde ölçüt sağlandı. Oran / ölçek 1,041 ile 1,210 arasındadır; hepsi 1'in üstündedir, yani sepet eşdeğer ölçeğin varsaydığından biraz pahalı hane verir. Ortanca olarak ikinci yetişkin ekleyince net x1,562 (ölçek x1,5), ilk çocuk ekleyince x1,452 (ölçek x1,3) olur. Bileşim (kira, gıda, enerji kalemleri) `cikti/hane_81_il.csv` içindedir; nedeni ayrıca ölçülmedi.

### 7.2 C2-C4: Türk-İş (4 kişilik hane, Ankara; y2c2)

| Ölçü | Bizim | Dış | Oran | Ölçüt (±%25) |
|---|---:|---:|---:|---|
| C2: y2c2 / y1c0 oranı, Türk-İş 4 kişi yoksulluk / bekâr çalışan maliyeti | 2,220 | 2,523 | 0,880 | geçti |
| C3: Ankara y2c2 neti / Türk-İş 4 kişi yoksulluk sınırı (seviye) | 76.212 | 128.690,42 | 0,592 | GEÇMEDİ |
| C4: Ankara y2c2 gıdası / Türk-İş 4 kişi mutfak (yalnızca rapor) | 28.016 | 39.507,96 | 0,709 | rapor |

C2, 81 il ortancasıyla 0,942. C3 seviye karşılaştırmasıdır ve tek kişi karşılaştırmasıyla aynı yönde başarısız olması beklenir: tek kişi oranı 0,673, hane oranı 0,592. C3 ölçütü SAĞLANMIYOR; sonuç dışarıdan doğrulanmadı sayılır (kalıcı işaret: `tests/test_hane.py::test_c3_seviye_turkis_dort_kisi` xfail strict). Eşik gevşetilmedi, model eşiğe yaklaşmak için ayarlanmadı. Kapsam farkı tek kişidekiyle aynıdır: lokanta, eğitim ve aidat yok.

### 7.3 Hane varsayımlarının duyarlılığı (Ankara, hesaba girmez)

Her satır sepet hattını gerçekten yeniden çalıştırır (`python -m gecim81.hane --duyarlilik`; ham tablo `cikti/hane_duyarlilik.csv`). Fark, varsayılan hane modeline göredir. 'Eğitim' satırı yalnızca HBS ortalama oranıyla (hane gıdası x 0,0156 x PLI x 1,05) tahmindir; çocuklu hanenin gerçek eğitim payı bunun çok üstünde olabilir, ölçülemedi.

| Senaryo | y2c0 fark | y2c2 fark | y1c2 fark |
|---|---:|---:|---:|
| epsilon = 1,0 (doğrusal) | 1.931 TL (+%3,8) | 6.621 TL (+%8,7) | 4.191 TL (+%7,0) |
| epsilon = 0,35 | -522 TL (-%1,0) | -1.410 TL (-%1,9) | -986 TL (-%1,6) |
| çocuk 1600 kcal | - | -1.286 TL (-%1,7) | -1.286 TL (-%2,1) |
| ikinci yetişkin 1800 kcal | -1.206 TL (-%2,4) | -1.206 TL (-%1,6) | - |
| prim sönümsüz (her evde sepet.yaml primi) | 0 TL (+%0,0) | 262 TL (+%0,3) | 262 TL (+%0,4) |
| m2 mutlak resmi tip büyüklüğü (55; 68,85; 84,46) | 1.423 TL (+%2,8) | 2.669 TL (+%3,5) | 2.669 TL (+%4,5) |
| çocuklar 12-17 yaş (her çocuğa ayrı oda; TÜBER düzeyi aynı) | - | 3.640 TL (+%4,8) | 3.640 TL (+%6,1) |
| ikinci yetişkin ilişkisiz (ayrı oda) | 2.570 TL (+%5,0) | 3.640 TL (+%4,8) | 0 TL (+%0,0) |
| eğitim HBS oranıyla (0,0156 x gıda; hesaba girmez) | - | 581 TL (+%0,8) | 427 TL (+%0,7) |
| (taban) Ankara net | 51.143 TL | 76.212 TL | 59.891 TL |

## Yeniden üretme

```
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.hesapla
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.hane --duyarlilik
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.karsilastir
```
