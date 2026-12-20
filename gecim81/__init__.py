"""gecim81: Türkiye'nin 81 ili için tek kişinin insanca yaşamaya yetecek minimum maaşı.

Modüller:
    anahtar : 81 il için tek doğru anahtar tablosu (plaka, ad, İBBS, TCMB seri adları).
    veri    : ham dosya okuyucuları; hepsi plaka (ya da İBBS) anahtarlı DataFrame döndürür.

Yol sabitleri burada durur; alt modüller bunları kullanır.
"""
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
VERI_DIZINI = KOK / "data"
HAM_DIZINI = VERI_DIZINI / "ham"
CIKTI_DIZINI = KOK / "cikti"
CONFIG_DIZINI = KOK / "config"

# v1 yalnızca tek kişi içindir. Hane (çok kişi) sürümünde bu sayı parametre olacak.
KISI_SAYISI_V1 = 1

__all__ = ["KOK", "VERI_DIZINI", "HAM_DIZINI", "CIKTI_DIZINI", "CONFIG_DIZINI", "KISI_SAYISI_V1"]
