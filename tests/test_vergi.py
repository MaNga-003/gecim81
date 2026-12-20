"""gecim81.vergi testleri (2026 brütleştirme).

Her kontrol bir sayıya bağlıdır: resmi asgari ücret neti, araştırma raporundaki 50.000 TL örneği,
gidiş-dönüş hatası, monotonluk. Beklenen değerler config/vergi_2026.yaml 'dogrulama' bölümünden ve
docs/ARASTIRMA.md Bölüm 2.4'ten gelir.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from gecim81 import vergi  # noqa: E402

P = vergi.parametreler()
ASGARI_BRUT = P["asgari_ucret"]["brut_aylik"]
ASGARI_NET = P["asgari_ucret"]["net_aylik_resmi"]
TAVAN = P["sgk_isci"]["tavan_aylik"]
DOG = P["dogrulama"]


def test_parametreler_arastirma_raporuyla_ayni():
    """Config, docs/ARASTIRMA.md 2.4 tablosundaki sayılarla birebir aynı olmalı."""
    assert ASGARI_BRUT == 33030 and ASGARI_NET == 28075.5
    assert P["sgk_isci"]["sgk_orani"] == 0.14 and P["sgk_isci"]["issizlik_orani"] == 0.01
    assert TAVAN == 297270 == 9 * ASGARI_BRUT
    assert [(d["ust_sinir"], d["oran"]) for d in P["gelir_vergisi"]["dilimler"]] == [
        (190000, 0.15), (400000, 0.20), (1500000, 0.27), (5300000, 0.35), (None, 0.40)]
    assert P["damga_vergisi"]["oran"] == 0.00759


def test_asgari_ucret_her_ay_resmi_net():
    t = vergi.bordro_yil(ASGARI_BRUT)
    assert list(t.columns) == vergi.BORDRO_SUTUNLARI
    assert len(t) == 12
    assert t["net"].to_numpy() == pytest.approx(ASGARI_NET, abs=0.01)
    assert vergi.yillik_ortalama_net(ASGARI_BRUT) == pytest.approx(ASGARI_NET, abs=0.01)
    # Asgari ücretli fiilen sadece SGK + işsizlik öder: gelir ve damga vergisi istisnayla sıfırlanır.
    assert (t["gv"] - t["gv_istisnasi"]).abs().max() < 1e-9
    assert (t["damga"] - t["damga_istisnasi"]).abs().max() < 1e-9


def test_ocak_istisnalari_ey_degerleri():
    t = vergi.bordro_yil(ASGARI_BRUT)
    assert t.loc[0, "gv_istisnasi"] == pytest.approx(P["asgari_ucret_istisnasi"]["ocak_gelir_vergisi_istisnasi_ey"], abs=0.01)
    assert t.loc[0, "damga_istisnasi"] == pytest.approx(P["asgari_ucret_istisnasi"]["ocak_damga_vergisi_istisnasi_ey"], abs=0.01)


def test_istisna_yilin_ikinci_yarisinda_buyur():
    """Asgari ücretin kümülatif matrahı Temmuz'da 190.000 TL'yi aşar; istisna %20 dilimle büyür."""
    t = vergi.bordro_yil(50000)
    ist = t["gv_istisnasi"].to_numpy()
    assert ist[:6] == pytest.approx(ist[0], abs=0.02)
    assert ist[6] > ist[0] + 300          # Temmuz: kısmen %20
    assert ist[7] > ist[6] + 1000         # Ağustos: tamamı %20
    assert ist[7] == pytest.approx(0.20 * ASGARI_NET, abs=0.01)  # 28.075,5 x %20 = 5.615,10


def test_50000_brut_yillik_ortalama_net():
    """Rapordaki 50.000 TL örneği: Ocak 40.207,52, Aralık 36.511,30, yıllık ortalama 38.844,63 (±0,05).

    Fark açıklaması: rapor değerleri kuruşa yuvarlanmış yazılmıştır (Ocak, Aralık ve ortalama ayrı yuvarlanmış).
    Bu modül yuvarlamadan hesaplar: ortalama 38.844,631 çıkar, rapordan 0,001 TL sapar. Sapmanın tek nedeni
    yuvarlamadır; vergi mantığı (kümülatif matrah, ay ay büyüyen asgari ücret istisnası) aynıdır.
    """
    t = vergi.bordro_yil(50000)
    assert t.loc[0, "net"] == pytest.approx(DOG["brut_50000_ocak_net"], abs=0.01)
    assert t.loc[11, "net"] == pytest.approx(DOG["brut_50000_aralik_net"], abs=0.01)
    ort = vergi.yillik_ortalama_net(50000)
    assert ort == pytest.approx(DOG["brut_50000_yillik_ortalama_net"], abs=0.05)
    assert abs(ort - DOG["brut_50000_yillik_ortalama_net"]) < 0.01  # gerçekte yaklaşık 0,001


def test_ocak_neti_12_ay_sabit_almak_neti_dusuk_gosterir():
    """Kümülatif vergi tuzağı: Ocak neti ortalamadan yüksek, Aralık düşük (rapor 2.4)."""
    t = vergi.bordro_yil(50000)
    assert t.loc[0, "net"] > t["net"].mean() > t.loc[11, "net"]


def test_kumulatif_matrah_ve_bordro_tutarliligi():
    t = vergi.bordro_yil(75000)
    assert t["kumulatif_matrah"].iloc[-1] == pytest.approx(12 * t["matrah"].iloc[0])
    assert t["gv"].sum() == pytest.approx(vergi.gelir_vergisi_kumulatif(t["kumulatif_matrah"].iloc[-1]))
    yeniden = (t["brut"] - t["sgk"] - t["issizlik"] - (t["gv"] - t["gv_istisnasi"])
               - (t["damga"] - t["damga_istisnasi"]))
    assert (yeniden - t["net"]).abs().max() < 1e-9


@pytest.mark.parametrize("matrah,beklenen", [
    (190000, 28500.0),
    (400000, 28500.0 + 210000 * 0.20),
    (1500000, 28500.0 + 42000 + 1100000 * 0.27),
    (5300000, 28500.0 + 42000 + 297000 + 3800000 * 0.35),
    (6000000, 28500.0 + 42000 + 297000 + 1330000 + 700000 * 0.40),
])
def test_gelir_vergisi_dilim_sinirlari(matrah, beklenen):
    assert vergi.gelir_vergisi_kumulatif(matrah) == pytest.approx(beklenen, abs=0.01)


def test_sgk_tavani():
    t = vergi.bordro_yil(TAVAN * 2)
    assert t["sgk"].iloc[0] == pytest.approx(TAVAN * 0.14)
    assert t["issizlik"].iloc[0] == pytest.approx(TAVAN * 0.01)
    assert t["damga"].iloc[0] == pytest.approx(TAVAN * 2 * 0.00759)  # damga tavandan etkilenmez


# gidiş-dönüş: asgari ücret altı, asgari ücret, dilim geçişleri, SGK tavanı üstü
GIDIS_DONUS_NETLERI = [
    10000.0, 20000.0, 28075.5, 30000.0, 38844.63, 45000.0, 60000.0, 120000.0, 250000.0, 400000.0,
]


@pytest.mark.parametrize("hedef", GIDIS_DONUS_NETLERI)
def test_gidis_donus_net_brut_net(hedef):
    brut = vergi.brutlestir(hedef)
    assert abs(vergi.yillik_ortalama_net(brut) - hedef) <= 0.01


def test_gidis_donus_kapsami():
    """10 değerin gerçekten asgari ücret altını, dilim geçişini ve SGK tavanı üstünü kapsadığını ölçer."""
    brutler = [vergi.brutlestir(h) for h in GIDIS_DONUS_NETLERI]
    assert sum(b < ASGARI_BRUT for b in brutler) >= 2
    assert sum(b > TAVAN for b in brutler) >= 1
    # %15 -> %20 -> %27 dilim geçişi (yıllık matrah 190.000, 400.000 aşılıyor): farklı dilim sayısı
    sonuncular = {int(np.searchsorted([190000, 400000, 1500000, 5300000],
                                      vergi.bordro_yil(b)["kumulatif_matrah"].iloc[-1])) for b in brutler}
    assert len(sonuncular) >= 3


def test_brutlestir_asgari_ucret_resmi_brut():
    assert vergi.brutlestir(ASGARI_NET) == pytest.approx(ASGARI_BRUT, abs=0.02)


def test_brutlestir_sifir_ve_gecersiz():
    assert vergi.brutlestir(0) == 0.0
    with pytest.raises(vergi.VergiHatasi):
        vergi.brutlestir(-1)
    with pytest.raises(vergi.VergiHatasi):
        vergi.bordro_yil(-5)


def test_monotonluk_1000_nokta():
    """Brüt arttıkça yıllık ortalama net azalmaz (0 - 700.000 TL, 1.000 nokta; tavan ve tüm dilimleri kapsar)."""
    brutler = np.linspace(0, 700000, 1000)
    netler = np.array([vergi.yillik_ortalama_net(b) for b in brutler])
    assert (np.diff(netler) >= -1e-9).all()
    assert (netler <= brutler + 1e-9).all()
    # Net sabit kalmaz: her adımda kesin artar (en düşük marjinal net oranı ~%59)
    assert (np.diff(netler) > 0).all()


def test_isveren_maliyeti():
    assert vergi.isveren_maliyeti(ASGARI_BRUT) == pytest.approx(40214.03, abs=0.01)  # EY, rapor 2.4
    assert vergi.isveren_maliyeti(ASGARI_BRUT, oran=P["sgk_isveren"]["tesviksiz_oran"]) == pytest.approx(
        ASGARI_BRUT * 1.2375)
    assert P["sgk_isveren"]["varsayilan_oran"] == 0.2175
