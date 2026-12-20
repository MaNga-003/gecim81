# Dış çıktılarla karşılaştırma

Bu belge `python -m gecim81.karsilastir` ile üretilir (yeniden üretilebilir; elle düzenlemeyin). Karşılaştırılan dış değerlerin hiçbiri hesaba girmez; kaynakları `config/karsilastirma.yaml` ve `docs/ARASTIRMA.md` içindedir. Sayılar ham (yuvarlanmamış) değerlerden hesaplanır; sunumda tutarlar 10 TL'ye yuvarlıdır.

Bu bir geçti/kaldı sınavı değildir: dış değerlerin her biri farklı bir şeyi ölçer (hane, kapsam, dönem). Amaç, farkın büyüklüğünü ve yönünü sayıyla görmek, sapmayı da nedeniyle açıklamaktır.

## 1. Türk-İş: bekâr çalışanın aylık yaşama maliyeti (Ankara, Kasım 2026)

Kaynak: Türk-İş açlık ve yoksulluk sınırı, Kasım 2026 (docs/ARASTIRMA.md 6.2; https://www.bloomberght.com/turk-is-yoksulluk-siniri-128-bin-690-tlye-yukseldi-3796049).

| Ölçüt | Değer |
|---|---|
| Türk-İş bekâr çalışan aylık yaşama maliyeti | 50.998,76 TL |
| Bizim Ankara net maaşı (x1,05 dahil) | 32.989 TL |
| Oran (bizim / Türk-İş) | 0,647 |
| Fark | -18.010 TL (-35,3%) |
| Oran, beklenmedik gider payı öncesi ara toplamla | 0,616 |
| Eşik | ±%25 |
| Eşik içinde mi | HAYIR (sonuç dışarıdan doğrulanmadı) |

Bizim Ankara kalemleri (TL/ay, ham):

| Kalem | Tutar | Ara toplam içindeki payı |
|---|---:|---:|
| kira | 12.704 | %40,4 |
| gıda | 7.406 | %23,6 |
| elektrik-doğalgaz-su | 1.825 | %5,8 |
| ulaşım | 3.762 | %12,0 |
| giyim | 1.412 | %4,5 |
| ev eşyası ve bakım | 1.494 | %4,8 |
| sağlık | 669 | %2,1 |
| iletişim | 1.043 | %3,3 |
| sosyal ve kültür | 347 | %1,1 |
| kişisel bakım ve çeşitli | 759 | %2,4 |
| eğitim | 0 | %0,0 |
| aidat | 0 | %0,0 |

Gıda karşılaştırması (kaba): Türk-İş 4 kişilik mutfak tutarı 39.507,96 TL, kişi başına 9.877 TL. Bizim tek kişilik gıdamız 7.406 TL; oran 0,750. (Türk-İş yaş ve cinsiyete göre ağırlık kullanır; basit bölme kabadır.)

**Sonuç:** oran 0,647; fark ±%25 eşiğinin DIŞINDA (bizim değer düşük). Önceden konan ölçüt sağlanmadığından Ankara sonucu **dışarıdan doğrulanmadı**; eşik gevşetilmedi (`tests/test_hesapla.py::test_turkis_esik_yuzde25_disaridan_dogrulanmadi`, xfail strict). Olası nedenler:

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
| Net maaş (tüm sepet x1,05) | 26 | 0,973 | 7.5e-17 | 0,943 | 5.2e-13 |
| Yalnız kira dışı kalemler | 26 | 0,859 | 1.9e-08 | 0,869 | 8.8e-09 |
| Yalnız kira bileşeni (BSGP Genel ile) | 26 | 0,961 | 6.6e-15 | 0,946 | 3.2e-13 |
| Yalnız kira bileşeni (BSGP Konut ile) | 26 | 0,954 | 5.3e-14 | 0,944 | 4.6e-13 |
| Yalnız BSGP ile ölçeklenen kalemler (gıda + göreli; neredeyse döngüsel) | 26 | 0,928 | 8.6e-12 | 0,930 | 6.8e-12 |

Ek: net endeksi ile kira endeksi arasında Spearman rho 0,982, Pearson r (log) 0,993 (kira, net maaş farkının ne kadarını taşıyor).

Yorum: Bağımsız olan kira bileşeninin BSGP Genel ile uyumu, hesabın fiyat düzeyi sıralamasını dışarıdan doğrulayan asıl bilgidir. Net maaş ve kira dışı bileşenin yüksek korelasyonu kısmen tanım gereğidir; tek başına kanıt sayılmaz. BSGP 2025 değerleri yeni ölçüm değil, 2024 çalışmasının TÜFE ile ileri çekilmesidir; desen aynıdır.

Bölge tablosu (endeksler TR=100):

| İBBS-2 | Nüfus | Net endeksi | Kira endeksi | Kira dışı endeksi | BSGP Genel | BSGP Konut |
|---|---:|---:|---:|---:|---:|---:|
| TR10 | 15.754.053 | 136,9 | 185,4 | 103,8 | 112,6 | 147,3 |
| TR21 | 2.010.474 | 98,1 | 91,5 | 102,7 | 104,2 | 104,8 |
| TR22 | 1.858.493 | 101,2 | 97,9 | 103,5 | 108,0 | 120,9 |
| TR31 | 4.504.185 | 107,1 | 115,3 | 101,4 | 110,1 | 143,9 |
| TR32 | 3.332.629 | 105,9 | 111,9 | 101,8 | 106,3 | 122,7 |
| TR33 | 3.174.447 | 88,6 | 74,9 | 97,9 | 97,4 | 94,4 |
| TR41 | 4.419.962 | 94,8 | 85,2 | 101,4 | 102,5 | 105,0 |
| TR42 | 4.339.294 | 97,4 | 91,2 | 101,7 | 102,6 | 100,2 |
| TR51 | 5.910.320 | 99,6 | 99,1 | 99,9 | 104,4 | 121,6 |
| TR52 | 2.605.764 | 87,4 | 73,1 | 97,2 | 97,5 | 96,8 |
| TR61 | 3.500.206 | 101,2 | 101,5 | 101,0 | 104,4 | 112,2 |
| TR62 | 4.240.037 | 91,3 | 81,7 | 97,9 | 102,3 | 111,9 |
| TR63 | 3.287.932 | 81,6 | 59,8 | 96,4 | 96,6 | 92,9 |
| TR71 | 1.661.385 | 81,6 | 60,2 | 96,3 | 93,8 | 83,1 |
| TR72 | 2.503.600 | 81,8 | 58,3 | 97,9 | 96,0 | 86,1 |
| TR81 | 1.041.480 | 93,6 | 83,4 | 100,5 | 100,8 | 97,7 |
| TR82 | 806.331 | 87,0 | 69,9 | 98,7 | 97,3 | 88,5 |
| TR83 | 2.868.376 | 88,5 | 72,5 | 99,4 | 99,0 | 91,9 |
| TR90 | 2.699.769 | 89,3 | 71,3 | 101,5 | 101,8 | 96,4 |
| TRA1 | 1.059.338 | 84,2 | 61,2 | 100,0 | 97,1 | 84,8 |
| TRA2 | 1.055.943 | 79,0 | 51,3 | 97,9 | 92,8 | 73,8 |
| TRB1 | 1.728.914 | 81,6 | 57,6 | 98,0 | 95,6 | 83,5 |
| TRB2 | 2.141.244 | 81,9 | 58,8 | 97,7 | 94,0 | 78,3 |
| TRC1 | 2.997.599 | 84,2 | 66,6 | 96,3 | 96,6 | 94,8 |
| TRC2 | 4.118.156 | 84,3 | 68,3 | 95,3 | 94,8 | 89,4 |
| TRC3 | 2.472.237 | 77,3 | 52,5 | 94,2 | 91,5 | 77,2 |

## 3. Net asgari ücret

Net asgari ücret (2026, config/vergi_2026.yaml): 28.075,50 TL. Hesaba girmez.

- Gereken net maaşın asgari ücretin ÜSTÜNDE olduğu il sayısı: **50 / 81**.
- Kira aralığının alt ucuyla 46, üst ucuyla 51 il.
- Medyan il: asgari ücretin 1,023 katı.
- En düşük: Mardin 24.595 TL; en yüksek: İstanbul 45.369 TL.
- Asgari ücretin altında ya da eşit kalan iller (31): Adıyaman, Ağrı, Bitlis, Çankırı, Elazığ, Erzurum, Hakkari, Hatay, Kars, Kayseri, Kırşehir, Malatya, Kahramanmaraş, Mardin, Muş, Nevşehir, Niğde, Siirt, Sivas, Şanlıurfa, Uşak, Yozgat, Aksaray, Karaman, Kırıkkale, Batman, Şırnak, Ardahan, Iğdır, Kilis, Osmaniye.

Yorum: Yaşamaya yetecek asgari net tutar asgari ücretin üstündeyse, tek başına asgari ücretle bu sepetin karşılanamadığı anlamına gelir; bu bir ürün sonucudur, hata göstergesi değildir. Yine de çok büyük ya da çok küçük oranlar sepet kapsamını (lokanta, eğitim, aidat dahil değil) gözden geçirmeyi gerektirir.

## 4. SGK 2025 özel sektör ortalama günlük kazanç x 30

SGK Yıllığı 2025 Tablo 1.17: il bazında özel sektör prime esas ortalama günlük kazanç (brüt, TL) x 30 = aylık brüt. Bizim brüt aylık maaşla oranlanır (oran > 1: bizim hesapladığımız brüt, ildeki ortalama özel sektör kazancının üstünde).

**Yıl farkı:** SGK değerleri 2025 yılı kazançlarıdır; bizim sepetimiz Kasım 2026 fiyatlarıyla, brüt maaşlar 2026 vergi-SGK kurallarıyla hesaplanır. 2025'ten 2026'ya nominal ücret artışı uygulanmamıştır; ham oran bu yüzden yukarı yanlıdır (2026 ortalama kazancı SGK'nın 2025 değerinden yüksek olacaktır). SGK değeri ayrıca prime esas kazanç tavanı ve taban yığılmasından etkilenir, medyan değil ortalamadır, işyeri iline göredir (ARASTIRMA.md).

| Ölçüt | Değer |
|---|---:|
| İl sayısı | 81 |
| Oran medyanı | 0,867 |
| Oran en düşük / en yüksek | 0,612 / 1,190 |
| Oranın 1'i aştığı il sayısı | 13 |
| Spearman rho (bizim brüt, SGK özel) | 0,525 (p 4.8e-07) |
| Pearson r (log) | 0,567 (p 3.4e-08) |

En büyük açıklar (bizim brüt SGK ortalamasından en çok yüksek olan 10 il):

| İl | Bizim brüt | SGK özel x 30 | Oran | Özel sektör sigortalısı |
|---|---:|---:|---:|---:|
| Muğla | 52.248 | 43.923 | 1,190 | 211.860 |
| Sinop | 35.805 | 32.557 | 1,100 | 24.260 |
| Ordu | 36.326 | 33.929 | 1,071 | 88.555 |
| Tunceli | 35.317 | 33.006 | 1,070 | 6.523 |
| Edirne | 39.698 | 37.910 | 1,047 | 57.281 |
| Aydın | 41.229 | 39.588 | 1,041 | 160.828 |
| Van | 33.654 | 32.408 | 1,038 | 81.623 |
| Tokat | 34.252 | 33.238 | 1,031 | 57.321 |
| Bayburt | 33.051 | 32.175 | 1,027 | 5.951 |
| Bartın | 38.912 | 38.013 | 1,024 | 27.431 |

En küçük oranlı 5 il (SGK ortalaması bizim brütümüze en yakın ya da üstünde):

| İl | Bizim brüt | SGK özel x 30 | Oran | Özel sektör sigortalısı |
|---|---:|---:|---:|---:|
| Çankırı | 33.020 | 53.927 | 0,612 | 27.201 |
| Kocaeli | 40.851 | 65.982 | 0,619 | 557.481 |
| Kırşehir | 30.591 | 48.557 | 0,630 | 23.358 |
| Kırıkkale | 31.908 | 49.776 | 0,641 | 33.387 |
| Bilecik | 35.215 | 53.331 | 0,660 | 44.242 |

## 5. TÜİK GYKA bölgesel yoksulluk sınırı (yalnızca bağlam)

Ham dosya (`data/ham/tuik_gyka_bolge.xls`) bu projede yok; TÜİK veri portalı bağlantısı (docs/ARASTIRMA.md) otomatik istekte HTTP 403 verdi. Bu yüzden sayısal karşılaştırma yapılmadı. Yöntem farkı: GYKA yoksulluk sınırı eşdeğer fert medyan gelirinin %50'sidir (göreli yoksulluk, gelir tabanlı, hane ölçeği düzeltmeli); bizim sayı ise tek kişinin normatif tüketim sepetinin maliyetidir (mutlak, fiyat tabanlı). İkisi aynı şeyi ölçmez; bölgesel sıralama dışında sayısal karşılaştırılmaz.

## 6. Duyarlılık: varsayımlar değişirse net maaş ne kadar oynar?

Her senaryo sepet hattını yeniden çalıştırır (`gecim81/duyarlilik.py`; çıktı `cikti/duyarlilik.csv`). Net, x1,05 dahil aylık tutardır. 'Ulusal ortanca' 81 ilin net maaşlarının ortancasıdır (nüfus ağırlıksız). Senaryolar hesaba girmez; yalnızca sonucun ne kadar oynayabileceğini gösterir. Son sütun, Ankara netinin Türk-İş tutarına (50.998,76 TL) oranıdır: bu oranın 1 ± 0,25 içine girip girmediğine bakılır.

| Senaryo | Ankara net | Fark | Ulusal ortanca net | Fark | Ankara / Türk-İş |
|---|---:|---:|---:|---:|---:|
| Taban | 32.989 |  | 28.722 |  | 0,647 |
| Kira -%10 (kira_m2 x 0,9) | 31.655 | -1.334 TL (-%4,0) | 27.845 | -877 TL (-%3,1) | 0,621 |
| Kira +%10 (kira_m2 x 1,1) | 34.323 | 1.334 TL (+%4,0) | 29.599 | 877 TL (+%3,1) | 0,673 |
| Gıda fiyatları -%10 (göreli kalemler gıdaya çapalı, onlar da oynar) | 31.216 | -1.773 TL (-%5,4) | 26.907 | -1.815 TL (-%6,3) | 0,612 |
| Gıda fiyatları +%10 (göreli kalemler gıdaya çapalı, onlar da oynar) | 34.762 | 1.773 TL (+%5,4) | 30.540 | 1.818 TL (+%6,3) | 0,682 |
| Yalnız gıda kalemi -%10 (göreli kalemler taban değerinde) | 32.211 | -778 TL (-%2,4) | 27.901 | -821 TL (-%2,9) | 0,632 |
| Yalnız gıda kalemi +%10 (göreli kalemler taban değerinde) | 33.767 | 778 TL (+%2,4) | 29.543 | 821 TL (+%2,9) | 0,662 |
| Ulaşım/gıda oranı 0,383 (taban 0,494) | 32.102 | -887 TL (-%2,7) | 27.816 | -907 TL (-%3,2) | 0,629 |
| Gıda: 30 kalemin hepsi kendi P25 fiyatında | 29.881 | -3.108 TL (-%9,4) | 25.597 | -3.125 TL (-%10,9) | 0,586 |
| Gıda: 30 kalemin hepsi kendi P75 fiyatında | 36.298 | 3.309 TL (+%10,0) | 32.114 | 3.392 TL (+%11,8) | 0,712 |

En yüksek Ankara neti (Gıda: 30 kalemin hepsi kendi P75 fiyatında): 36.298 TL, Türk-İş oranı 0,712; tek bir senaryo bile ±%25 eşiğine ulaştırmaz: Türk-İş farkı bu varsayımlardan biriyle kapanmıyor.

Notlar: (1) Gıda senaryosunda göreli kalemler (giyim, ulaşım, sağlık, ...) gıda TL'sine çapalı olduğu için onlar da oynar; 'yalnız gıda kalemi' satırları yalnızca mutfak payını oynatır. (2) Gıda P25/P75 senaryosu 30 kalemin hepsini aynı anda kendi çeyrek değerine çeker; uç bir durumdur. (3) Ulaşım oranı 0,383, config'teki 1. ve 2. %20 gelir dilimi ortalamasıdır (taban 0,494 = 2. %20, 2023-25).

### 6.1 Kira modeli seçimi (satış fiyatı olmayan model-tahminli iller)

Seçim kuralı bu illerde AutoGluon AG2'yi seçti, ama AG2'nin B3'e (ridge) üstünlüğü il-dışarıda ortanca hatada yalnız 0,11 puandır (%9,77 / %9,88); p90'daki üstünlük 3 puandır (docs/KIRA_DENEYI.md bölüm 5). AG2 süre sınırlı olduğundan tam tekrarlanabilir değildir (iki ek tekrarda üstünlük korundu: ortancada 0,45 ve 0,57 puan; bölüm 5 tekrarlanabilirlik ölçümü). Aynı illerin kirası B3 ile de tahmin edilip sepet hattı yeniden çalıştırıldığında net şu kadar oynar (hesaba girmez; ham tablo `cikti/kira_modeli_etkisi.csv`):

| İl | Seçilen model | Kira TL/m² (seçilen) | Kira TL/m² (B3) | Net (seçilen) | Net (B3) | Fark (B3 - seçilen) | Net %90 aralığı |
|---|---|---:|---:|---:|---:|---:|---:|
| Gümüşhane | AG2_satis_yok | 164,5 | 155,4 | 28.805 | 28.324 | -481 TL | 26.592 - 31.780 |
| Hakkari | AG2_satis_yok | 124,5 | 138,0 | 25.749 | 26.460 | 710 TL | 24.074 - 28.001 |
| Tunceli | AG2_satis_yok | 196,2 | 175,8 | 29.613 | 28.540 | -1.073 TL | 26.974 - 33.162 |
| Bayburt | AG2_satis_yok | 160,8 | 160,9 | 28.090 | 28.090 | 0 TL | 25.926 - 30.998 |
| Ardahan | AG2_satis_yok | 159,8 | 149,4 | 27.731 | 27.180 | -551 TL | 25.581 - 30.621 |

**Okuma:** model seçimi bu illerde neti en çok 1.073 TL oynatır (yaklaşık ±1.100 TL). Bu illerde tek bir net rakamı yerine `net_alt90` / `net_ust90` aralığı esas alınmalıdır; aralığın kendisi model seçiminden daha geniştir. Gözlenen 74 ilde bu belirsizlik yoktur (TCMB değeri aynen kullanılır).

### 6.2 Isınma ölçeklemesi (doğalgaz miktarı il HDD'sine bağlı)

Doğalgaz miktarı her ilde 48,1 m3 yerine `taban + ısınma_ulusal x f(HDD_il)` ile hesaplanır; yöntem, aday hataları ve sınırlar `docs/ISINMA_YONTEMI.md` içindedir. Yalnızca doğalgaz kalemi ve ondan türeyen toplamlar değişir (kira ve gıda aynı). Önceki çıktı `cikti/isinma_oncesi_maas.csv`, il il fark `cikti/isinma_etkisi.csv`.

| Aday | Birincil LOO MAPE (il, n=81) | İkincil LOO MAPE (bölge, n=7) |
|---|---:|---:|
| A0 (sabit_ulusal) | %12,52 | %8,80 |
| A1 (orantili_hdd) | %22,68 | %15,43 |
| A2 (us_hdd) | %9,24 | %7,49 |

Net maaş farkı (yeni - eski): ortalama 51 TL, en çok artan Ardahan (+346 TL), en çok azalan Mersin (-256 TL); net sırası değişen il sayısı 40/81.

## Yeniden üretme

```
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.hesapla
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.karsilastir
```
