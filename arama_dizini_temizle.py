"""
Arama dizinindeki sahipsiz satırları temizler (22 Ara 2026). Ürün ya da fiyat silmez: yalnız türetilmiş arama dizini
(product_search_fts), ürün listesinde karşılığı kalmamış eski satırlardan arındırılır.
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


def sahipsizler(db) -> list:
    return [r[0] for r in db.conn.execute(
        "SELECT c.id FROM product_search_fts_content c LEFT JOIN product_catalog_index i ON i.rowid = c.id "
        "WHERE i.rowid IS NULL OR i.product_key <> c.c0")]


def temizle(db, idler: list, parca: int = 2000) -> int:
    for i in range(0, len(idler), parca):
        with sirada():
            db.conn.executemany("DELETE FROM product_search_fts WHERE rowid = ?", [(x,) for x in idler[i:i + parca]])
            db.conn.commit()
        time.sleep(0.3)
    return len(idler)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--uygula", action="store_true")
    a = ap.parse_args()
    db = PriceMemoryDB(DB)
    t0 = time.time()
    ids = sahipsizler(db)
    son = {"dizin_satiri": db.conn.execute("SELECT COUNT(*) FROM product_search_fts_content").fetchone()[0],
           "urun": db.conn.execute("SELECT COUNT(*) FROM product_catalog_index").fetchone()[0], "sahipsiz": len(ids)}
    if a.uygula:
        son["temizlenen"] = temizle(db, ids)
    print(json.dumps({**son, "sure_sn": round(time.time() - t0, 1)}, ensure_ascii=False))
