"""gecim81.rapor testleri: rapor geçici klasöre üretilir (docs/SONUC_RAPORU.md'ye ve cikti/'ya yazılmaz)."""
from __future__ import annotations

import re
import shutil

import pandas as pd
import pytest

from gecim81 import CIKTI_DIZINI, rapor

MAAS = CIKTI_DIZINI / "maas_81_il.csv"
pytestmark = pytest.mark.skipif(not MAAS.exists(), reason="cikti/maas_81_il.csv yok (önce hesapla)")

ISTEGE_BAGLI = ["kalem_dokumu.csv", "duyarlilik.csv", "isinma_etkisi.csv", "kira_secim.json",
                "kira_modeli_etkisi.csv", "kucuk_daire_etkisi.csv"]


def _kopya(hedef, atla=()):
    """Gerçek çıktı dosyalarının geçici kopyası (rapor yalnızca bu kopyayı okur)."""
    hedef.mkdir(parents=True, exist_ok=True)
    for ad in ["maas_81_il.csv", *ISTEGE_BAGLI]:
        if ad in atla:
            continue
        kaynak = CIKTI_DIZINI / ad
        if kaynak.exists():
            shutil.copy(kaynak, hedef / ad)
    return hedef


def _uret(tmp_path, atla=(), docs=None, **kw):
    cikti = _kopya(tmp_path / "cikti", atla)
    docs = docs or (tmp_path / "docs")
    docs.mkdir(parents=True, exist_ok=True)
    cikti_md = tmp_path / "SONUC.md"
    rc = rapor.main(["--cikti", str(cikti_md), "--cikti-dizin", str(cikti), "--docs-dizin", str(docs)]
                    + sum([[f"--{k.replace('_', '-')}", v] for k, v in kw.items()], []))
    assert rc == 0
    return cikti_md.read_text(encoding="utf-8")


def _tablo_satirlari(metin: str, baslik: str) -> list[list[str]]:
    """'## <baslik...>' bölümündeki ilk Markdown tablosunun veri satırları (hücre listesi)."""
    govde = metin.split(baslik, 1)[1]
    satirlar = []
    basladi = False
    for s in govde.splitlines():
        if s.startswith("|"):
            basladi = True
            hucre = [c.strip() for c in s.strip().strip("|").split("|")]
            if not set("".join(hucre)) <= set("-"):
                satirlar.append(hucre)
        elif basladi:
            break
    return satirlar[1:]   # başlık satırı atıldı


def test_81_satirlik_tablo_var(tmp_path):
    metin = _uret(tmp_path)
    satirlar = _tablo_satirlari(metin, "## 3.")
    assert len(satirlar) == 81
    # nete göre büyükten küçüğe sıralı, sıra 1..81, plakalar eksiksiz
    sira = [int(s[0]) for s in satirlar]
    assert sira == list(range(1, 82))
    assert sorted(int(s[1]) for s in satirlar) == list(range(1, 82))
    net = [float(s[3].replace(".", "").replace(",", ".")) for s in satirlar]
    assert net == sorted(net, reverse=True)


def test_ankara_net_csv_ile_ayni(tmp_path):
    metin = _uret(tmp_path)
    m = pd.read_csv(MAAS)
    a = m[m["il"] == "Ankara"].iloc[0]
    satir = next(s for s in _tablo_satirlari(metin, "## 3.") if s[2] == "Ankara")
    # CSV'nin kendi 10 TL yuvarlı sütunuyla birebir (hesapla.py'nin yuvarlamasıyla aynı kural)
    assert satir[3] == rapor.tl(a["net_aylik_10"])
    assert satir[4] == rapor.tl(a["brut_aylik_10"])
    assert satir[5] == rapor.tl(a["isveren_maliyeti_10"])
    # yuvarlama kuralı: ham değerden yeniden türetilen = csv'deki
    assert float(rapor.yuvarla(a["net_aylik"])) == a["net_aylik_10"]
    # kalem payları bölümündeki net de aynı değer
    kalem = _tablo_satirlari(metin, "## 5.")
    assert kalem[-1][1] == f"**{rapor.tl(a['net_aylik_10'])}**"


def test_tum_il_degerleri_csv_ile_ayni(tmp_path):
    metin = _uret(tmp_path)
    m = pd.read_csv(MAAS).set_index("plaka")
    for s in _tablo_satirlari(metin, "## 3."):
        r = m.loc[int(s[1])]
        assert s[2] == r["il"]
        assert s[3] == rapor.tl(r["net_aylik_10"])
        assert s[6] == rapor.tl(float(rapor.yuvarla(r["kira"])))


def test_nan_yok(tmp_path):
    metin = _uret(tmp_path)
    assert not re.search(r"\bnan\b|\binf\b|\bNone\b", metin, flags=re.IGNORECASE)


def test_rakamlar_configden(tmp_path):
    """Asgari ücret ve Türk-İş tutarı config dosyalarından gelir, rapora elle yazılmaz."""
    import yaml
    from gecim81 import CONFIG_DIZINI
    metin = _uret(tmp_path)
    v = yaml.safe_load(open(CONFIG_DIZINI / "vergi_2026.yaml", encoding="utf-8"))
    k = yaml.safe_load(open(CONFIG_DIZINI / "karsilastirma.yaml", encoding="utf-8"))
    assert rapor.tl(v["asgari_ucret"]["net_aylik_resmi"], 2) in metin
    assert rapor.tl(k["turkis"]["bekar_calisan_yasama_maliyeti_tl"], 2) in metin
    # kaynak kodda sonuç sayısı sabiti yok
    kod = open(rapor.__file__, encoding="utf-8").read()
    assert "28.075" not in kod and "28075" not in kod and "50998" not in kod


def test_kucuk_daire_yoksa_bolum_yok_diye_yazar(tmp_path):
    metin = _uret(tmp_path, atla=("kucuk_daire_etkisi.csv",))
    bolum = metin.split("## 8.", 1)[1].split("## 9.", 1)[0]
    assert "uygulanmadı / çalışma yok" in bolum


def test_isteğe_bagli_dosyalar_yoksa_cokmez(tmp_path):
    """Yalnızca maas_81_il.csv varken de rapor üretilir; eksik bölümler 'çalışma yok' der."""
    metin = _uret(tmp_path, atla=tuple(ISTEGE_BAGLI))
    assert len(_tablo_satirlari(metin, "## 3.")) == 81
    for parca in ["kira_secim.json", "kira_modeli_etkisi.csv", "isinma_etkisi.csv", "kalem_dokumu.csv", "duyarlilik.csv"]:
        assert re.search(rf"{re.escape(parca)}\)?:? uygulanmadı / çalışma yok", metin), parca
    assert not re.search(r"\bnan\b", metin, flags=re.IGNORECASE)


def test_kucuk_daire_karari_ve_csv_varsa_rapora_girer(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "KUCUK_DAIRE_KIRA.md").write_text(
        "# Küçük daire kirası\n\nGiriş.\n\n## Karar\n\nDüzeltme uygulanmadı; gerekçe ölçülemedi.\n\n## Ayrıntı\n\nGizli satır.\n",
        encoding="utf-8")
    cikti = _kopya(tmp_path / "cikti")
    pd.DataFrame({"plaka": [6, 34], "il": ["Ankara", "İstanbul"], "net_fark_tl": [120.5, -40.0]}).to_csv(
        cikti / "kucuk_daire_etkisi.csv", index=False)
    cikti_md = tmp_path / "r.md"
    rapor.main(["--cikti", str(cikti_md), "--cikti-dizin", str(cikti), "--docs-dizin", str(docs)])
    metin = cikti_md.read_text(encoding="utf-8")
    bolum = metin.split("## 8.", 1)[1].split("## 9.", 1)[0]
    assert "Düzeltme uygulanmadı; gerekçe ölçülemedi." in bolum
    assert "Gizli satır" not in bolum
    assert "net_fark_tl" in bolum and "120,5" in bolum


def test_test_ozeti_parametresi(tmp_path):
    metin = _uret(tmp_path, test_ozeti="ÖRNEK-OZET 123 test geçti")
    assert "ÖRNEK-OZET 123 test geçti" in metin.split("## 11.", 1)[1]
    yok = _uret(tmp_path / "b")
    assert "Test özeti verilmedi" in yok


def test_maas_yoksa_net_hata(tmp_path):
    (tmp_path / "bos").mkdir()
    with pytest.raises(FileNotFoundError):
        rapor.uret(tmp_path / "bos", tmp_path)


def test_varsayilan_cikti_yolu_degismedi_ve_uretim_dosya_yazmaz(tmp_path):
    """Rapor docs/SONUC_RAPORU.md'ye yalnızca varsayılan çağrıda yazar; bu testler --cikti ile geçici klasöre yazdı."""
    assert rapor.RAPOR_YOLU.name == "SONUC_RAPORU.md" and rapor.RAPOR_YOLU.parent.name == "docs"
    once = {p: p.stat().st_mtime_ns for p in CIKTI_DIZINI.glob("*.csv")}
    rapor.uret()
    sonra = {p: p.stat().st_mtime_ns for p in CIKTI_DIZINI.glob("*.csv")}
    assert once == sonra
