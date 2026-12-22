"""
Arama sonucu ilgi puanı (22 Ara 2026): "iphone 15" arayan telefonu, "dyson v15" arayan süpürgeyi önce görsün;
kılıf, filtre, stand gibi aksesuarlar ancak aranırsa öne çıksın.

dipci_ilgi(search_norm, sorgu) SQL işlevi olarak kaydedilir; veri değiştirmez, yalnız sıralamada kullanılır.
"""
import re
import sqlite3

# Kelime başı eşleşir (Türkçe ekler serbest). Metin normalize edilmiştir (küçük harf, ı/ş/ğ/ü/ö/ç yok).
_AKSESUAR = (
    "kilif", "kapak", "koruyucu", "uyumlu", "aparat", "filtre", "stand", "sarj istasyon", "sarj aleti", "sarj cihaz",
    "sarj kablo", "kablo", "adaptor", "kordon", "kayis", "batarya", "yedek", "temizleme", "temizlik kiti", "tutucu",
    "aski", "sticker", "cikartma", "kagidi", "kagit", "tamir", "lens", "cam film", "nano", "hepa", "torba", "fircasi",
    "hazne", "izgara teli", "tel kafes", "aksesuar", "duzenleyici", "anahtarlik", "poset", "canta", "sogutucu fan",
    "kitapcik", "case", "cover", "protector", "sleeve", "ekran", "stant", "sehpa", "kalem", "hortum", "solusyon", "oyunu", "telefon degil", "telefon koruma", "sim teps", "cerceve aparat", "hayalet", "kapagi", "kumanda", "silikon", "icin", "ile uyum", "tablo", "poster", "maket", "kitap",
)
# "kablosuz", "torbasız", "kapaklı", "standart", "filtre kahve" aksesuar değildir
_AKSESUAR_RE = [(k, re.compile(r"(?<![a-z0-9])" + re.escape(k) + r"(?!l[iu]|s[iu]z|ar[td]| kahve)")) for k in _AKSESUAR]
_KELIME = re.compile(r"[a-z0-9]+")
_NORM = str.maketrans("ıİşŞğĞüÜöÖçÇéâîû", "iissgguuoocceaiu")


def _norm(t: str) -> str:
    return (t or "").translate(_NORM).lower().replace("\u0307", "")


def ilgi(metin: str, sorgu: str) -> int:
    """0-100: büyük = aranan şeyin kendisi olma ihtimali yüksek."""
    m, s = _norm(metin), _norm(sorgu)
    sorgu_k = _KELIME.findall(s)
    metin_k = [k for k in _KELIME.findall(m) if not (k.isdigit() and len(k) >= 8)]  # barkodlar sayılmaz
    if not sorgu_k or not metin_k:
        return 0
    kume = set(metin_k)
    # Tam kelime (15 = 15), yalnız önek (15 -> 150) değil
    tam = sum(1 for k in sorgu_k if k in kume) / len(sorgu_k)
    puan = 50.0 * tam
    # Aranan kelimeler adın başında geçiyorsa ürünün kendisidir ("X ile uyumlu Y"de sonda kalır)
    if any(k in sorgu_k for k in metin_k[:2]):
        puan += 15
    # Kısa ad = ana ürün, uzun ad = aksesuar/uyumluluk listesi
    puan += max(0.0, 20.0 - max(0, len(metin_k) - len(sorgu_k)) * 1.2)
    # Sorgunun kendisi aksesuar ise ("iphone 15 kılıf") aksesuarlar geriye atılmaz
    if any(rx.search(s) for _, rx in _AKSESUAR_RE) or not any(rx.search(m) for _, rx in _AKSESUAR_RE):
        puan += 15
    else:
        puan -= 40
    return int(max(0, min(100, puan)))


def kademe(metin: str, sorgu: str) -> int:
    """Sıralama kademesi: 3 = ürünün kendisi, 0 = aksesuar/uzak eşleşme. Aynı kademede çok mağazalı ürün öne geçer."""
    p = ilgi(metin, sorgu)
    return 3 if p >= 80 else 2 if p >= 60 else 1 if p >= 40 else 0


def kaydet(conn: sqlite3.Connection) -> None:
    conn.create_function("dipci_ilgi", 2, ilgi, deterministic=True)
    conn.create_function("dipci_kademe", 2, kademe, deterministic=True)
