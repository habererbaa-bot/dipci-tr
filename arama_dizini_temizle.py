"""
Arama dizinini (product_search_fts) ürün listesiyle yeniden hizalar (22 Ara 2026). Dizin satırı, ürünün listedeki rowid'iyle
eşleşir; 242 bin ürünün satırı kaymıştı: böyle bir ürün yenilenince tetikleyici başka ürünün dizin satırını siliyordu.
Ürün ya da fiyat silmez, hiçbir ürünü aramadan düşürmez.
Kullanım: python arama_dizini_temizle.py            (yalnız sayar)
          python arama_dizini_temizle.py --uygula
"""
import argparse
import json
import os
import time
from pathlib import Path

from memory_db import PriceMemoryDB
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


def onar(db, idler: list, parca: int = 5000) -> int:
    i = 0
    while i < len(idler):
        with sirada():  # her sırada en çok 45 sn; 5000'lik parçalar ayrı işlem
            t = time.time()
            while i < len(idler) and time.time() - t < 45:
                p = [(x,) for x in idler[i:i + parca]]
                db.conn.executemany("DELETE FROM product_search_fts WHERE rowid = ?", p)  # sil + yaz tek işlem
                db.conn.executemany(
                    "INSERT INTO product_search_fts(rowid, product_key, search_norm) "
                    f"SELECT i.rowid, i.product_key, i.search_norm FROM product_catalog_index i WHERE i.rowid = ? AND {_VAR}", p)
                db.conn.commit()
                i += parca
        time.sleep(0.5)
    return len(idler)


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
    a = ap.parse_args()
    db = PriceMemoryDB(DB)
    t0 = time.time()
    son = {"once": durum(db)}
    if a.uygula:
        son["onarilan"] = onar(db, uyumsuzlar(db))
        son["sonra"] = durum(db)
    print(json.dumps({**son, "sure_sn": round(time.time() - t0, 1)}, ensure_ascii=False))
