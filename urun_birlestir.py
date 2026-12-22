"""
Aynı ürünün ayrı sayfalarını tek üründe toplar (22 Ara 2026): ürün başına mağaza sayısı artsın.

Yalnız şu iki durumda birleştirir, diğer her şeyi ayrı bırakır:
  A) aynı marka + aynı model kodu (HD9650/90, MT0W3ZM/A, Lego 10374)
  B) aynı kelimelerden oluşan ad (sıra farkı önemsiz), en az 4 kelime
Her iki durumda da renk, kapasite/ölçü/adet, varyant ve aksesuar durumu aynı, fiyat yakın olmalı ve iki kayıtta
ortak mağaza bulunmamalı (aynı mağaza iki ayrı ürün gösteriyorsa onlar zaten farklı ürünlerdir).

--uygula yalnız `guvenli` gruba uygulanır. Varsayılan DENEMEDİR, hiçbir şey yazmaz. --uygula ile yazar; eski kayıtlar birlestirme_gunlugu tablosunda saklanır
(--geri-al ile döner), eski ürün adresi yenisine yönlenir.
"""
import argparse
import json
import os
import random
import re
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from arama_siralama import _AKSESUAR_RE, _norm
from memory_db import PriceMemoryDB
from variant_guard import variant_signature
from yazici_kilidi import sirada

DB = os.getenv("DIPCI_DB_PATH", str(Path(__file__).resolve().parent / "data" / "dipci_platform.db"))
GENEL_MARKA = {"", "populer", "diger", "adet", "markasiz", "genel", "ozel", "home"}
GENEL_TUR = {"makinesi", "makina", "makinasi", "makine", "cihazi", "cihaz", "aleti", "alet", "urun", "model", "orijinal"}
DOLGU = {"ve", "ile", "icin", "the", "adet", "urunu"}
RENK = {"siyah", "beyaz", "kirmizi", "mavi", "yesil", "sari", "pembe", "mor", "gri", "turuncu", "lacivert", "kahverengi", "bej",
        "krem", "gumus", "altin", "gold", "silver", "black", "white", "blue", "red", "green", "pink", "grey", "gray", "antrasit",
        "titanyum", "bordo", "lila", "ekru", "fume", "inox", "bronz", "rose", "haki", "turkuaz", "brown", "beige", "kahve", "vizon", "mint", "bakir", "murdum", "lavanta",
        "fusya", "fuchsia", "eflatun", "petrol", "indigo", "leylak", "somon", "mercan", "hardal", "kiremit", "camel", "taba", "kum",
        "seffaf", "transparan", "renkli", "platin", "krom", "purple", "yellow", "orange", "navy", "cream", "graphite", "grafit",
        "ceviz", "mese", "sonoma", "wenge", "venge", "pudra", "nude", "kemik", "seftali", "zumrut", "visne"}
OLCU = re.compile(r"(\d+(?:[.,]\d+)?)\s*(gb|tb|ml|cl|lt|l|litre|gr|g|kg|mah|w|watt|cm|mm|m|inc|inch|hz|v|parca|yikama|beden|numara|no|'?l[iu]|adet|rulo|kapsul|paket|btu|kat|katli|kw|k|x)(?![a-z])")
OLCU_KOD = re.compile(r"^\d+(?:gb|tb|ml|cl|lt|l|gr|g|kg|mah|w|cm|mm|m|inc|hz|v|k|li|lu|parca|x\d*|in1|btu|mp|rpm|bar|yas|ay)$|^\d+x\d+(?:x\d+)?(?:cm|mm)?$|^(?:ip|usb|cat|hdmi|ddr|wifi|rtx|gtx|core|ryzen|ps)\d+\w?$|^\d{3,4}p$")


def _kodlar(marka: str, ad: str) -> frozenset:
    ks = set()
    for t in re.findall(r"[a-z0-9]+(?:[-/.][a-z0-9]+)*", ad):
        duz = re.sub(r"[^a-z0-9]", "", t)
        # "18v-10", "seti-30x42" ölçüdür: kodun en az bir parçası ölçü olmayan gerçek bir numara olmalı
        ps = re.findall(r"[a-z0-9]+", t)
        if len(ps) > 1 and not any(re.search(r"\d", p) and not OLCU_KOD.match(p) and (
                len(p) >= 4 or (len(p) == 3 and ps[0].isalpha() and len(ps[0]) <= 4)) for p in ps):
            continue
        if len(duz) >= 5 and re.search(r"[a-z]", duz) and len(re.findall(r"\d", duz)) >= 2 and not OLCU_KOD.match(duz):
            ks.add(duz)
        elif marka == "lego" and re.fullmatch(r"\d{5}", duz):
            ks.add(duz)
    return frozenset(ks)


MALZEME = {"granit", "aluminyum", "celik", "cam", "ahsap", "plastik", "dokum", "porselen", "bambu", "deri", "kumas"}
OLCULU_KATEGORI = {"gida", "temizlik", "kisisel_bakim", "anne_bebek", "evcil_hayvan"}


def _uyumlu(x, y, kod: bool) -> bool:
    """İki imza aynı ürünü gösterebilir mi? Model kodu aynıysa renk/ölçünün bir tarafta yazılmamış olması kabul edilir."""
    if x[2:] != y[2:]:
        return False
    if not kod:
        return x == y
    if x[0] and y[0] and x[0] != y[0]:
        return False
    a, b = defaultdict(set), defaultdict(set)
    for o, d in ((x[1], a), (y[1], b)):
        for s, birim in o:
            d[birim].add(s)
    if any(a[u] != b[u] for u in ("gb", "tb", "adet", "paket", "x")):  # kapasite ve adet her iki tarafta aynı yazmalı
        return False
    return all(a[u] == b[u] for u in set(a) & set(b) if a[u] and b[u])


def _imza(marka: str, ad: str):
    """Aynı ürün sayılmak için uyuşması gerekenler."""
    k = set(re.findall(r"[a-z]+", ad))
    olcu = frozenset((s.replace(",", "."), {"litre": "l", "lt": "l", "gr": "g", "watt": "w", "inch": "inc"}.get(b, b))
                     for s, b in OLCU.findall(ad))
    return (frozenset(k & RENK), olcu, any(rx.search(ad) for _, rx in _AKSESUAR_RE), variant_signature(ad),
            frozenset(k & {"pro", "plus", "max", "ultra", "mini", "lite", "slim", "se", "fe", "air", "yenilenmis", "outlet", "teshir",
                           "montaj", "windows", "win11", "win10", "w11p", "hediye", "hediyeli", "set", "seti", "low", "mid", "high",
                           "prime", "tuf", "rog", "strix", "proart", "gaming"}), "+" in ad)


def adaylar(db: PriceMemoryDB) -> list:
    a, b = defaultdict(list), defaultdict(list)
    for r in db.conn.execute(
            """SELECT product_key, brand, family_name, offer_count, best_pack_price, platforms_csv, best_platform, category
               FROM product_catalog_index WHERE offer_count >= 1 AND best_pack_price > 1"""):
        marka = " ".join(re.findall(r"[a-z0-9]+", _norm(r[1])))
        ad = _norm(r[2])
        mag = frozenset(p for p in (r[5] or r[6] or "").split(",") if p and p != "default")
        u = (r[0], r[1], r[2], r[3], float(r[4]), mag, marka, ad, r[7])
        kod = _kodlar(marka, ad) if marka not in GENEL_MARKA else None
        if kod:
            a[(marka, kod)].append(u)
        kelime = set(re.findall(r"[a-z0-9]+", ad)) - DOLGU
        if marka not in GENEL_MARKA:
            kelime |= set(marka.split())
        # Gramajı/ml'si yazmayan market ürünü adla birleştirilmez (99 TL'lik un 1 kg mı 2 kg mı bilinmez)
        if len(kelime) >= 4 and (r[7] not in OLCULU_KATEGORI or OLCU.search(ad)):
            b[frozenset(kelime)].append(u)
    ciftler, tasinan, hedefler = [], set(), set()
    for kural, gruplar in (("model", a), ("ad", b)):
        for uyeler in gruplar.values():
            if not 2 <= len(uyeler) <= 12:  # 12'den kalabalık grup: kod model değil, seri adıdır
                continue
            uyeler = sorted((u for u in uyeler if u[0] not in tasinan), key=lambda u: (-u[3], u[0]))
            i = 0
            while i < len(uyeler):
                ana = uyeler[i]
                i += 1
                if ana[0] in tasinan:
                    continue
                imza, mag, fiyat = _imza(ana[6], ana[7]), set(ana[5]), ana[4]
                varsayilan = not ana[5]
                for d in uyeler[i:]:
                    if d[0] in tasinan or d[0] in hedefler or not 0.65 <= d[4] / fiyat <= 1.5:
                        continue
                    if (mag & d[5]) or (varsayilan and not d[5]) or not _uyumlu(_imza(d[6], d[7]), imza, kural == "model"):
                        continue
                    if kural == "model" and ana[6] != "lego" and any(re.search(r"(?<![a-z])set[it]?(?![a-z])", u[7]) for u in (ana, d)):
                        continue  # setler: aynı kodu içeren farklı takımlar olabiliyor
                    aa, ab = (set(re.findall(r"(?<![a-z0-9-])\d+-\d+", u[7])) for u in (ana, d))
                    if aa and ab and aa != ab:  # 11-42t / 11-46t
                        continue
                    sa, sb = (set(re.findall(r"(?<![a-z0-9])\d+(?:[.,]\d+)?(?![a-z0-9])", u[7])) for u in (ana, d))
                    if sa - sb and sb - sa:  # iki adda da ötekinde olmayan sayı var: "W 35 ... 12000" / "W 53 ... 18000"
                        continue
                    if kural == "model" and ana[6] != "lego":
                        # Aksesuarda kod, uyumlu olduğu cihazın kodudur (aynı kodlu batarya / adaptör, iki ayrı aparat)
                        if any(rx.search(u[7]) for u in (ana, d) for _, rx in _AKSESUAR_RE) or any(
                                re.search(r"(?<![a-z])(govde|pil(?!ates)|sarj(?!li)|adaptor)", u[7]) for u in (ana, d)):
                            continue
                        ka, kb = ({w[:5] for w in re.findall(r"[a-z]{3,}", re.sub(r"\S*\d\S*", " ", u[7])) if w not in GENEL_TUR} - DOLGU - RENK - set(u[6].split())
                                  for u in (ana, d))
                        if ka and kb and len(ka & kb) < 0.6 * min(len(ka), len(kb)):  # "ceviz kurabiye" / "waffle" makinesi
                            continue
                    ma, mb = (set(re.findall(r"[a-z]+", u[7])) & MALZEME for u in (ana, d))
                    if ma and mb and ma != mb:
                        continue
                    if kural == "ad" and d[6] != ana[6] and not ({d[6], ana[6]} & GENEL_MARKA):
                        continue
                    ciftler.append((kural, ana, d))
                    tasinan.add(d[0])
                    hedefler.add(ana[0])
                    mag |= d[5]
                    varsayilan = varsayilan or not d[5]
    # hedefi sonradan taşınan zincir kalmasın
    return [c for c in ciftler if c[1][0] not in tasinan]


GIYIM_MARKA = {"nike", "adidas", "the north face", "salomon", "new balance", "converse", "quiksilver", "puma", "reebok", "asics",
               "skechers", "columbia", "timberland", "vans", "under armour", "hummel", "lacoste", "tommy hilfiger", "levis", "levi s"}


def guvenli(ciftler: list) -> list:
    """Yalnız üretici stok kodu aynı olan giyim/ayakkabı ve Lego: elle bakılan 200 örnekte yanlış çıkmayan grup (22 Ara 2026)."""
    return [c for c in ciftler if c[0] == "model" and (
        c[1][6] == "lego" or c[1][6] in GIYIM_MARKA or c[1][8] == c[2][8] == "giyim_aksesuar")]


def _tablolar(conn) -> list:
    out = []
    for (ad,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND sql NOT LIKE 'CREATE VIRTUAL%'").fetchall():
        if ad.startswith("product_search_fts") or ad in ("canonical_products", "product_catalog_index", "birlestirme_gunlugu"):
            continue
        if any(c[1] == "product_key" for c in conn.execute(f'PRAGMA table_info("{ad}")').fetchall()):
            out.append(ad)
    return out


def uygula(db: PriceMemoryDB, ciftler: list) -> int:
    c = db.conn
    c.execute("""CREATE TABLE IF NOT EXISTS birlestirme_gunlugu (
        eski TEXT PRIMARY KEY, yeni TEXT NOT NULL, zaman TEXT NOT NULL, urun_json TEXT NOT NULL, satirlar_json TEXT NOT NULL)""")
    c.commit()
    tablolar, n = _tablolar(c), 0
    for i in range(0, len(ciftler), 200):
        with sirada():  # ortak yazma kilidi yalnız bu 200'lük parça boyunca
            hedef = set()
            try:
                c.execute("BEGIN IMMEDIATE")
                for _, ana, d in ciftler[i:i + 200]:
                    urun = c.execute("SELECT * FROM canonical_products WHERE product_key = ?", (d[0],)).fetchone()
                    if not urun or not c.execute("SELECT 1 FROM canonical_products WHERE product_key = ?", (ana[0],)).fetchone():
                        continue
                    satirlar = {}
                    for t in tablolar:
                        ids = [r[0] for r in c.execute(f'SELECT rowid FROM "{t}" WHERE product_key = ?', (d[0],)).fetchall()]
                        if ids:
                            c.execute(f'UPDATE OR IGNORE "{t}" SET product_key = ? WHERE product_key = ?', (ana[0], d[0]))
                            satirlar[t] = ids
                    c.execute("INSERT OR REPLACE INTO birlestirme_gunlugu VALUES (?,?,?,?,?)",
                              (d[0], ana[0], datetime.now().isoformat(), json.dumps(dict(urun), ensure_ascii=False), json.dumps(satirlar)))
                    # Daha önce bu ürüne yönlenen adresler de yeni ürüne gitsin
                    c.execute("UPDATE birlestirme_gunlugu SET yeni = ? WHERE yeni = ?", (ana[0], d[0]))
                    c.execute("DELETE FROM product_catalog_index WHERE product_key = ?", (d[0],))
                    c.execute("DELETE FROM canonical_products WHERE product_key = ?", (d[0],))
                    hedef.add(ana[0])
                    n += 1
                c.commit()
            except Exception:
                c.rollback()
                raise
            db.rebuild_catalog_index(sorted(hedef))
        time.sleep(0.5)
    return n


def geri_al(db: PriceMemoryDB, since: str = "") -> int:
    c = db.conn
    kayitlar = c.execute("SELECT * FROM birlestirme_gunlugu WHERE zaman >= ? ORDER BY zaman DESC", (since,)).fetchall()
    for r in kayitlar:
        u = json.loads(r["urun_json"])
        c.execute(f"INSERT OR IGNORE INTO canonical_products({','.join(u)}) VALUES ({','.join('?' * len(u))})", list(u.values()))
        for t, ids in json.loads(r["satirlar_json"]).items():
            c.executemany(f'UPDATE OR IGNORE "{t}" SET product_key = ? WHERE rowid = ?', [(r["eski"], x) for x in ids])
        c.execute("DELETE FROM birlestirme_gunlugu WHERE eski = ?", (r["eski"],))
        c.commit()
        db.rebuild_catalog_index([r["eski"], r["yeni"]])
    return len(kayitlar)


def yeni_anahtar(conn, eski: str) -> str:
    """Birleştirilmiş ürünün yeni anahtarı; yoksa boş."""
    try:
        r = conn.execute("SELECT yeni FROM birlestirme_gunlugu WHERE eski = ?", (eski,)).fetchone()
        return r[0] if r else ""
    except Exception:
        return ""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--uygula", action="store_true")
    ap.add_argument("--geri-al", metavar="ZAMAN", help="bu zamandan (ISO) sonraki birleştirmeleri geri al")
    ap.add_argument("--hepsi", action="store_true", help="yalnız deneme: güvenli grup dışını da göster")
    ap.add_argument("--en-fazla", type=int, default=0)
    ap.add_argument("--ornek", type=int, default=40)
    a = ap.parse_args()
    if a.uygula or a.geri_al:
        db = PriceMemoryDB(DB)
    else:  # deneme: salt okunur
        import sqlite3
        db = type("SaltOkunur", (), {})()
        db.conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    if a.geri_al:
        print("geri alınan:", geri_al(db, a.geri_al))
        raise SystemExit
    t0 = time.time()
    if a.uygula and a.hepsi:
        raise SystemExit("--uygula yalnız güvenli grupta çalışır")
    c = adaylar(db) if a.hepsi else guvenli(adaylar(db))
    if a.en_fazla:
        c = c[:a.en_fazla]
    say = defaultdict(int)
    for k, *_ in c:
        say[k] += 1
    print(json.dumps({"birlesecek": len(c), "kural": dict(say), "cok_magazali_olacak": len({x[1][0] for x in c if x[1][3] < 2}),
                      "sure_sn": round(time.time() - t0, 1)}, ensure_ascii=False))
    for k, x, y in random.Random(7).sample(c, min(a.ornek, len(c))):
        print(f"[{k}] {x[1]} | {x[2]} ({x[4]:g} TL, {','.join(x[5]) or 'piyasa'})  <=  {y[1]} | {y[2]} ({y[4]:g} TL, {','.join(y[5]) or 'piyasa'})")
    if a.uygula:
        print("birleştirilen:", uygula(db, c))
