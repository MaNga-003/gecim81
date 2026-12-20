# 81 il için tek kişinin minimum insanca yaşam maaşı: sonuç raporu

Bu rapor `python -m gecim81.rapor` ile mevcut çıktı dosyalarından otomatik üretilmiştir; her sayı bir çıktı ya da config dosyasından gelir.

## 1. Amaç ve tanım

Bu çalışma, Türkiye'nin 81 ili için **tek bir kişinin** (1+1, yaklaşık 50 m2 evde yeni kiracı; kişi sayısı 1) **minimum insanca yaşamaya yetecek aylık maaşını** hesaplar: net (yıllık ortalama aylık) ve 2026 vergi-SGK kurallarıyla brüt. Maaş, dışarıdan çekilen ham verilerden bu projede hesaplanır; hazır bir yaşam ücreti ya da açlık sınırı rakamı hesaba girmez, yalnızca karşılaştırmada kullanılır. Ticari değildir.

Kapsam kararları:

- Lokanta-kafe sepette yok; eğitim ve aidat kalemleri sıfırdır (81 ilde eğitim toplamı 0 TL, aidat toplamı 0 TL). Kullanıcı kararıdır; üçü de sonucu aşağı çeker.
- Ulaşım yöntemi kullanıcı kararıdır: toplu taşıma biniş yöntemine geçilmedi, ulaşım gelir-payı (HBS) yöntemiyle hesaplanır (araç alımı dahil bir üst sınır; bkz. bölüm 10).

## 2. Yöntem

```
Net  = [kira + aidat + elektrik/doğalgaz/su + gıda + diğer kalemler] x 1,05   (beklenmedik gider payı)
Brüt = Net'i yıllık ortalama net hedefi sayan 2026 vergi-SGK brütleştirmesi
```

Çıktıdan ölçülen net / ara toplam oranı (81 il ortancası): 1,050.

| Kalem | Nasıl hesaplanır |
|---|---|
| Kira | Ev alanı x TCMB birim kira (TL/m2, il bazında); TCMB'nin gözlemediği illerde model tahmini (bölüm 6) |
| Elektrik, doğalgaz, su | Normatif aylık miktar x ulusal tarife; doğalgaz miktarı ilin ısınma gün-derecesine göre ölçeklenir (bölüm 7) |
| Gıda | 30 kalemlik 2.200 kcal sepeti x market ortanca fiyatı x BSGP gıda endeksi (il farkı) |
| Ulaşım, giyim, ev eşyası, sağlık, iletişim, sosyal, kişisel bakım | Gıda tutarına HBS pay oranıyla bağlanır, BSGP grup endeksiyle ölçeklenir |
| Eğitim, aidat | 0 |
| Brüt | 2026 gelir vergisi dilimleri, SGK, damga vergisi ve asgari ücret istisnasıyla brütleştirme; işveren maliyeti işveren SGK payı dahil |

## 3. 81 ilin tablosu

Aylık, TL, 10 TL'ye yuvarlı; nete göre büyükten küçüğe sıralı. Enerji = elektrik + doğalgaz + su. Kira kaynağı model olan iller bölüm 6'dadır.

| Sıra | Plaka | İl | Net | Brüt | İşveren maliyeti | Kira | Gıda | Enerji |
|---|---|---|---|---|---|---|---|---|
| 1 | 34 | İstanbul | 47.860 | 64.720 | 78.790 | 26.140 | 7.990 | 1.690 |
| 2 | 48 | Muğla | 42.230 | 55.530 | 67.610 | 21.080 | 7.840 | 1.740 |
| 3 | 35 | İzmir | 37.020 | 47.030 | 57.260 | 16.260 | 7.910 | 1.600 |
| 4 | 7 | Antalya | 36.060 | 45.460 | 55.350 | 15.470 | 7.890 | 1.560 |
| 5 | 17 | Çanakkale | 35.720 | 44.890 | 54.660 | 14.670 | 8.020 | 1.690 |
| 6 | 9 | Aydın | 34.820 | 43.430 | 52.880 | 14.150 | 7.840 | 1.620 |
| 7 | 41 | Kocaeli | 34.560 | 43.010 | 52.370 | 13.880 | 7.820 | 1.690 |
| 8 | 10 | Balıkesir | 34.480 | 42.870 | 52.200 | 13.420 | 8.020 | 1.760 |
| 9 | 6 | Ankara | 34.320 | 42.620 | 51.890 | 13.970 | 7.410 | 1.820 |
| 10 | 59 | Tekirdağ | 33.760 | 41.710 | 50.780 | 12.930 | 7.960 | 1.730 |
| 11 | 22 | Edirne | 33.760 | 41.710 | 50.780 | 12.900 | 7.960 | 1.760 |
| 12 | 39 | Kırklareli | 33.620 | 41.480 | 50.500 | 12.750 | 7.960 | 1.780 |
| 13 | 74 | Bartın | 33.250 | 40.880 | 49.770 | 12.820 | 7.760 | 1.780 |
| 14 | 14 | Bolu | 33.170 | 40.730 | 49.590 | 12.380 | 7.820 | 1.860 |
| 15 | 77 | Yalova | 32.840 | 40.200 | 48.940 | 12.220 | 7.820 | 1.700 |
| 16 | 54 | Sakarya | 32.760 | 40.070 | 48.790 | 12.160 | 7.820 | 1.700 |
| 17 | 26 | Eskişehir | 32.750 | 40.060 | 48.770 | 12.110 | 7.860 | 1.840 |
| 18 | 20 | Denizli | 32.700 | 39.970 | 48.670 | 12.060 | 7.840 | 1.680 |
| 19 | 16 | Bursa | 32.650 | 39.890 | 48.570 | 12.120 | 7.860 | 1.730 |
| 20 | 67 | Zonguldak | 32.170 | 39.120 | 47.630 | 11.830 | 7.760 | 1.740 |
| 21 | 45 | Manisa | 31.760 | 38.510 | 46.890 | 11.980 | 7.500 | 1.680 |
| 22 | 1 | Adana | 31.720 | 38.450 | 46.820 | 11.830 | 7.410 | 1.550 |
| 23 | 53 | Rize | 31.530 | 38.170 | 46.470 | 11.000 | 7.820 | 1.720 |
| 24 | 52 | Ordu | 31.320 | 37.860 | 46.100 | 10.820 | 7.820 | 1.700 |
| 25 | 78 | Karabük | 31.090 | 37.510 | 45.670 | 10.710 | 7.760 | 1.820 |
| 26 | 57 | Sinop | 31.010 | 37.390 | 45.520 | 11.170 | 7.460 | 1.710 |
| 27 | 55 | Samsun | 30.960 | 37.320 | 45.440 | 10.920 | 7.540 | 1.700 |
| 28 | 33 | Mersin | 30.940 | 37.290 | 45.400 | 11.140 | 7.410 | 1.490 |
| 29 | 81 | Düzce | 30.810 | 37.090 | 45.160 | 10.240 | 7.820 | 1.760 |
| 30 | 32 | Isparta | 30.710 | 36.950 | 44.980 | 10.120 | 7.890 | 1.810 |
| 31 | 62 | Tunceli | 30.640 | 36.850 | 44.860 | 10.790 | 7.360 | 1.840 |
| 32 | 11 | Bilecik | 30.500 | 36.630 | 44.600 | 10.000 | 7.860 | 1.800 |
| 33 | 61 | Trabzon | 30.170 | 36.140 | 44.000 | 9.730 | 7.820 | 1.680 |
| 34 | 42 | Konya | 30.160 | 36.130 | 43.990 | 10.500 | 7.240 | 1.850 |
| 35 | 21 | Diyarbakır | 30.150 | 36.120 | 43.970 | 10.800 | 7.290 | 1.770 |
| 36 | 5 | Amasya | 30.130 | 36.080 | 43.930 | 10.050 | 7.540 | 1.780 |
| 37 | 8 | Artvin | 29.940 | 35.800 | 43.590 | 9.400 | 7.820 | 1.800 |
| 38 | 15 | Burdur | 29.940 | 35.800 | 43.590 | 9.410 | 7.890 | 1.790 |
| 39 | 60 | Tokat | 29.830 | 35.630 | 43.380 | 9.740 | 7.540 | 1.800 |
| 40 | 29 | Gümüşhane | 29.670 | 35.400 | 43.100 | 9.050 | 7.820 | 1.890 |
| 41 | 28 | Giresun | 29.600 | 35.300 | 42.970 | 9.190 | 7.820 | 1.690 |
| 42 | 3 | Afyonkarahisar | 29.580 | 35.260 | 42.930 | 9.740 | 7.500 | 1.850 |
| 43 | 24 | Erzincan | 29.530 | 35.200 | 42.850 | 9.520 | 7.490 | 1.880 |
| 44 | 37 | Kastamonu | 29.470 | 35.110 | 42.740 | 9.520 | 7.460 | 1.900 |
| 45 | 65 | Van | 29.420 | 35.030 | 42.650 | 9.720 | 7.570 | 1.910 |
| 46 | 27 | Gaziantep | 29.400 | 35.000 | 42.610 | 9.950 | 7.250 | 1.740 |
| 47 | 19 | Çorum | 29.130 | 34.600 | 42.130 | 9.020 | 7.540 | 1.860 |
| 48 | 43 | Kütahya | 28.990 | 34.390 | 41.870 | 9.170 | 7.500 | 1.860 |
| 49 | 12 | Bingöl | 28.950 | 34.330 | 41.800 | 9.170 | 7.360 | 1.860 |
| 50 | 69 | Bayburt | 28.930 | 34.310 | 41.770 | 8.850 | 7.490 | 1.980 |
| 51 | 18 | Çankırı | 28.930 | 34.300 | 41.760 | 9.040 | 7.460 | 1.860 |
| 52 | 50 | Nevşehir | 28.670 | 33.910 | 41.290 | 9.240 | 7.280 | 1.870 |
| 53 | 75 | Ardahan | 28.570 | 33.770 | 41.110 | 8.790 | 7.490 | 2.070 |
| 54 | 64 | Uşak | 28.440 | 33.570 | 40.880 | 8.690 | 7.500 | 1.810 |
| 55 | 25 | Erzurum | 28.440 | 33.570 | 40.870 | 8.310 | 7.490 | 2.050 |
| 56 | 58 | Sivas | 28.300 | 33.370 | 40.620 | 8.590 | 7.210 | 1.910 |
| 57 | 31 | Hatay | 28.250 | 33.290 | 40.530 | 8.860 | 7.340 | 1.610 |
| 58 | 70 | Karaman | 28.140 | 33.120 | 40.320 | 8.600 | 7.240 | 1.830 |
| 59 | 51 | Niğde | 28.090 | 33.050 | 40.240 | 8.700 | 7.280 | 1.850 |
| 60 | 38 | Kayseri | 27.970 | 32.910 | 40.060 | 8.320 | 7.210 | 1.880 |
| 61 | 71 | Kırıkkale | 27.940 | 32.870 | 40.020 | 8.590 | 7.280 | 1.820 |
| 62 | 76 | Iğdır | 27.930 | 32.860 | 40.010 | 8.410 | 7.490 | 1.850 |
| 63 | 63 | Şanlıurfa | 27.790 | 32.700 | 39.810 | 8.660 | 7.290 | 1.660 |
| 64 | 46 | Kahramanmaraş | 27.780 | 32.690 | 39.790 | 8.330 | 7.340 | 1.690 |
| 65 | 68 | Aksaray | 27.630 | 32.500 | 39.570 | 8.290 | 7.280 | 1.820 |
| 66 | 23 | Elazığ | 27.580 | 32.440 | 39.500 | 7.890 | 7.360 | 1.820 |
| 67 | 36 | Kars | 27.560 | 32.420 | 39.480 | 7.860 | 7.490 | 2.040 |
| 68 | 72 | Batman | 27.510 | 32.360 | 39.400 | 8.530 | 7.200 | 1.760 |
| 69 | 79 | Kilis | 27.360 | 32.190 | 39.190 | 8.080 | 7.250 | 1.670 |
| 70 | 44 | Malatya | 27.270 | 32.080 | 39.060 | 7.620 | 7.360 | 1.800 |
| 71 | 2 | Adıyaman | 27.000 | 31.760 | 38.670 | 7.700 | 7.250 | 1.700 |
| 72 | 66 | Yozgat | 26.960 | 31.720 | 38.620 | 7.320 | 7.210 | 1.910 |
| 73 | 80 | Osmaniye | 26.720 | 31.440 | 38.280 | 7.440 | 7.340 | 1.580 |
| 74 | 40 | Kırşehir | 26.710 | 31.420 | 38.250 | 7.380 | 7.280 | 1.860 |
| 75 | 56 | Siirt | 26.560 | 31.240 | 38.040 | 7.640 | 7.200 | 1.740 |
| 76 | 73 | Şırnak | 26.540 | 31.220 | 38.010 | 7.600 | 7.200 | 1.770 |
| 77 | 13 | Bitlis | 26.500 | 31.170 | 37.950 | 6.880 | 7.570 | 1.970 |
| 78 | 30 | Hakkari | 26.400 | 31.060 | 37.820 | 6.850 | 7.570 | 1.910 |
| 79 | 49 | Muş | 26.110 | 30.720 | 37.400 | 6.560 | 7.570 | 1.920 |
| 80 | 4 | Ağrı | 25.700 | 30.240 | 36.820 | 6.110 | 7.490 | 2.020 |
| 81 | 47 | Mardin | 25.200 | 29.650 | 36.100 | 6.350 | 7.200 | 1.740 |

## 4. Özet istatistikler

| Ölçü | Net (TL) | Brüt (TL) |
|---|---|---|
| Net, ortanca | 29.600 | 35.300 |
| Net, ortalama (nüfus ağırlıksız) | 30.330 | 36.580 |
| En düşük | 25.200 (Mardin) | 29.650 |
| En yüksek | 47.860 (İstanbul) | 64.720 |
| En yüksek / en düşük | 1,90 | 2,18 |

Net asgari ücret (28.075,50 TL, config/vergi_2026.yaml) üstünde kalan il sayısı: **59 / 81** (kira tahmininin %90 aralığının alt ucunda 46, üst ucunda 79). Ortanca net, asgari ücretin 1,054 katıdır.

Asgari ücretin altında ya da eşit kalan iller: Adıyaman, Ağrı, Bitlis, Elazığ, Hakkari, Kars, Kayseri, Kırşehir, Malatya, Kahramanmaraş, Mardin, Muş, Siirt, Şanlıurfa, Yozgat, Aksaray, Kırıkkale, Batman, Şırnak, Iğdır, Kilis, Osmaniye.

## 5. Kalem payları (Ankara örneği)

Aylık, TL, 10 TL'ye yuvarlı (yuvarlama nedeniyle satırlar toplamdan birkaç lira sapabilir). Pay, kalemin beklenmedik gider çarpanıyla büyütülmüş hali / net.

| Kalem | Tutar | Net içindeki pay |
|---|---|---|
| Kira | 13.970 | 42,7% |
| Aidat | 0 | 0,0% |
| Elektrik | 510 | 1,6% |
| Doğalgaz | 1.030 | 3,1% |
| Su | 280 | 0,9% |
| Gıda | 7.410 | 22,7% |
| Ulaşım | 3.760 | 11,5% |
| Giyim | 1.410 | 4,3% |
| Ev eşyası ve bakım | 1.490 | 4,6% |
| Sağlık | 670 | 2,0% |
| İletişim | 1.040 | 3,2% |
| Sosyal ve kültür | 350 | 1,1% |
| Kişisel bakım ve çeşitli | 760 | 2,3% |
| Eğitim | 0 | 0,0% |
| Beklenmedik gider payı | 1.630 | 4,8% |
| **Net** | **34.320** | **100,0%** |

En büyük üç kalem: Kira (42,7%), Gıda (22,7%), Ulaşım (11,5%).

Kalem dökümü (cikti/kalem_dokumu.csv) grup toplamları: diger 9.480, enerji_su 1.820, gida 7.410, konut 13.970. Döküm toplamı ile maas_81_il.csv ara toplamı farkı: 0,00 TL.

## 6. Kira modeli kararı ve tahmini illerde aralık

TCMB 74 ilin birim kirasını verir; **7 ilin kirası model tahminidir**. Bu illerde tek rakam yerine %90 aralığı esas alınmalıdır.

Model seçimi (cikti/kira_secim.json, çeyrek 2026-3Ç):

| Grup | Seçilen | En iyi taban | En iyi AutoGluon | q90 | İller | Neden |
|---|---|---|---|---|---|---|
| satis_yok | AG2 | B3 | AG2 | 0,30 | Gümüşhane, Hakkari, Tunceli, Bayburt, Ardahan | AutoGluon hem ortanca hem p90 hatada en iyi tabandan daha iyi |
| satis_var | B3 | B3 | AG1 | 0,10 | Bingöl, Şırnak | AutoGluon ortanca ve p90 hatanın ikisinde birden en iyi tabandan daha iyi değil: AG 0.0467/0.1245 taban 0.0278/0.0961 |

Kural: AutoGluon yalnızca ortanca ve p90 hatanın ikisinde birden en iyi taban çizgisinden iyiyse seçilir; aksi halde taban çizgisi (B3) kalır.

Tahmini illerde net ve brüt %90 aralığı (kira tahmininin aralık uçlarıyla yeniden hesaplanmış):

| İl | Kira modeli | Net | Net alt %90 | Net üst %90 | Brüt alt %90 | Brüt üst %90 |
|---|---|---|---|---|---|---|
| Tunceli | AG2_satis_yok | 30.640 | 26.970 | 39.480 | 31.730 | 51.030 |
| Gümüşhane | AG2_satis_yok | 29.670 | 26.590 | 37.080 | 31.290 | 47.110 |
| Bingöl | B3_satis_var | 28.950 | 27.280 | 33.350 | 32.090 | 41.030 |
| Bayburt | AG2_satis_yok | 28.930 | 25.930 | 36.180 | 30.500 | 45.640 |
| Ardahan | AG2_satis_yok | 28.570 | 25.580 | 35.770 | 30.100 | 44.980 |
| Şırnak | B3_satis_var | 26.540 | 25.150 | 30.180 | 29.590 | 36.160 |
| Hakkari | AG2_satis_yok | 26.400 | 24.070 | 32.010 | 28.320 | 38.880 |

Aralık genişliği (net üst - alt): en dar 5.030, en geniş 12.500 TL.

Model seçiminin net üzerindeki etkisi (seçilen model - B3; cikti/kira_modeli_etkisi.csv):

| İl | Seçilen model | Net (seçilen) | Net (B3) | Fark |
|---|---|---|---|---|
| Gümüşhane | AG2_satis_yok | 29.670 | 29.140 | -530 |
| Hakkari | AG2_satis_yok | 26.400 | 27.180 | 780 |
| Tunceli | AG2_satis_yok | 30.640 | 29.460 | -1.180 |
| Bayburt | AG2_satis_yok | 28.930 | 28.930 | 0 |
| Ardahan | AG2_satis_yok | 28.570 | 27.960 | -610 |

En büyük mutlak etki: 1.180 TL (Tunceli).

## 7. Isınma etkisi

Doğalgaz miktarı ilin ısınma gün-derecesine (HDD) göre ölçeklenir; ulusal ortalama miktar korunur. Aşağıda ölçeklemenin, sabit ulusal miktara göre il bazındaki etkisi (cikti/isinma_etkisi.csv) var.

| Ölçü | Değer |
|---|---|
| Gaz miktarı (yeni), en düşük | 35,7 m3 (Mersin) |
| Gaz miktarı (yeni), en yüksek | 65,0 m3 (Ardahan) |
| Gaz miktarı (eski, sabit ulusal) ortanca | 48,1 m3 |
| Net farkı (yeni - eski), ortanca | 59 TL |
| Net farkı, en düşük | -256 TL (Mersin) |
| Net farkı, en yüksek | +346 TL (Ardahan) |
| Neti artan il sayısı | 54 |
| Neti azalan il sayısı | 27 |
| Sırası değişen il sayısı | 40 |
| En büyük sıra değişimi | 4 basamak (Hatay) |

Tutarlılık: etki dosyasındaki 'net_yeni' ile maas_81_il.csv neti arasındaki en büyük mutlak fark 2.494,96 TL (81 il).

## 8. Küçük daire kirası

Karar (docs/KUCUK_DAIRE_KIRA.md):

> Tarih: 20 Aralık 2026. Kod: `gecim81/kucuk_daire.py` (kural makineyle değerlendirilir), veri `data/kucuk_daire_prim.csv` ve `data/kucuk_daire_taban_kontrol.csv` (`gecim81/kucuk_daire_veri.py` üretir), testler `tests/test_kucuk_daire.py`.
>
> Bölüm 1-4 (kural) maaş sonuçları HESAPLANMADAN önce, ama KANIT TOPLANDIKTAN sonra yazıldı. Sıra (dosya zamanları, 20 Aralık 2026): ham kaynaklar 10:15-10:23, `data/kucuk_daire_prim.csv` ve `data/kucuk_daire_taban_kontrol.csv` 10:30, kural kodu ve testi 10:37, karar CSV'si 10:38. Kural yazılırken Endeksa taban kontrolünün 4 ilde yapılabildiği ve kaynakların 78 ve 105 ay eski olduğu zaten biliniyordu; eşikler (Ö2 36 ay, Ö3 en az 10 il) bu bilgiyle konmuştur. Bu yüzden kural bağımsız bir ön-kayıt DEĞİLDİR; yalnızca kararın, hesaplanan maaş sonuçlarına bakılarak ayarlanmadığını güvence altına alır (kuralın yapısal etkisi Bölüm 5.6'da açıkça yazılıdır). Kural bu sürümde dondurulmuştur; sonuca bakıp değiştirilmez, değiştirilecekse yeni bir sürüm olarak, gerekçesiyle ve eskisi saklanarak değiştirilir. Bölüm 5 ve sonrası kuralın uygulanmasının sonucudur.
>
> ## 1. Soru
>
> Bugünkü kira: `50 m2 x TCMB birim kira (TL/m2)`. TCMB birim kirası değerleme tabanlıdır, yeni kiracı kirasıdır ve tüm daire büyüklüklerinin ortancasıdır. Şüphe: küçük dairenin TL/m2 kirası daha yüksektir; 50 m2'lik 1+1 için kira bu yüzden düşük kalıyor olabilir. Soru: bu şüpheyi kiraya bir prim (çarpan) olarak koymaya yetecek kanıt var mı?
>
> Çarpan, yalnızca `kira = 50 x kira_m2 x prim` biçiminde girer. Başka kaleme (gıda, ısınma, ulaşım, diğer) dokunulmaz. Lokanta, aidat ve eğitim sepete eklenmez; ev 1+1 kalır; ulaşım değişmez.
>
> ## 2. Hiçbir dış maaş rakamı karara girmez
>
> Türk-İş yoksulluk/açlık sınırı, asgari ücret, SGK kazancı ya da başka bir maaş/yaşam maliyeti rakamı bu karara girmez; eşik bunlara yaklaşmak için ayarlanmaz. Türk-İş oranı yalnızca sonuç raporunda gösterilir. Karar yalnızca prim kanıtının kendi kalitesine bakar.
>
> ## 3. Karar kuralı
>
> Prim UYGULANIR ancak ve ancak aşağıdaki Ö1-Ö5'in HEPSİ sağlanırsa. Biri sağlanmazsa prim UYGULANMAZ (`yontem: yok`), yalnızca duyarlılık olarak raporlanır.
>
> Tanımlar:
>
> - **Kaynak** = bağımsız bir veri üretim süreci (kurum + örneklem). Aynı kaynağın farklı dönemleri ve ondan türetilen (ekstrapolasyonlu) satırlar tek kaynak sayılır. Güvenilirliği `dogrulanamadi` olan satır (okunamayan sayfadan arama özeti, tek uzman beyanı) kaynak sayılmaz.
> - **Kaynak oranı** = kaynağın "1+1 ya da 50 m2 eşdeğeri / tüm konutlar" birim kira oranı. Kaynağın 50 m2 eşdeğeri satırları kullanılır (ham 1+1 ortalaması 65 m2'dir, hedef 50 m2'dir).
> - **Hedef dönem** = 2026-3Ç (TCMB birim kirasının en son çeyreği).
>
> Her kaynak için (hepsi sağlanırsa kaynak "kullanılabilir" sayılır):
> ...

Etki tablosu (cikti/kucuk_daire_etkisi.csv, 81 satır):

| Sütun | Ortanca | En düşük | En yüksek |
|---|---|---|---|
| kira_fark | 865,0 | 555,5 | 2.376,2 |
| net_fark | 908,2 | 583,3 | 2.495,0 |
| brut_fark | 1.350,7 | 686,2 | 4.070,7 |
| kira_fark_pct | 10,0 | 10,0 | 10,0 |
| net_fark_pct | 3,2 | 2,3 | 5,5 |

'kira_fark' sütununda mutlak değeri en büyük 5 il:

| il | kira_fark |
|---|---|
| İstanbul | 2.376,15 |
| Muğla | 1.916,80 |
| İzmir | 1.477,90 |
| Antalya | 1.406,80 |
| Çanakkale | 1.333,35 |

## 9. Dış karşılaştırma

Dış değerler hesaba girmez; yalnızca burada okunur. Sayılar config dosyaları ve çıktı tablolarından, `gecim81.karsilastir` modülünün dosya yazmayan fonksiyonlarıyla hesaplanmıştır.

### Türk-İş bekâr çalışan yaşama maliyeti

| Ölçü | Değer |
|---|---|
| Bizim net (Ankara, 10 TL yuvarlı) | 34.320 TL |
| Türk-İş tutarı (2026-11) | 50.998,76 TL |
| Oran (bizim / Türk-İş) | 0,673 |
| Fark (yuvarlamasız) | -16.676 TL |
| Önceden konan ±25% eşiği içinde mi | HAYIR |
| Gıda oranı (bizim / Türk-İş 4 kişilik mutfak ÷ 4, kaba) | 0,750 |

Sonuç Türk-İş değerinin önceden konan eşiği dışındadır; eşik gevşetilmemiştir. Sonuç dışarıdan doğrulanmış sayılmamalıdır. Türk-İş kalem dökümü elimizde olmadığından fark kalem kalem açıklanamıyor. Kapsam farkı (lokanta, eğitim, aidat sıfır) sonucu aşağı çeker.

### TÜİK BSGP fiyat düzeyi sıra ilişkisi (İBBS-2 bölgeleri)

| Karşılaştırma | Bölge sayısı | Spearman rho | Pearson r (log) |
|---|---|---|---|
| Net endeksi - BSGP genel | 26 | 0,971 | 0,943 |
| Kira dışı kalemler - BSGP genel | 26 | 0,859 | 0,869 |
| Yalnız kira (bağımsız bileşen) - BSGP genel | 26 | 0,961 | 0,946 |
| Yalnız kira - BSGP konut | 26 | 0,954 | 0,944 |
| BSGP ile ölçeklenen kalemler (neredeyse döngüsel) | 26 | 0,928 | 0,930 |

BSGP hem hesapta (gıda ve göreli kalemler) hem karşılaştırmada kullanıldığı için ilişki kısmen bağımsız değildir; bağımsız bileşen yalnızca kiradır.

### SGK özel sektör ortalama kazancı

| Ölçü | Değer |
|---|---|
| SGK yılı / günlük kazanç x gün | 2025 / 30 |
| Oran (bizim brüt / SGK özel aylık), ortanca | 0,892 |
| Oran, en düşük - en yüksek | 0,636 - 1,264 |
| Oranı 1'in üstünde il sayısı | 20 / 81 |
| Spearman rho (bizim brüt, SGK özel) | 0,528 |
| Pearson r (log) | 0,567 |

SGK değerleri geçmiş yıl kazancıdır, hesap 2026'dır; ham oran bu yüzden yukarı yanlıdır.

### Duyarlılık senaryoları

Net tutarlar yuvarlamasızdır (cikti/duyarlilik.csv); fark yüzdeleri taban senaryoya göredir.

| Senaryo | Ankara net | Ankara fark | Ulusal ortanca net | Ulusal fark |
|---|---|---|---|---|
| Taban | 34.323 | 0,0% | 29.599 | 0,0% |
| Kira -%10 (kira_m2 x 0,9) | 32.856 | -4,3% | 28.634 | -3,3% |
| Kira +%10 (kira_m2 x 1,1) | 35.790 | 4,3% | 30.600 | 3,4% |
| Gıda fiyatları -%10 (göreli kalemler gıdaya çapalı, onlar da oynar) | 32.549 | -5,2% | 27.837 | -6,0% |
| Gıda fiyatları +%10 (göreli kalemler gıdaya çapalı, onlar da oynar) | 36.096 | 5,2% | 31.417 | 6,1% |
| Yalnız gıda kalemi -%10 (göreli kalemler taban değerinde) | 33.545 | -2,3% | 28.790 | -2,7% |
| Yalnız gıda kalemi +%10 (göreli kalemler taban değerinde) | 35.100 | 2,3% | 30.420 | 2,8% |
| Ulaşım/gıda oranı 0,383 (taban 0,494) | 33.436 | -2,6% | 28.692 | -3,1% |
| Gıda: 30 kalemin hepsi kendi P25 fiyatında | 31.215 | -9,1% | 26.483 | -10,5% |
| Gıda: 30 kalemin hepsi kendi P75 fiyatında | 37.632 | 9,6% | 32.991 | 11,5% |

## 10. Bilinen sınırlar

- Tek kişi, 1+1 yaklaşık ev (kullanıcı kararı); resmi bir 1+1 alanı istatistiği yoktur. Çok kişili hane kapsam dışıdır.
- Lokanta, eğitim ve aidat sepette yoktur (kullanıcı kararı); üçü de sonucu aşağı çeker, etkisi ölçülemedi.
- Ulaşım gelir-payı (HBS) yöntemiyle hesaplanır ve araç alımını içerir; araçsız tek kişi için üst sınırdır (Ankara: 3.760 TL, ara toplamın 12%). Toplu taşıma yöntemine geçilmemesi kullanıcı kararıdır.
- 7 ilin kirası model tahminidir; bu illerde tek net yerine %90 aralığı esas alınmalıdır (bölüm 6). TCMB birim kirası küçük daire için düşük kalıyor olabilir (bölüm 8).
- Isınma ölçeklemesi tek yıllık, gürültülü il gözlemine dayanır; soğuk illerde enerji hâlâ eksik olabilir (bölüm 7).
- Gıda fiyatı sınırlı sayıda ilin örnekleminden gelir; il farkı BSGP gıda endeksinden taşınır.
- Türk-İş ölçütü sağlanmıyor (oran 0,673, eşik ±25%); sonuç dışarıdan doğrulanmadı sayılmalıdır.
- BSGP hem hesapta hem karşılaştırmada kullanıldığı için BSGP sıra ilişkisi kısmen bağımsız değildir.
- SGK karşılaştırması geçmiş yıl kazancıdır (yıl farkı, oran yukarı yanlı).
- Brüt, 12 ay aynı maaş (zam yok) varsayar; engelli indirimi gibi özel durumlar yoktur.

## 11. Doğrulama özeti

601 geçti, 1 atlandı, 2 xfail (Türk-İş ±%25, hane Türk-İş kıyası), 2 yavaş test seçilmedi

## Ek. Rapora girdi olan dosyalar

| Dosya | Durum |
|---|---|
| cikti/maas_81_il.csv | var |
| cikti/kalem_dokumu.csv | var |
| cikti/duyarlilik.csv | var |
| cikti/isinma_etkisi.csv | var |
| cikti/kira_secim.json | var |
| cikti/kira_modeli_etkisi.csv | var |
| cikti/kucuk_daire_etkisi.csv | var |
| docs/KUCUK_DAIRE_KIRA.md | var |
