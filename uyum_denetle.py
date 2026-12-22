"""
Başka modele ait tekliflerin kapsamını ölçer (salt okunur, hiçbir şey yazmaz).
Kullanım: python uyum_denetle.py [--gun 30] [--ornek 60]
"""
import argparse
import json
import os
import random
import sqlite3
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from variant_guard import teklif_uyumlu

DB = os.getenv("DIPCI_DB_PATH", str(Path(__file__).resolve().parent / "data" / "dipci_platform.db"))


def olc(conn, gun: int) -> tuple:
    since = (datetime.now() - timedelta(days=gun)).isoformat()
    iyi, kotu, toplam = defaultdict(int), defaultdict(list), 0
    for pk, marka, ad, plat, baslik, fiyat in conn.execute(
            """SELECT p.product_key, p.brand, p.family_name, s.platform, s.title, MAX(s.effective_pack_price)
               FROM price_snapshots s JOIN canonical_products p ON p.product_key = s.product_key
               WHERE s.captured_at >= ? GROUP BY s.product_key, s.platform, s.title""", (since,)):
        toplam += 1
        if teklif_uyumlu(f"{marka} {ad}", baslik):
            iyi[pk] += 1
        else:
            kotu[pk].append((f"{marka} {ad}", plat, baslik, fiyat))
    return toplam, iyi, kotu


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=int, default=30)
    ap.add_argument("--ornek", type=int, default=60)
    a = ap.parse_args()
    t0 = time.time()
    toplam, iyi, kotu = olc(sqlite3.connect(f"file:{DB}?mode=ro", uri=True), a.gun)
    bos = [k for k in kotu if not iyi.get(k)]
    print(json.dumps({"farkli_teklif": toplam, "gizlenecek": sum(map(len, kotu.values())), "etkilenen_urun": len(kotu),
                      "tum_teklifi_gizlenen_urun": len(bos), "magaza": Counter(x[1] for v in kotu.values() for x in v).most_common(12),
                      "sure_sn": round(time.time() - t0, 1)}, ensure_ascii=False))
    r = random.Random(7)
    for etiket, ks in (("KISMEN", [k for k in kotu if iyi.get(k)]), ("TAMAMEN", bos)):
        for k in r.sample(ks, min(a.ornek // 2, len(ks))):
            u, plat, b, f = r.choice(kotu[k])
            print(f"[{etiket}] {u}  =/=  {plat}: {b} ({f:g} TL)")
