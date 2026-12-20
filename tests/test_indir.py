"""gecim81.indir için ağ gerektirmeyen testler: config şeması, karşılaştırma mantığı, uygulama akışı."""
import copy
import datetime as dt
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from gecim81 import indir  # noqa: E402

BEKLENEN_HEDEFLER = {
    "tuik_bsgp_genel.xls", "tuik_bsgp_grup.xls", "tuik_hbs_bolge.xls", "tuik_hbs_gelir_dilimi.xls",
    "tuik_tufe_ortalama_fiyat.xlsx", "tuik_konut_mulkiyeti_2021.xls", "tuik_oda_sayisi_2021.xls",
    "tuik_isinma_yakiti_2021.xls", "sgk_yillik_2025_bolum1.xlsx", "hdx_il_ilce.xlsx",
    "tcmb_birim_kira.json", "tcmb_birim_satis_fiyati.json",
}


@pytest.fixture
def cfg():
    return indir.config_yukle()


# ---------------------------------------------------------------- config şeması
def test_gercek_config_gecerli(cfg):
    assert indir.config_dogrula(cfg) == []


def test_config_hedefleri_ham_dosya_adlariyla_ayni(cfg):
    assert {k["hedef"] for k in cfg["kaynaklar"]} == BEKLENEN_HEDEFLER


def test_config_turu_hedef_uzantisiyla_uyumlu(cfg):
    for k in cfg["kaynaklar"]:
        assert k["hedef"].endswith("." + k["tur"])


def test_config_tuik_tablo_kimlikleri_arastirma_raporundaki_baglantilardan(cfg):
    metin = (KOK / "docs" / "ARASTIRMA.md").read_text(encoding="utf-8")
    for k in cfg["kaynaklar"]:
        # tüfe ortalama fiyat tablosunun kimliği rapor sonundaki köprü listesinde yok (ilk indirmeden alındı)
        if "veriportali.tuik.gov.tr" in k["url"] and k["ad"] != "tuik_tufe_ortalama_fiyat":
            assert k["url"] in metin, k["ad"]
        if k["yontem"] == "tcmb_evds":
            assert k["portlet_id"] in metin, k["ad"]


def test_config_tcmb_portlet_kimlikleri(cfg):
    kimlik = {k["ad"]: k["portlet_id"] for k in cfg["kaynaklar"] if k["yontem"] == "tcmb_evds"}
    assert kimlik == {"tcmb_birim_kira": "Njk5NDEzNTFjNjAxMWY0MDU2MDdmZjJm",
                      "tcmb_birim_satis_fiyati": "Njk3OWZjOTJjYmJhMzQwMGNjZmMzNGRh"}


def _kaynak(cfg, ad):
    return next(k for k in cfg["kaynaklar"] if k["ad"] == ad)


@pytest.mark.parametrize("bozucu, parca", [
    (lambda c: c["kaynaklar"].append(copy.deepcopy(c["kaynaklar"][0])), "tekrar"),
    (lambda c: c["kaynaklar"][0].update(yontem="ftp"), "yontem"),
    (lambda c: c["kaynaklar"][0].update(url="http://x"), "https"),
    (lambda c: c["kaynaklar"][0].update(hedef="alt/dosya.xls"), "hedef"),
    (lambda c: c["kaynaklar"][0].update(hedef="x.xlsx"), "uzantı"),
    (lambda c: c["kaynaklar"][0].update(tur="pdf"), "tur"),
    (lambda c: _kaynak(c, "sgk_yillik_2025_bolum1").pop("zip_uye_deseni"), "zip_uye_deseni"),
    (lambda c: _kaynak(c, "sgk_yillik_2025_bolum1").update(zip_uye_deseni="(["), "regex"),
    (lambda c: _kaynak(c, "hdx_il_ilce").pop("kaynak_adi"), "kaynak_adi"),
    (lambda c: _kaynak(c, "tcmb_birim_kira").pop("portlet_id"), "portlet_id"),
    (lambda c: _kaynak(c, "tcmb_birim_kira").update(baslangic="2018-01-01"), "baslangic"),
    (lambda c: c["genel"].update(bekleme_sn=-1), "bekleme_sn"),
    (lambda c: c["genel"].pop("kullanici_araci"), "kullanici_araci"),
    (lambda c: c.pop("kaynaklar"), "kaynaklar"),
])
def test_config_bozuklari_yakalanir(cfg, bozucu, parca):
    c = copy.deepcopy(cfg)
    bozucu(c)
    hatalar = indir.config_dogrula(c)
    assert hatalar, "bozuk config geçerli sayıldı"
    assert any(parca in h for h in hatalar), (parca, hatalar)


def test_genel_ayarlar_kibar(cfg):
    g = cfg["genel"]
    assert g["bekleme_sn"] >= 1.0
    assert g["kullanici_araci"].startswith("Mozilla/5.0")
    for yasak in ("@", "burak", "claude", "python-requests"):
        assert yasak not in g["kullanici_araci"].lower()
    assert g["robots_uy"] is True


# ---------------------------------------------------------------- TCMB özet / karşılaştırma
def _tcmb(satirlar):
    return {"totalCount": len(satirlar), "items": satirlar}


def _satir(t, tr=10.0, **iller):
    d = {"Tarih": t, "TP_BK_TR": str(tr)}
    d.update({f"TP_BK_{k}": v for k, v in iller.items()})
    return d


def test_ceyrek_anahtari():
    assert indir.ceyrek_anahtari("2026-3Ç") == (2026, 3)
    assert indir.ceyrek_anahtari("2018-Q1") == (2018, 1)
    assert indir.ceyrek_anahtari("2026-3") == (2026, 3)
    assert indir.ceyrek_anahtari("abc") is None
    assert indir.ceyrek_anahtari("2025-4Ç") > indir.ceyrek_anahtari("2025-2Ç")


def test_tcmb_ozet_tr_haric_il_sayar():
    v = _tcmb([_satir("2025-4Ç", A="1", B=None, C="3"), _satir("2026-1Ç", A="2", B=None, C=None)])
    o = indir.tcmb_ozet(v)
    assert o == {"satir_sayisi": 2, "seri_sayisi": 4, "il_sayisi": 2, "son_ceyrek": "2026-1Ç",
                 "son_ceyrekte_dolu_il": 1}


def test_tcmb_son_ceyrek_satir_sirasindan_bagimsiz():
    v = _tcmb([_satir("2026-1Ç", A="1"), _satir("2025-4Ç", A="1")])
    assert indir.tcmb_ozet(v)["son_ceyrek"] == "2026-1Ç"


def test_tcmb_karsilastir_gerilemeler():
    eski = indir.tcmb_ozet(_tcmb([_satir("2026-1Ç", A="1", B="2"), _satir("2026-2Ç", A="1", B="2")]))
    iyi = indir.tcmb_ozet(_tcmb([_satir("2026-1Ç", A="1", B="2"), _satir("2026-2Ç", A="1", B="2"),
                                 _satir("2026-3Ç", A="1", B="2")]))
    assert indir.tcmb_karsilastir(eski, iyi) == []
    geri = indir.tcmb_ozet(_tcmb([_satir("2026-1Ç", A="1", B="2")]))
    u = indir.tcmb_karsilastir(eski, geri)
    assert any("son çeyrek geriledi" in x for x in u)
    assert any("satır" in x for x in u)
    az_il = indir.tcmb_ozet(_tcmb([_satir("2026-1Ç", A="1"), _satir("2026-2Ç", A="1")]))
    assert any("il sayısı azaldı" in x for x in indir.tcmb_karsilastir(eski, az_il))


def test_tcmb_icerik_esit_bicim_farklarini_gormezden_gelir():
    a = _tcmb([{"Tarih": "2026-3Ç", "TP_BK_TR": "11.11", "TP_BK_A": None}])
    b = _tcmb([{"Tarih": "2026-3Ç", "TP_BK_TR": "11.110", "TP_BK_A": None, "UNIXTIME": {"x": 1}}])
    assert indir.tcmb_icerik_esit(a, b)
    c = _tcmb([{"Tarih": "2026-3Ç", "TP_BK_TR": "11.12", "TP_BK_A": None}])
    assert not indir.tcmb_icerik_esit(a, c)
    assert not indir.tcmb_icerik_esit(a, _tcmb([]))


def test_binlik_ayracli_deger_esit():
    a = _tcmb([{"Tarih": "2026-3Ç", "TP_BIRIMFIYAT_TR": "53,847.60"}])
    b = _tcmb([{"Tarih": "2026-3Ç", "TP_BIRIMFIYAT_TR": "53847.6"}])
    assert indir.tcmb_icerik_esit(a, b)


def test_evds_api_normallestir():
    y = {"totalCount": 2, "items": [
        {"Tarih": "2018-1", "TP_BK_TR": "11.11", "UNIXTIME": {"$numberLong": "1"}},
        {"Tarih": "2018-Q2", "TP_BK_TR": "12.0", "UNIXTIME": {"$numberLong": "2"}}]}
    n = indir.evds_api_normallestir(y)
    assert [s["Tarih"] for s in n["items"]] == ["2018-1Ç", "2018-2Ç"]
    assert all("UNIXTIME" not in s for s in n["items"])
    assert n["totalCount"] == 2


def test_gercek_tcmb_dosyalari_ozeti():
    for ad, onek in (("tcmb_birim_kira.json", "TP_BK_"), ("tcmb_birim_satis_fiyati.json", "TP_BIRIMFIYAT_")):
        yol = indir.HAM_DIZIN / ad
        if not yol.exists():
            pytest.skip(f"{ad} yok")
        v = json.loads(yol.read_text(encoding="utf-8"))
        o = indir.tcmb_ozet(v)
        assert o["il_sayisi"] >= 70
        assert indir.ceyrek_anahtari(o["son_ceyrek"]) >= (2026, 3)
        assert o["satir_sayisi"] >= 35
        assert any(k.startswith(onek) for k in v["items"][0])


# ---------------------------------------------------------------- yardımcı çözümleyiciler
def test_evds_seri_kodlari_ve_govde():
    portlet = {"chartSettings": json.dumps([{"codes": "TP_BK_TR#TP_BK_ISTANBUL#TP_BIRIMFIYAT_ANK#"}])}
    seriler = indir.evds_seri_kodlari(portlet)
    assert seriler == ["TP.BK.TR", "TP.BK.ISTANBUL", "TP.BIRIMFIYAT.ANK"]
    g = indir.evds_istek_govdesi(seriler, "01-01-2018", "01-12-2026", 6)
    assert g["series"] == "TP.BK.TR-TP.BK.ISTANBUL-TP.BIRIMFIYAT.ANK"
    assert g["aggregationTypes"] == "avg-avg-avg" and g["formulas"] == "0-0-0"
    assert g["frequency"] == "6" and g["type"] == "json" and g["yon"] is None
    json.dumps(g)  # serileştirilebilir


def test_evds_govde_eski_istek_ornegiyle_ayni_alanlar():
    ornek = Path("C:/Users/burak/AppData/Local/Temp/claude/s/032741774883/scratchpad/dl/"
                 "resmi-fiyat-dogrulama/rent_req.json")
    if not ornek.exists():
        pytest.skip("örnek istek dosyası yok")
    o = json.loads(ornek.read_text(encoding="utf-8"))
    g = indir.evds_istek_govdesi(o["series"].split("-"), o["startDate"], o["endDate"], int(o["frequency"]))
    assert g == o


def test_evds_bos_portlet_hata():
    with pytest.raises(indir.IndirmeHatasi):
        indir.evds_seri_kodlari({"chartSettings": json.dumps([{"codes": ""}])})


def test_ay_basi():
    assert indir.ay_basi(dt.date(2026, 12, 20)) == "01-12-2026"
    assert indir.ay_basi(dt.date(2027, 3, 5)) == "01-03-2027"


def test_zip_uyesi_sec_gercek_sgk_adlari(cfg):
    adlar = ["YILLIK BÖLÜM 1 Sigortalı ve İş Yeri İstatistikleri_2025.xlsx",
             "YILLIK BÖLÜM 2 Aylık ve Gelir Alan İstatistikleri _2025.xlsx",
             "YILLIK BÖLÜM 3-1 İş Kazası ve Meslek Hastalığı İstatistikleri -(4a)-2025.xlsx",
             "YILLIK BÖLÜM 3-2 İş Kazası ve Meslek Hastalığı İstatistikleri -(4b)-2025.xlsx",
             "YILLIK BÖLÜM 4 Hastalık İstatistikleri_2025.xlsx"]
    desen = _kaynak(cfg, "sgk_yillik_2025_bolum1")["zip_uye_deseni"]
    assert indir.zip_uyesi_sec(adlar, desen) == adlar[0]
    with pytest.raises(indir.IndirmeHatasi):
        indir.zip_uyesi_sec(adlar[1:], desen)
    with pytest.raises(indir.IndirmeHatasi):
        indir.zip_uyesi_sec(adlar + ["BÖLÜM 1 kopya.xlsx"], desen)


def test_hdx_kaynak_url():
    paket = {"result": {"resources": [
        {"name": "a.zip", "download_url": "https://x/a.zip"},
        {"name": "tur_admin_boundaries.xlsx", "download_url": "https://x/b.xlsx"}]}}
    assert indir.hdx_kaynak_url(paket, "tur_admin_boundaries.xlsx") == "https://x/b.xlsx"
    with pytest.raises(indir.IndirmeHatasi):
        indir.hdx_kaynak_url(paket, "yok.xlsx")


# ---------------------------------------------------------------- içerik doğrulaması
def _xlsx_bayt():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("[Content_Types].xml", "<x/>")
    return b.getvalue()


def _xlsx_bayt_buyuk():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("[Content_Types].xml", "<x/>")
        z.writestr("xl/dolgu.bin", bytes(range(256)) * 1000)
    return b.getvalue()


def test_icerik_dogrula_html_hata_sayfasini_reddeder():
    html = b"<html><body>Error</body></html>" * 500
    for tur in ("xls", "xlsx", "json"):
        assert indir.icerik_dogrula({"tur": tur, "yontem": "dogrudan", "min_boyut_bayt": 10}, html)


def test_icerik_dogrula_gecerli_ve_kucuk():
    assert indir.icerik_dogrula({"tur": "xls"}, bytes.fromhex("D0CF11E0A1B11AE1") + b"0" * 100) == []
    assert indir.icerik_dogrula({"tur": "xlsx"}, _xlsx_bayt()) == []
    assert indir.icerik_dogrula({"tur": "xlsx", "min_boyut_bayt": 10 ** 6}, _xlsx_bayt())
    assert indir.icerik_dogrula({"tur": "xls"}, b"")
    assert indir.icerik_dogrula({"tur": "xlsx"}, b"PK" + b"0" * 50)


def test_icerik_dogrula_tcmb_il_esigi():
    k = {"tur": "json", "yontem": "tcmb_evds", "min_il_sayisi": 3}
    az = json.dumps(_tcmb([_satir("2026-3Ç", A="1", B="2")])).encode()
    cok = json.dumps(_tcmb([_satir("2026-3Ç", A="1", B="2", C="3")])).encode()
    assert any("il sayısı" in h for h in indir.icerik_dogrula(k, az))
    assert indir.icerik_dogrula(k, cok) == []
    assert indir.icerik_dogrula(k, b'{"items": []}')


# ---------------------------------------------------------------- dosya karşılaştırma
def test_sha256(tmp_path):
    p = tmp_path / "a.bin"
    p.write_bytes(b"abc")
    assert indir.sha256_dosya(p) == indir.sha256_bayt(b"abc") == \
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_karsilastir_durumlari(tmp_path):
    eski, yeni = tmp_path / "e.json", tmp_path / "y.json"
    e = _tcmb([_satir("2026-2Ç", A="1", B="2")])
    eski.write_text(json.dumps(e), encoding="utf-8")
    assert indir.karsilastir("json", None, yeni_yaz(yeni, e))["durum"] == "yeni_dosya"
    assert indir.karsilastir("json", eski, yeni_yaz(yeni, e))["durum"] == "ayni"
    # bayt farkı (boşluklu yazım) ama aynı veri
    yeni.write_text(json.dumps(e, indent=2), encoding="utf-8")
    assert indir.karsilastir("json", eski, yeni)["durum"] == "ayni_icerik"
    # yeni çeyrek eklendi
    y = _tcmb(e["items"] + [_satir("2026-3Ç", A="3", B="4")])
    s = indir.karsilastir("json", eski, yeni_yaz(yeni, y))
    assert s["durum"] == "degismis" and s["uyarilar"] == []
    assert s["eski_ozet"]["son_ceyrek"] == "2026-2Ç" and s["yeni_ozet"]["son_ceyrek"] == "2026-3Ç"
    # çeyrek kaybı
    s = indir.karsilastir("json", yeni, yeni_yaz(tmp_path / "z.json", e))
    assert s["durum"] == "gerileme" and s["uyarilar"]


def yeni_yaz(yol, veri):
    yol.write_text(json.dumps(veri), encoding="utf-8")
    return yol


def test_karsilastir_xlsx_icerik_ayni_bayt_farkli(tmp_path):
    import pandas as pd
    a, b, c = tmp_path / "a.xlsx", tmp_path / "b.xlsx", tmp_path / "c.xlsx"
    df = pd.DataFrame({"x": [1, 2], "y": ["a", "b"]})
    df.to_excel(a, index=False)
    df.to_excel(b, index=False)
    df.assign(x=[1, 3]).to_excel(c, index=False)
    assert indir.tablo_icerik_esit(a, b) is True
    assert indir.tablo_icerik_esit(a, c) is False
    assert indir.karsilastir("xlsx", a, c)["durum"] == "degismis"
    assert indir.tablo_icerik_esit(a, tmp_path / "yok.xlsx") is None


# ---------------------------------------------------------------- uygulama akışı (sahte istemci)
class SahteYanit:
    def __init__(self, icerik):
        self.content = icerik

    def json(self):
        return json.loads(self.content.decode("utf-8"))


class SahteIstemci:
    """Ağ yerine {url: bayt} sözlüğünden yanıt verir; 'POST' için gövdeyi kaydeder."""

    def __init__(self, yanitlar):
        self.yanitlar = yanitlar
        self.istekler = []

    def istek(self, yontem, url, **kw):
        self.istekler.append((yontem, url, kw))
        if url not in self.yanitlar:
            raise indir.IndirmeHatasi(f"HTTP 404 ({url})")
        y = self.yanitlar[url]
        return SahteYanit(y() if callable(y) else y)


def _mini_cfg(cfg):
    c = copy.deepcopy(cfg)
    c["kaynaklar"] = [k for k in c["kaynaklar"] if k["ad"] in ("tuik_bsgp_genel", "tcmb_birim_kira")]
    return c


def _tcmb_bayt(n_iller, son="2026-3Ç"):
    satir = {"Tarih": son, "TP_BK_TR": "1"}
    satir.update({f"TP_BK_IL{i}": "2" for i in range(n_iller)})
    return json.dumps(_tcmb([satir])).encode()


def _portlet(cfg):
    kodlar = "#".join(["TP_BK_TR"] + [f"TP_BK_IL{i}" for i in range(3)])
    return json.dumps({"chartSettings": json.dumps([{"codes": kodlar}])}).encode()


XLS = bytes.fromhex("D0CF11E0A1B11AE1") + b"yeni-icerik" * 2000


def _kur(tmp_path, cfg, xls_yeni=XLS, tcmb_yeni=None):
    c = _mini_cfg(cfg)
    for k in c["kaynaklar"]:
        k["min_il_sayisi"] = 3
        k["min_boyut_bayt"] = 100
    ham = tmp_path / "ham"
    ham.mkdir()
    (ham / "tuik_bsgp_genel.xls").write_bytes(bytes.fromhex("D0CF11E0A1B11AE1") + b"eski" * 5000)
    (ham / "tcmb_birim_kira.json").write_bytes(_tcmb_bayt(3, "2026-2Ç"))
    kira = next(k for k in c["kaynaklar"] if k["ad"] == "tcmb_birim_kira")
    genel = next(k for k in c["kaynaklar"] if k["ad"] == "tuik_bsgp_genel")
    ist = SahteIstemci({
        genel["url"]: xls_yeni,
        kira["url"]: _portlet(cfg),
        kira["veri_url"]: tcmb_yeni if tcmb_yeni is not None else _tcmb_bayt(3, "2026-3Ç"),
    })
    return c, ham, ist


def test_uygulamadan_dosyalara_dokunulmaz(tmp_path, cfg):
    c, ham, ist = _kur(tmp_path, cfg)
    once = {p.name: p.read_bytes() for p in ham.iterdir()}
    sonuc = indir.calistir(c, uygula=False, ham=ham, ist=ist, ortam={}, bugun=dt.date(2026, 12, 20))
    assert {s["ad"]: s["durum"] for s in sonuc} == {"tuik_bsgp_genel": "degismis", "tcmb_birim_kira": "degismis"}
    assert {p.name: p.read_bytes() for p in ham.iterdir() if p.is_file()} == once
    assert (ham / "_yeni" / "tuik_bsgp_genel.xls").read_bytes() == XLS
    assert not (ham / "manifest.json").exists()
    mf = json.loads((ham / "_yeni" / "manifest_yeni.json").read_text(encoding="utf-8"))
    g = mf["kaynaklar"]["tuik_bsgp_genel"]
    assert g["sha256"] == indir.sha256_bayt(XLS) and g["url"].startswith("https://") and g["indirme_zamani"]
    assert not (ham / "_onceki").exists()


def test_tcmb_govdesi_dogru_gonderilir(tmp_path, cfg):
    c, ham, ist = _kur(tmp_path, cfg)
    indir.calistir(c, secim=["tcmb_birim_kira"], ham=ham, ist=ist, ortam={}, bugun=dt.date(2026, 12, 20))
    post = [i for i in ist.istekler if i[0] == "POST"]
    assert len(post) == 1
    govde = post[0][2]["json"]
    assert govde["series"] == "TP.BK.TR-TP.BK.IL0-TP.BK.IL1-TP.BK.IL2"
    assert govde["startDate"] == "01-01-2018" and govde["endDate"] == "01-12-2026" and govde["frequency"] == "6"
    assert post[0][2]["headers"]["Referer"].startswith("https://evds3.tcmb.gov.tr/charts/portlet/")


def test_uygula_eskiyi_onceki_altina_tasir_ve_manifest_yazar(tmp_path, cfg):
    c, ham, ist = _kur(tmp_path, cfg)
    eski_xls = (ham / "tuik_bsgp_genel.xls").read_bytes()
    sonuc = indir.calistir(c, uygula=True, ham=ham, ist=ist, ortam={}, bugun=dt.date(2026, 12, 20))
    assert all(s["uygulandi"] for s in sonuc)
    assert (ham / "tuik_bsgp_genel.xls").read_bytes() == XLS
    arsiv = list((ham / "_onceki").iterdir())
    assert len(arsiv) == 1 and (arsiv[0] / "tuik_bsgp_genel.xls").read_bytes() == eski_xls
    assert (arsiv[0] / "tcmb_birim_kira.json").exists()
    assert not (ham / "_yeni" / "tuik_bsgp_genel.xls").exists()
    mf = json.loads((ham / "manifest.json").read_text(encoding="utf-8"))
    assert mf["kaynaklar"]["tuik_bsgp_genel"]["sha256"] == indir.sha256_bayt(XLS)
    assert mf["kaynaklar"]["tcmb_birim_kira"]["ozet"]["son_ceyrek"] == "2026-3Ç"
    assert mf["kaynaklar"]["tcmb_birim_kira"]["sha256"] == indir.sha256_dosya(ham / "tcmb_birim_kira.json")


def test_ayni_dosya_uygulanmaz(tmp_path, cfg):
    c, ham, ist = _kur(tmp_path, cfg, xls_yeni=None)
    ist.yanitlar[c["kaynaklar"][0]["url"]] = (ham / "tuik_bsgp_genel.xls").read_bytes()
    sonuc = indir.calistir(c, secim=["tuik_bsgp_genel"], uygula=True, ham=ham, ist=ist)
    assert sonuc[0]["durum"] == "ayni" and sonuc[0]["uygulandi"] is False
    assert not (ham / "_onceki").exists()


def test_tcmb_gerileme_uygulanmaz_zorlaysa_uygulanir(tmp_path, cfg):
    gerilemis = _tcmb_bayt(1, "2026-1Ç")  # hem çeyrek hem il sayısı geriler
    c, ham, ist = _kur(tmp_path, cfg, tcmb_yeni=gerilemis)
    for k in c["kaynaklar"]:
        k["min_il_sayisi"] = 1
        k["min_boyut_bayt"] = 10
    eski = (ham / "tcmb_birim_kira.json").read_bytes()
    s = indir.calistir(c, secim=["tcmb_birim_kira"], uygula=True, ham=ham, ist=ist, ortam={})[0]
    assert s["durum"] == "gerileme" and s["uygulandi"] is False and s["uyarilar"]
    assert (ham / "tcmb_birim_kira.json").read_bytes() == eski
    mf = json.loads((ham / "manifest.json").read_text(encoding="utf-8"))
    assert "uygulanmadı" in mf["kaynaklar"]["tcmb_birim_kira"]["not"]
    s = indir.calistir(c, secim=["tcmb_birim_kira"], uygula=True, zorla=True, ham=ham, ist=ist, ortam={})[0]
    assert s["uygulandi"] is True and (ham / "tcmb_birim_kira.json").read_bytes() == gerilemis


def test_bozuk_indirme_eski_dosyayi_korur(tmp_path, cfg):
    c, ham, ist = _kur(tmp_path, cfg, xls_yeni=b"<html>hata</html>" * 1000)
    eski = (ham / "tuik_bsgp_genel.xls").read_bytes()
    s = indir.calistir(c, secim=["tuik_bsgp_genel"], uygula=True, ham=ham, ist=ist)[0]
    assert s["durum"] == "hata" and "doğrulama" in s["hata"]
    assert (ham / "tuik_bsgp_genel.xls").read_bytes() == eski
    assert not (ham / "_yeni" / "tuik_bsgp_genel.xls").exists()
    assert not (ham / "_onceki").exists()


def test_bir_kaynagin_hatasi_digerlerini_durdurmaz(tmp_path, cfg):
    c, ham, ist = _kur(tmp_path, cfg)
    del ist.yanitlar[c["kaynaklar"][0]["url"]]  # ilk kaynak 404
    sonuc = indir.calistir(c, ham=ham, ist=ist, ortam={})
    d = {s["ad"]: s["durum"] for s in sonuc}
    assert d["tuik_bsgp_genel"] == "hata" and d["tcmb_birim_kira"] == "degismis"
    assert "404" in sonuc[0]["hata"]


def test_bilinmeyen_kaynak_secimi_hata(tmp_path, cfg):
    c, ham, ist = _kur(tmp_path, cfg)
    with pytest.raises(ValueError):
        indir.calistir(c, secim=["yok"], ham=ham, ist=ist)


def test_resmi_api_anahtar_varsa_tercih_edilir_ve_normallesir(tmp_path, cfg):
    c, ham, ist = _kur(tmp_path, cfg)
    kira = next(k for k in c["kaynaklar"] if k["ad"] == "tcmb_birim_kira")
    api_yanit = json.dumps({"totalCount": 1, "items": [
        {"Tarih": "2026-3", "TP_BK_TR": "1", "TP_BK_IL0": "2", "TP_BK_IL1": "2", "TP_BK_IL2": "2",
         "UNIXTIME": {"$numberLong": "1"}}]}).encode()
    ist.yanitlar[kira["api_url"] + "series=TP.BK.TR-TP.BK.IL0-TP.BK.IL1-TP.BK.IL2&startDate=01-01-2018"
                 "&endDate=01-12-2026&type=json&frequency=6"] = api_yanit
    s = indir.calistir(c, secim=["tcmb_birim_kira"], ham=ham, ist=ist,
                       ortam={"EVDS_API_KEY": "gizli"}, bugun=dt.date(2026, 12, 20))[0]
    assert s["yol"] == "resmi_api"
    assert not [i for i in ist.istekler if i[0] == "POST"]
    api_istek = [i for i in ist.istekler if i[1].startswith(kira["api_url"] + "series=")][0]
    assert api_istek[2]["headers"] == {"key": "gizli"}
    veri = json.loads((ham / "_yeni" / "tcmb_birim_kira.json").read_text(encoding="utf-8"))
    assert veri["items"][0]["Tarih"] == "2026-3Ç" and "UNIXTIME" not in veri["items"][0]
    # anahtar bilgisi çıktıya/manifeste sızmaz
    assert "gizli" not in (ham / "_yeni" / "manifest_yeni.json").read_text(encoding="utf-8")


def test_resmi_api_basarisizsa_portlet_yoluna_duser(tmp_path, cfg):
    c, ham, ist = _kur(tmp_path, cfg)  # API adresi için yanıt yok -> 404
    s = indir.calistir(c, secim=["tcmb_birim_kira"], ham=ham, ist=ist,
                       ortam={"EVDS_API_KEY": "gizli"}, bugun=dt.date(2026, 12, 20))[0]
    assert s["durum"] == "degismis" and s["yol"] == "portlet" and "resmi API başarısız" in s["uyari"]


def test_uygula_dosya_tarih_klasoru(tmp_path):
    ham = tmp_path
    (ham / "_yeni").mkdir()
    (ham / "a.xls").write_bytes(b"eski")
    (ham / "_yeni" / "a.xls").write_bytes(b"yeni")
    t = dt.datetime(2026, 12, 20, 14, 30, 5)
    tasinan = indir.uygula_dosya(ham, "a.xls", t)
    assert tasinan == ham / "_onceki" / "2026-12-20_143005" / "a.xls" and tasinan.read_bytes() == b"eski"
    assert (ham / "a.xls").read_bytes() == b"yeni"


# ---------------------------------------------------------------- HTTP istemcisi (sahte oturum)
class SahteHttpYanit:
    def __init__(self, kod=200, metin="", tip="text/plain"):
        self.status_code, self.text, self.headers, self.content = kod, metin, {"Content-Type": tip}, metin.encode()


class SahteOturum:
    def __init__(self, yanitlar):
        self.yanitlar = yanitlar  # {url: [yanıt, ...]}
        self.headers = {}
        self.cagrilar = []

    def get(self, url, **kw):
        return self.request("GET", url, **kw)

    def request(self, yontem, url, **kw):
        self.cagrilar.append((yontem, url))
        liste = self.yanitlar.get(url)
        if liste is None:
            return SahteHttpYanit(404)
        y = liste.pop(0) if len(liste) > 1 else liste[0]
        if isinstance(y, Exception):
            raise y
        return y


GENEL = {"kullanici_araci": "Mozilla/5.0 test", "bekleme_sn": 2.0, "zaman_asimi_sn": 5,
         "deneme_sayisi": 3, "geri_cekilme_sn": 1.0, "robots_uy": True}


def _ist(yanitlar, genel=None):
    uykular = []
    saat = [0.0]
    ist = indir.Istemci(genel or GENEL, oturum=SahteOturum(yanitlar), uyku=lambda s: uykular.append(s),
                        saat=lambda: saat[0])
    return ist, uykular


def test_robots_yasagina_uyulur():
    ist, _ = _ist({"https://x.org/robots.txt": [SahteHttpYanit(200, "User-agent: *\nDisallow: /gizli\n")],
                   "https://x.org/gizli/a": [SahteHttpYanit(200, "veri")],
                   "https://x.org/acik/a": [SahteHttpYanit(200, "veri")]})
    with pytest.raises(indir.IndirmeHatasi, match="robots"):
        ist.istek("GET", "https://x.org/gizli/a")
    assert ist.istek("GET", "https://x.org/acik/a").text == "veri"
    assert ("GET", "https://x.org/gizli/a") not in ist.oturum.cagrilar  # yasaklı adrese hiç istek atılmadı


def test_html_donen_robots_kural_yok_sayilir():
    ist, _ = _ist({"https://x.org/robots.txt": [SahteHttpYanit(200, "<html>spa</html>", "text/html")],
                   "https://x.org/a": [SahteHttpYanit(200, "ok")]})
    assert ist.istek("GET", "https://x.org/a").text == "ok"


def test_5xx_yeniden_denenir_4xx_denenmez():
    ist, uykular = _ist({"https://x.org/robots.txt": [SahteHttpYanit(404)],
                         "https://x.org/a": [SahteHttpYanit(503), SahteHttpYanit(200, "tamam")],
                         "https://x.org/b": [SahteHttpYanit(403)]})
    assert ist.istek("GET", "https://x.org/a").text == "tamam"
    with pytest.raises(indir.IndirmeHatasi, match="403"):
        ist.istek("GET", "https://x.org/b")
    assert ist.oturum.cagrilar.count(("GET", "https://x.org/b")) == 1  # 403 yeniden denenmedi


def test_baglanti_hatasi_denemeler_bitince_hata():
    ist, _ = _ist({"https://x.org/robots.txt": [SahteHttpYanit(404)],
                   "https://x.org/a": [ConnectionError("kopt")]})
    with pytest.raises(indir.IndirmeHatasi, match="3 deneme"):
        ist.istek("GET", "https://x.org/a")
    assert ist.oturum.cagrilar.count(("GET", "https://x.org/a")) == 3


def test_istekler_arasi_bekleme_uygulanir():
    ist, uykular = _ist({"https://x.org/robots.txt": [SahteHttpYanit(404)],
                         "https://x.org/a": [SahteHttpYanit(200, "1")],
                         "https://x.org/b": [SahteHttpYanit(200, "2")]})
    ist.istek("GET", "https://x.org/a")
    ist.istek("GET", "https://x.org/b")
    # saat sabit olduğundan her ardışık istek arasında tam bekleme_sn kadar uyunmalı (robots dahil 3 istek -> 2 bekleme)
    assert uykular == [2.0, 2.0]
    assert ist.oturum.headers["User-Agent"] == GENEL["kullanici_araci"]


def test_zip_icinden_indirme(tmp_path, cfg):
    k = _kaynak(cfg, "sgk_yillik_2025_bolum1")
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("YILLIK BÖLÜM 1 Sigortalı.xlsx", _xlsx_bayt_buyuk())
        z.writestr("YILLIK BÖLÜM 2 Aylık.xlsx", b"baska")
    ist = SahteIstemci({k["url"]: b.getvalue()})
    veri, ek = indir._zip_icinden(k, ist)
    assert veri.startswith(b"PK") and ek["zip_uyesi"].startswith("YILLIK BÖLÜM 1")
    assert ek["arsiv_sha256"] == indir.sha256_bayt(b.getvalue())
    assert indir.icerik_dogrula(k, veri) == []
