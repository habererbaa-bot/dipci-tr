"""
Fiyatı yazılmış ama liste satırı eski kalmış ürünlerin listesini yeniler (22 Ara 2026).
Aktarım işleri yarıda kesilince fiyat veritabanında duruyor, sitede eski fiyat görünüyordu.
Kilidi kendisi parça parça alır: komutu flock ile SARMA, ionice idle kullanma (22 Ara: 18 dk kilit tutup 6 işi bekletti).
Kullanım: python indeks_tazele.py [--gun 7] [--sure 900]
"""
import argparse
import contextlib
import fcntl
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path

from memory_db import PriceMemoryDB

DB = os.getenv("DIPCI_DB_PATH", str(Path(__file__).resolve().parent / "data" / "dipci_platform.db"))


KILIT = os.getenv("DIPCI_YAZICI_KILIDI", "/tmp/dipci_db_yazici.lock")


@contextlib.contextmanager
def yazici_sirasi():
    """Ortak yazma kilidini yalnız bir parça boyunca tutar; dosya yoksa (yerel deneme) kilitsiz çalışır."""
    if not os.path.exists(KILIT):
        yield
        return
    with open(KILIT) as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield  # dosya kapanınca kilit bırakılır


def eski_kalanlar(db: PriceMemoryDB, gun: int) -> list:
    since = (datetime.now() - timedelta(days=gun)).isoformat()
    return [r[0] for r in db.conn.execute(
        """SELECT s.product_key FROM (
               SELECT product_key, MAX(captured_at) AS son FROM price_snapshots WHERE captured_at >= ? GROUP BY product_key
           ) s LEFT JOIN product_catalog_index i ON i.product_key = s.product_key
           WHERE i.product_key IS NULL OR i.updated_at < s.son""", (since,)).fetchall()]


def calis(db: PriceMemoryDB, gun: int = 7, sure: float = 900) -> dict:
    t0 = time.time()
    anahtarlar = eski_kalanlar(db, gun)
    n = 0
    for i in range(0, len(anahtarlar), 200):
        if time.time() - t0 > sure:
            break
        with yazici_sirasi():
            n += db.rebuild_catalog_index(anahtarlar[i:i + 200])
        time.sleep(0.5)  # kilit bekleyen toplayıcılar araya girsin
    return {"eski_kalan": len(anahtarlar), "yenilenen": n, "sure_sn": round(time.time() - t0, 1)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=int, default=7)
    ap.add_argument("--sure", type=float, default=900)
    a = ap.parse_args()
    print(json.dumps(calis(PriceMemoryDB(DB), a.gun, a.sure), ensure_ascii=False))
