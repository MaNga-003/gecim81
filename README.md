# gecim81: 81 il için insanca yaşamaya yetecek minimum maaş (tek kişi ve hane)

Türkiye'nin 81 ili için TEK KİŞİNİN (1+1, yaklaşık 50 m2 evde yeni kiracı) insanca yaşamaya yetecek MİNİMUM aylık
maaşını hesaplar: net (aylık, yıllık ortalama) ve 2026 vergi-SGK kurallarıyla brüt. Aynı model 10 hane tipi için de
çalışır (yetişkin 1 ya da 2, çocuk 0-4; `docs/HANE_YONTEMI.md`); tek kişi çıktısı hane eklenmeden önceki çıktıyla bayt bayt aynıdır.

Maaş, dışarıdan çekilen HAM verilerden bu projede hesaplanır. Hazır bir maaş, yaşam ücreti ya da açlık sınırı rakamı
hesaba girmez; yalnızca sonucu karşılaştırmak için kullanılır (`docs/KARSILASTIRMA.md`). Ticari değildir.

```
Net  = [kira + aidat + elektrik/doğalgaz/su + gıda + diğer kalemler] x 1,05   (beklenmedik gider payı)
Brüt = Net'i yıllık ortalama net hedefi sayan 2026 vergi-SGK brütleştirmesi
```

## 1. Kurulum

Windows, Git Bash. Python 3.12. Tüm komutlar proje kökünden çalışır; her zaman proje sanal ortamının Python'unu kullanın
(sistem Python'una paket kurmayın).

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install pandas numpy scipy openpyxl xlrd pyyaml requests pytest scikit-learn
.venv/Scripts/python.exe -m pip install autogluon.tabular      # yalnızca kira deneyi için; hesap için şart değil
```

Geliştirmede kullanılan sürümler: pandas 2.3.3, numpy 2.5.5, scipy 1.18.1, openpyxl 3.1.5, xlrd 2.0.2, PyYAML 6.0.5,
requests 2.34.2, pytest 9.2.0, scikit-learn 1.9.1, autogluon.tabular 1.6.4 (torch ve fastai kurulu değil; AutoGluon'un
sinir ağı modelleri atlanır, ağaç tabanlı modeller çalışır).

Konsolda Türkçe karakter için her komutun başına `PYTHONIOENCODING=utf-8` koyun.

## 2. Veri indirme

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.indir --liste          # kaynaklar
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.indir                  # indir, data/ham/_yeni/ altına koy, karşılaştır
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.indir --uygula         # değişenleri data/ham/ içine al (eskiler _onceki/ altına)
```

`--uygula` olmadan mevcut ham dosyalara dokunulmaz. Kaynaklar `config/kaynaklar.yaml` içindedir. Ham dosya düzenleri
ve tuzaklar: `docs/VERI_SOZLUGU.md`.

Gıda fiyatı (marketfiyati.org.tr) ve su tarifeleri ayrı çekilir; ikisi `data/gida_fiyat.csv` dosyasında birleşir:

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.market                 # çek (aynı gün önbellekten), topla, data/gida_fiyat.csv yaz
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.market --sadece-onbellek --tarih 2026-12-20   # ağsız yeniden hesap
```

Isınma verisi (il bazında HDD, GAZBİR bölge ve EPDK il doğalgaz tüketimi) ayrı çekilir; ayrıntı `docs/VERI_SOZLUGU.md` 3.11:

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma_veri            # indir (varsa atla), temizle, data/isinma_*.csv yaz
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma_veri --sadece-ham   # ağsız yeniden üret
```

(`pdfplumber` gerekir: `.venv/Scripts/python.exe -m pip install pdfplumber`.)

Isınma ölçeklemesinin adayları, hata tablosu ve il bazında etkisi (ağsız; `docs/ISINMA_YONTEMI.md`):

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma            # A0/A1/A2 hata tablosu ve seçim (cikti/isinma_aday_hatalari.csv)
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma --etki     # hesapla'dan sonra: cikti/isinma_etkisi.csv (eski/yeni gaz, net, brüt, sıra)
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma --kademe   # BOTAŞ kademe limit tablosu (data/isinma_botas_limit.csv) ve rapor
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma --mugla    # Muğla istasyon temsil sınaması (cikti/isinma_mugla_duyarlilik.csv)
```

`cikti/isinma_oncesi_maas.csv` ve `cikti/isinma_oncesi_kalem_dokumu.csv` ısınma ölçeklemesinden ÖNCEKİ çıktıdır (anlık görüntü).

Küçük daire kira primi: kanıt toplama (ağ gerekir, robots.txt kurallarına uyar) ve karar kuralının çalıştırılması (ağsız; `docs/KUCUK_DAIRE_KIRA.md`):

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.kucuk_daire_veri --sadece-ham   # ham dosyalardan data/kucuk_daire_prim.csv ve taban kontrolünü üret
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.kucuk_daire                      # karar, duyarlılık (prim 1,10/1,20/1,30) ve etki CSV'leri
```

`cikti/kucuk_daire_oncesi_maas.csv` küçük daire primi düzeneğinden ÖNCEKİ çıktıdır (anlık görüntü); prim `yok` iken `hesapla` bunu bayt bayt yeniden üretir (şimdiki ayar `ulusal` 1,10, kullanıcı kararı).


TÜİK ortalama fiyat tablosunda yalnızca elektrik, doğalgaz ve akaryakıt maddeleri vardır; gıda ve su fiyatı olmadan
hesap `FiyatKaynagiYok` ile durur. Uydurma fiyat yazılmaz.

## 3. Kira tablosu (isteğe bağlı: AutoGluon deneyi)

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.kira                   # deney + cikti/kira_81_il.csv (uzun sürer; yarım kalırsa önbellekten sürer)
```

TCMB 74 il için kira verir; 7 il (Ardahan, Bayburt, Bingöl, Gümüşhane, Hakkari, Şırnak, Tunceli) için kira tahmin edilir.
AutoGluon yalnızca il-dışarıda doğrulamada en iyi taban çizgisini hem ortanca hem p90 hatada geçerse seçilir
(`gecim81/kira.py` başlığı). `cikti/kira_81_il.csv` yoksa `hesapla` AutoGluon'suz taban çizgisini YEDEK olarak hesaplar
ve çıktıda `kira_kaynagi` / `kira_modeli` sütunlarında açıkça işaretler.

## 4. Hesap

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.hesapla
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.karsilastir
```

Hane (10 hane tipi x 81 il) ve site verisi, `hesapla`dan sonra:

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.hane --duyarlilik   # cikti/hane_81_il.csv (810 satır) ve cikti/hane_duyarlilik.csv
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.web_veri            # tasarim/veri/gecim81.js (site veri sözleşmesi)
```

`hesapla(kira, hane_tipi='y2c2')` ve `sepet.il_sepeti(..., hane_tipi='y2c2')` tek bir hane tipini hesaplar; varsayılan
`y1c0` (tek kişi) eski hesabı aynen çalıştırır. `cikti/hane_oncesi_maas.csv` ve `cikti/hane_oncesi_kalem_dokumu.csv`
hane eklenmeden ÖNCEKİ tek kişi çıktısıdır (anlık görüntü); `hesapla` bunu bayt bayt yeniden üretir (`tests/test_hane.py` T1).

Seçenekler: `hesapla --kira-csv YOL --fiyat YOL --cikti DIZIN`; `karsilastir --maas CSV --cikti MD`.
`karsilastir` ayrıca duyarlılık senaryolarını çalıştırır (`gecim81/duyarlilik.py`, tek başına da çalışır) ve
`cikti/duyarlilik.csv` yazar. Sıra: önce `hesapla`, sonra `karsilastir`.

Çıktılar (`cikti/`):

| Dosya | İçerik |
|---|---|
| `maas_81_il.csv` | 81 il; her kalem, ara toplam, beklenmedik pay, net, brüt, işveren maliyeti, kira kaynağı ve %90 aralığı. HAM değerler + `_10` (10 TL yuvarlı) sütunları |
| `maas_81_il.xlsx` | `Sunum (10 TL)` sayfası (10 TL'ye yuvarlı), `Ham` sayfası (tam duyarlık), `Notlar` |
| `kalem_dokumu.csv` | il x kalem (43 kalem) uzun biçim; gıdanın 30 kalemi ayrı |
| `hane_81_il.csv` | 10 hane tipi x 81 il = 810 satır (uzun biçim): oda tipi, m2, kalemler, ara toplam, net ve %90 aralığı, tek gelir brütü, iki eşit gelir kişi başı brüt (yalnızca 2 yetişkinde), işveren maliyeti. `y1c0` satırları `maas_81_il.csv` ile aynıdır |
| `hane_duyarlilik.csv` | hane varsayımlarının duyarlılığı (epsilon, çocuk kcal, ev büyüklüğü, prim, eğitim); hesaba girmez |

`docs/KARSILASTIRMA.md` dış çıktılarla karşılaştırmayı (Türk-İş, TÜİK BSGP, asgari ücret, SGK) ve duyarlılığı (kira ±%10,
gıda ±%10, ulaşım oranı 0,383, gıda P25/P75) sayısal metriklerle içerir. `cikti/duyarlilik.csv` aynı senaryoların ham tablosudur.

Sütunlar: `plaka, il, ibbs2, kira, gida, enerji_su, ulasim, giyim, ev_esyasi_bakim, saglik, iletisim, sosyal_kultur,
kisisel_bakim_cesitli, egitim, aidat, elektrik, dogalgaz, su, ara_toplam, beklenmedik, net_aylik, brut_aylik,
isveren_maliyeti, kira_m2, kira_kaynagi, kira_modeli, kira_payi, net_alt90, net_ust90, brut_alt90, brut_ust90`.
`net_alt90`/`net_ust90`: kira tahmininin %90 aralığının uçlarıyla yeniden hesaplanan net (gözlenen 74 ilde sıfır genişlik).

## 4a. Yöntem (özet)

Ayrıntı: `docs/SEPET_YONTEMI.md`, `docs/KIRA_DENEYI.md`, `docs/KUCUK_DAIRE_KIRA.md`, `docs/GIDA_FIYATI.md`, `docs/ARASTIRMA.md`.

| Kalem | Nasıl hesaplanır |
|---|---|
| Kira | 50 m2 x TCMB birim kira (TL/m2, il bazında) x küçük daire primi. TCMB 74 ili gözler; 7 il için model tahmini ve %90 aralık (`cikti/kira_81_il.csv`). Prim: ulusal 1,10, kullanıcı kararı (`konut.kucuk_daire_primi.yontem: ulusal`; kanıt kuralı 'uygulanmaz' dedi, ayrıntı `docs/KUCUK_DAIRE_KIRA.md` 5.7) |
| Elektrik, doğalgaz, su | Normatif aylık miktar x ulusal tarife (TÜİK ortalama fiyatı, su için belediye tarifeleri). Tarifede il farkı yok; **doğalgaz MİKTARI** ilin ısınma gün-derecesine (MGM HDD) göre ölçeklenir: `taban + ısınma x (HDD_il/HDD_ref)^b`, ulusal ortalama 48,1 m3 korunur (`docs/ISINMA_YONTEMI.md`; yöntem anahtarı `iklim_olcekleme.yontem`, `sabit_ulusal` geri dönüştür) |
| Gıda | 30 kalemlik TÜBER 2.200 kcal sepeti x marketfiyati.org.tr ortanca fiyatı (16 il havuzu) x BSGP gıda endeksi (26 bölge) |
| Giyim, ev eşyası, sağlık, ulaşım, iletişim, sosyal, kişisel bakım | Gıda TL'sine HBS (2. %20 dilimi) pay oranı ile bağlanır, BSGP grup endeksiyle ölçeklenir. **Gelirle ilişkili girdi:** oranlar gelire göre sıralı 2. %20 grubunun fiili harcama paylarıdır (ham gelir girmez; gerekçe `docs/SEPET_YONTEMI.md` 6.2a) |
| Eğitim, aidat | 0 (sınırlara bakın) |
| Hane (y1c0 dışı) | Ev: oda = 1 + 1 + ceil(çocuk/2) (Eurostat aşırı kalabalık ölçütü), m2 = 50 x resmi tip oranları (65/55; TOKİ 3+1/2+1 ortancası), kira = m2 x aynı il birim kirası x m2'ye göre sönümlü prim. Elektrik 132 x n^0,515, su n ile doğrusal, doğalgaz tabanı n^0,515 ve ısınma m2/50. Gıda TÜBER grup porsiyonları (çocuk 1800 kcal, ikinci yetişkin 2200 kcal). Göreli kalemler tek kişilik gıdaya çapalı, ölçek bir kez: giyim/sağlık/sosyal/kişisel bakım gıda katsayısıyla, ulaşım yetişkin sayısıyla, ev eşyası ve iletişim n^0,515 ile. Eğitim, lokanta, aidat 0. Ayrıntı `docs/HANE_YONTEMI.md`, girdiler `config/hane.yaml` |
| Net | (kira + aidat + enerji/su + gıda + diğer) x 1,05 |
| Brüt | Net, yıllık ortalama net hedefidir; 2026 gelir vergisi dilimleri, SGK ve damga vergisi, asgari ücret istisnasıyla brütleştirilir (`gecim81/vergi.py`). `isveren_maliyeti` işveren SGK payları dahil |

Hazır maaş, yaşam maliyeti ya da açlık sınırı rakamı hesaba girmez; Türk-İş, TÜİK BSGP sıralaması, asgari ücret ve SGK
kazancı yalnızca `karsilastir` içinde okunur. Bunu `tests/test_hesapla.py::test_dis_deger_hesaba_girmiyor_*` ölçer
(Türk-İş tutarı 10 kat değişince net ve brüt bayt bayt aynı kalır; hesap `config/karsilastirma.yaml` dosyasını açmaz).

## 5. Testler

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest -m "not slow"          # hızlı testler
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest                        # slow dahil hepsi
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_hesapla.py  # yalnızca uçtan uca hesap
```

`slow` işareti AutoGluon eğitimi gibi uzun testlerdir (`pytest.ini`). `tests/test_hesapla.py` içinde sonuç düzeyi
testleri (İstanbul > Ağrı, kira payı %10-%70, Türk-İş büyüklük mertebesi) gerçek `data/gida_fiyat.csv` varsa çalışır;
yoksa nedeniyle atlanır. Yapısal testler yoksa SAHTE fiyatlarla kuralları ölçer; bu fiyatlar hiçbir sonuca girmez.

## 6. Varsayımları nerede değiştiririm

| Ne | Nerede |
|---|---|
| Ev alanı (50 m2), oda sayısı, aidat | `config/sepet.yaml` > `konut` |
| Küçük daire kira primi (`yok` / `ulusal` / `bolge`) | `config/sepet.yaml` > `konut.kucuk_daire_primi`; karar kuralı `docs/KUCUK_DAIRE_KIRA.md`, kod `gecim81/kucuk_daire.py` |
| Beklenmedik gider payı (1,05), gün/hafta sayıları | `config/sepet.yaml` > `parametreler` (`kisi_sayisi` eski parametre, 1; hane için `hane_tipi`) |
| Hane tipleri, oda kuralı, oda->m2 zinciri, çocuk ve ikinci yetişkin kcal, kişi üssü girdileri, hane ölçek sınıfları | `config/hane.yaml`; yöntem `docs/HANE_YONTEMI.md`, kod `gecim81/hane.py` |
| Gıda sepeti (30 kalem, aylık miktarlar, TÜBER 2.200 kcal deseni) | `config/sepet.yaml` > `gida` |
| Elektrik, doğalgaz, su miktarları (oda oranıyla indirgeme) | `config/sepet.yaml` > `enerji_su` |
| Doğalgaz ısınma ölçeklemesi (yöntem anahtarı: `sabit_ulusal` / `orantili_hdd` / `us_hdd`) | `config/sepet.yaml` > `enerji_su.dogalgaz.iklim_olcekleme.yontem`; kural ve ölçümler `docs/ISINMA_YONTEMI.md`, kod `gecim81/isinma.py` |
| Göreli kalemler (giyim, sağlık, ulaşım, iletişim, ...), HBS dilimi ve dönemi, lokanta dahil mi, eğitim, toplu taşıma yöntemi | `config/sepet.yaml` > `gorece_yontem` |
| Market arama kelimeleri, şube ve il örneklemi, kalite eşikleri | `config/market_esleme.yaml` |
| Su tarifeleri (belediye, KDV) | `config/su_tarifeleri.yaml` |
| 2026 vergi dilimleri, SGK oranları, asgari ücret istisnası | `config/vergi_2026.yaml` (2027 için `vergi_2027.yaml` açılır; kod şimdilik 2026 dosyasını okur) |
| Karşılaştırma değerleri (Türk-İş, eşik, SGK yılı) | `config/karsilastirma.yaml` |
| İndirme adresleri ve bekleme süreleri | `config/kaynaklar.yaml` |
| Sunum yuvarlaması (10 TL) | `gecim81/hesapla.py` > `YUVARLAMA_TL` |

Yöntem ve gerekçeler: `docs/ARASTIRMA.md` (kararlar Bölüm 0), `docs/SEPET_YONTEMI.md`, `docs/VERI_SOZLUGU.md`,
`docs/KARSILASTIRMA.md`.

## 7. Bilinen sınırlar (v1)

- Tek kişi, 1+1 yaklaşık 50 m2 (kullanıcı kararı; resmi bir "1+1 alanı" istatistiği yok).
- **Hane hesabı (yetişkin 1 ya da 2, çocuk 0-4; `docs/HANE_YONTEMI.md`) tek kişi modelinin ölçeklenmesidir.** Çocuk 12 yaş altı (TÜBER 1800 kcal) ve ikinci yetişkin eş ya da partner varsayılır; çocuk yaşı ve ilişki durumu ürün kararıdır. Eğitim, lokanta ve aidat çocuklu hanede de 0'dır, bu sonucu aşağı çeker. Sitede sektör ya da meslek maaşı yoktur.
- **Hane ev büyüklüğü iki resmi program tipinin oranlarına dayanır.** 2+1 = 59,1 m2 (Ev Sahibi Türkiye 65/55) ve 3+1 = 72,5 m2 (TOKİ duyuruları 3+1/2+1 ortancası), 50 m2 çıpasından türer; dört-altı kişilik hane için dardır. Küçük daire priminin m2'ye göre sönümlenmesi kanıtlanmış bir ölçüm değil modelleme tercihidir; her evde aynı prim uygulansa y2c2 neti Ankara'da yalnızca +%0,3 değişir (`cikti/hane_duyarlilik.csv`).
- **Hane enerji ölçeği (n^0,515) ve ev eşyası ile iletişimdeki aynı üs bağımsız bir ölçüm değildir.** Uç noktalardan biri (tek kişi 132 kWh) mevcut oda-oranı varsayımının ürünüdür; üs 0,35 ile 1,0 arasında oynarsa Ankara y2c2 neti -%1,9 ile +%8,7 değişir.
- **Brütte eş ve çocuk indirimi yoktur** (asgari geçim indirimi 2022'de kaldırıldı; 2026 için yeni indirim bulunamadı, ama bu kısmen ikincil kaynağa dayanır). İki yetişkinli hanede `brut_tek_gelir` (tüm net tek maaşla) ve `brut_iki_gelir_kisi_basi` (iki eşit gelir) birlikte verilir; ikisi de varsayımdır.
- **Isınma il bazındadır ama zayıf bir üsle.** Doğalgaz miktarı `taban + ısınma_ulusal x (HDD_il/HDD_ref)^b` ile ölçeklenir
  (b = 0,35, il gözlemiyle dışarıda-bırakmalı hata %9,2; sabit ulusal değerin %12,5'i ve orantılı HDD'nin %22,7'si karşısında;
  `docs/ISINMA_YONTEMI.md`). Miktar Mersin'de 35,7, Ardahan'da 65,0 m3 (ulusal 48,1). Gözlem tek yıl ve gürültülüdür (EPDK il
  hane başı), bölge sınaması 7 gözlemdir; kış ayı limitlerine göre gerçek eğim daha dik olabilir (soğuk illerde enerji hâlâ
  eksik olabilir). Doğalgaz kullanmayan illerde gaz-eşdeğeri basitleştirmesi sürer. BSGP ölçeklemesi yön olarak yanlış çıkacağı için
  uygulanmadı. Kademeli tarife limit aşımı yalnızca raporlandı (hesaba girmez; Aralık 2026 BOTAŞ limitine göre 0/81 il aşar,
  `cikti/isinma_kademe_kontrol.csv`). Muğla'nın il merkezi istasyonu (MUĞLA, iç kesim, HDD 1.698,9) kıyı ilçelerinden çok daha soğuktur
  (Fethiye 850, Marmaris 706, Bodrum 534); nüfus ağırlıklı ilçe HDD'si önceden yazılan ölçütten (LOO MAPE) geçmediği için
  uygulanmadı, duyarlılık -158 ile -289 TL/ay net (`docs/ISINMA_YONTEMI.md` bölüm 10, `cikti/isinma_mugla_duyarlilik.csv`).
- **Ulaşım payı araç alımını içerir.** Ulaşım HBS 'Ulaştırma' payından türetilir (araç alımı, yakıt, bakım, sigorta dahil).
  Araçsız tek kişi için üst sınırdır; Ankara'da ~3.760 TL (ara toplamın %12'si). Toplu taşıma biniş yöntemi
  (`normatif_alternatif`, 44 biniş) hazır ama kapalıdır, çünkü il bazında güvenilir tarife kaynağı yoktur. Oran 0,494 yerine
  0,383 alınırsa Ankara neti -%2,7 değişir; biniş yöntemi etkinleşirse (belgedeki 25 TL/biniş ÖRNEK değeriyle kalem ~1.100 TL)
  Ankara neti yaklaşık -2.800 TL olur. Kullanıcı kararı (2026-12-20): toplu taşıma yöntemine geçilmez, bu hesap kalır;
  üst sınır uyarısı geçerlidir. Karşı yönde lokanta, eğitim, aidat, ısınma ve küçük daire kirası sonucu aşağı çeker;
  net etkinin yönü ölçülemiyor.
- **Lokanta, eğitim ve aidat yok (kullanıcı kararı, 2026-12-20).** Lokanta-kafe dahil değil, eğitim 0, aidat 0 (düz apartman varsayımı). Üçü de sonucu
  aşağı çeker; Türk-İş farkının (oran 0,673) bir kısmı bu kapsam farkıdır, ama ölçülemedi: Türk-İş kalem dökümü yok.
- **Küçük daire m2 kirası.** TCMB birim kirası (TL/m2) değerleme uzmanı tahminidir, yeni kiracı esaslıdır ve daire
  büyüklüğüne göre düzeltilmemiştir. Küçük dairenin m2 kirası daha yüksek olabilir; kira 50 m2 x ortanca birim kira
  olarak hesaplandığı için bekâr hane için kira düşük çıkıyor olabilir (yön: sonucu aşağı çeker). Prim için iki bağımsız
  kaynak vardır ve ikisi de 1'in üstündedir (Endeksa ilan, 2019-2020: 50 m2 eşdeğeri 1,35-1,46; TÜİK HBS 2017 hedonik
  model: 1,88), ama ikisi de 6,5-9 yıl eskidir ve hiçbirinin tabanı TCMB tabanına ölçülerek bağlanamadı (Endeksa için 4 il,
  en az 10 gerekir). Kanıt kuralına göre prim uygulanmazdı; kullanıcı kararıyla (2026-12-20) temkinli ulusal prim 1,10 uygulandı (aralık 1,0-1,456;
  Ankara neti 32.989 → 34.323 TL). Duyarlılık: prim 1,10 / 1,20 / 1,30 için Ankara neti +1.334 / +2.668 / +4.002 TL
  (+%4,0 / +%8,1 / +%12,1), 81 il ortanca neti +877 / +1.785 / +2.674 TL (`docs/KUCUK_DAIRE_KIRA.md`,
  `cikti/kucuk_daire_duyarlilik.csv`). Düzenek hazırdır: güncel, il düzeyinde bir kaynak eklenirse
  `python -m gecim81.kucuk_daire` kararı yeniden verir.
- **7 ilin kirası model tahminidir** (Ardahan, Bayburt, Bingöl, Gümüşhane, Hakkari, Şırnak, Tunceli). Tunceli tahmini komşu
  ortancasının 1,39 katıdır, güvenilmez. Bu illerde tek net rakamı yerine `net_alt90` / `net_ust90` aralığı esas alınmalıdır.
  Satış fiyatı olmayan 5 ilde AG2'nin B3'e üstünlüğü ortanca hatada yalnız 0,11 puandır ve AG2 tam tekrarlanabilir değildir;
  model seçimi bu illerde neti en çok ~1.070 TL (Tunceli) oynatır (Hakkari +710, Ardahan -550, Gümüşhane -480, Bayburt 0;
  `docs/KARSILASTIRMA.md` 6.1, `cikti/kira_modeli_etkisi.csv`). Aralık ve kapsam ölçümü `docs/KIRA_DENEYI.md` içindedir.
- Gıda fiyatları 16 il örnekleminin ortancasıdır (il bazında değil); il farkı BSGP gıda endeksinden gelir. Ekmek yalnızca
  paketli dilimli ekmektir (halk ekmeği değil, yukarı yanlı), marul kg fiyatı baş ağırlığı varsayımına dayanır
  (`docs/GIDA_FIYATI.md`).
- **Türk-İş ±%25 ölçütü sağlanmıyor.** Ankara oranı 0,673 (-%32,7); önceden konan ±%25 eşiği gevşetilmedi. Sonuç dışarıdan
  doğrulanmadı sayılmalıdır; bu durum `tests/test_hesapla.py::test_turkis_esik_yuzde25_disaridan_dogrulanmadi` (xfail, strict)
  ile kalıcı ve görünürdür. Duyarlılık senaryolarının hiçbiri eşiğe ulaştırmaz (en yüksek 0,738).
- **Gelirle ilişkili girdi.** Göreli kalemlerin oranları (Ankara ara toplamının yaklaşık %30'u) gelire göre sıralı 2. %20
  grubunun fiili harcama paylarından gelir; dilim seçimi sonucu oynatır (1.+2. %20 ortalamasıyla Ankara -%2,7). Gerekçe:
  `docs/SEPET_YONTEMI.md` 6.2a.
- Brüt, 12 ay aynı maaş (zam yok) varsayar; engelli indirimi ve benzeri özel durumlar yok.
- BSGP 2025 değerleri 2024 saha çalışmasının TÜFE ile ileri çekilmesidir; il farkı deseni 2024'ten gelir. BSGP hem
  hesapta (gıda ve göreli kalemler) hem karşılaştırmada kullanıldığı için BSGP sıra ilişkisi kısmen bağımsız değildir.
- SGK karşılaştırması 2025 yılı kazancıdır, hesap 2026'dır (yıl farkı, oran yukarı yanlı).
