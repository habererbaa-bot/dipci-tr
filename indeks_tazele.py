"""
Fiyatı yazılmış ama liste satırı eski kalmış ürünlerin listesini yeniler (22 Ara 2026).
Aktarım işleri yarıda kesilince fiyat veritabanında duruyor, sitede eski fiyat görünüyordu.
Kilidi kendisi parça parça alır: komutu flock ile SARMA, ionice idle kullanma (22 Ara: 18 dk kilit tutup 6 işi bekletti).
Kullanım: python indeks_tazele.py [--gun 7] [--sure 900]
"""
import argparse
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path

from memory_db import PriceMemoryDB
from yazici_kilidi import sirada

DB = os.getenv("DIPCI_DB_PATH", str(Path(__file__).resolve().parent / "data" / "dipci_platform.db"))
TUR = 45  # sn


def eski_kalanlar(db: PriceMemoryDB, gun: int) -> list:
    since = (datetime.now() - timedelta(days=gun)).isoformat()
    return [r[0] for r in db.conn.execute(
        """SELECT s.product_key FROM (
               SELECT product_key, MAX(captured_at) AS son FROM price_snapshots WHERE captured_at >= ? GROUP BY product_key
           ) s LEFT JOIN product_catalog_index i ON i.product_key = s.product_key
           WHERE i.product_key IS NULL OR i.updated_at < s.son""", (since,)).fetchall()]


def calis(db: PriceMemoryDB, gun: int = 7, sure: float = 900) -> dict:
    t = time.time()
    anahtarlar = eski_kalanlar(db, gun)
    sorgu, kilit, yazma, n = time.time() - t, 0.0, 0.0, 0
    print(f"eski kalan {len(anahtarlar)}, sorgu {sorgu:.0f} sn", flush=True)
    t0 = time.time()  # süre sınırı sorgudan sonra başlar
    i = 0
    while i < len(anahtarlar) and time.time() - t0 < sure:
        t = time.time()
        with sirada():  # sıra beklemek dakikalar sürebiliyor: her sırada en çok TUR sn çalış, sonra başkalarına bırak
            kilit += time.time() - t
            t = time.time()
            while i < len(anahtarlar) and time.time() - t < TUR:
                n += db.rebuild_catalog_index(anahtarlar[i:i + 200])
                i += 200
            yazma += time.time() - t
        print(f"{n}/{len(anahtarlar)} kilit {kilit:.0f} sn, yenileme {yazma:.0f} sn", flush=True)
        time.sleep(1)
    return {"eski_kalan": len(anahtarlar), "yenilenen": n, "sorgu_sn": round(sorgu, 1), "kilit_sn": round(kilit, 1),
            "yenileme_sn": round(yazma, 1)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=int, default=7)
    ap.add_argument("--sure", type=float, default=900)
    a = ap.parse_args()
    print(json.dumps(calis(PriceMemoryDB(DB), a.gun, a.sure), ensure_ascii=False))
