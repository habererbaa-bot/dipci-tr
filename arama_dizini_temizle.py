"""
Arama dizinini (product_search_fts) ürün listesiyle yeniden hizalar (22 Ara 2026). Dizin satırı, ürünün listedeki rowid'iyle
eşleşir; 242 bin ürünün satırı kaymıştı: böyle bir ürün yenilenince tetikleyici başka ürünün dizin satırını siliyordu.
Ürün ya da fiyat silmez, hiçbir ürünü aramadan düşürmez.
Kullanım: python arama_dizini_temizle.py            (yalnız sayar)
          python arama_dizini_temizle.py --uygula
          python arama_dizini_temizle.py --tetikleyici   (onarımdan sonra: yavaş eski tetikleyicileri rowid'lilerle değiştirir)
"""
import argparse
import json
import os
import time
from pathlib import Path

from memory_db import FTS_TETIKLEYICILERI, PriceMemoryDB
from yazici_kilidi import sirada

DB = os.getenv("DIPCI_DB_PATH", str(Path(__file__).resolve().parent / "data" / "dipci_platform.db"))
_VAR = "i.offer_count >= 1 AND i.search_norm <> ''"


def uyumsuzlar(db) -> list:
    """Onarılacak satır numaraları. Dizinde hiç satırı olmayanlar önce gelir: ürün onarım sürerken de aranabilir kalır."""
    c = db.conn
    eksik = [r[0] for r in c.execute(
        f"SELECT i.rowid FROM product_catalog_index i LEFT JOIN product_search_fts_content c ON c.id = i.rowid "
        f"WHERE {_VAR} AND c.id IS NULL")]
    yanlis = [r[0] for r in c.execute(
        f"SELECT c.id FROM product_search_fts_content c LEFT JOIN product_catalog_index i ON i.rowid = c.id AND {_VAR} "
        "WHERE i.rowid IS NULL OR i.product_key <> c.c0 OR i.search_norm <> c.c1")]
    return eksik + yanlis


def _yaz(c, idler: list) -> None:
    p = [(x,) for x in idler]
    c.executemany("DELETE FROM product_search_fts WHERE rowid = ?", p)
    c.executemany("INSERT INTO product_search_fts(rowid, product_key, search_norm) "
                  f"SELECT i.rowid, i.product_key, i.search_norm FROM product_catalog_index i WHERE i.rowid = ? AND {_VAR}", p)


def onar(db, idler: list, parca: int = 5000) -> int:
    i = 0
    while i < len(idler):
        with sirada():  # her sırada en çok 45 sn; 5000'lik parçalar ayrı işlem
            t = time.time()
            while i < len(idler) and time.time() - t < 45:
                _yaz(db.conn, idler[i:i + parca])  # sil + yaz tek işlem
                db.conn.commit()
                i += parca
        time.sleep(0.5)
    return len(idler)


def tetikleyicileri_degistir(db, en_fazla: int = 30000) -> int:
    """Kalan uyumsuzların onarımı ve tetikleyici değişimi tek işlemde: arada kimse kayık satır üretemez."""
    c = db.conn
    with sirada():
        c.execute("BEGIN IMMEDIATE")
        try:
            kalan = uyumsuzlar(db)
            if len(kalan) > en_fazla:
                raise SystemExit(f"önce --uygula: {len(kalan)} satır hâlâ uyumsuz")
            _yaz(c, kalan)
            for ad, sql in FTS_TETIKLEYICILERI.items():
                c.execute(f"DROP TRIGGER IF EXISTS {ad}")
                c.execute(sql)
            c.commit()
        except BaseException:
            c.rollback()
            raise
    return len(kalan)


def durum(db) -> dict:
    c = db.conn
    return {"dizin_satiri": c.execute("SELECT COUNT(*) FROM product_search_fts_content").fetchone()[0],
            "urun": c.execute("SELECT COUNT(*) FROM product_catalog_index").fetchone()[0],
            "aramada_olmayan_urun": c.execute(
                f"SELECT COUNT(*) FROM product_catalog_index i WHERE {_VAR} AND i.product_key NOT IN "
                "(SELECT c0 FROM product_search_fts_content)").fetchone()[0],
            "uyumsuz": len(uyumsuzlar(db))}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--uygula", action="store_true")
    ap.add_argument("--tetikleyici", action="store_true")
    a = ap.parse_args()
    db = PriceMemoryDB(DB)
    t0 = time.time()
    son = {"once": durum(db)}
    if a.uygula:
        son["onarilan"] = onar(db, uyumsuzlar(db))
        son["sonra"] = durum(db)
    if a.tetikleyici:
        son["tetikleyici_ile_onarilan"] = tetikleyicileri_degistir(db)
        son["sonra"] = durum(db)
    print(json.dumps({**son, "sure_sn": round(time.time() - t0, 1)}, ensure_ascii=False))
