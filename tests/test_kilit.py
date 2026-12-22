"""Zamanlanmış işler internet beklerken ortak yazma kilidini bırakmalı, yazarken elinde tutmalı. Ağa çıkmaz."""
import os
import subprocess
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
KOD = """
import fcntl, sys, time
sys.path.insert(0, %r)
from memory_db import PriceMemoryDB
import yazici_kilidi as yk
import auto_catalog, fast_radar
db = PriceMemoryDB(sys.argv[1])

def bos():
    with open(yk.KILIT) as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            return False

gorulen = []
class Lens:
    def _search_online_marketplaces_live(self, q, p):
        gorulen.append((bos(), db.conn.in_transaction))
        return [{"platform": "n11", "seller_name": "n11", "title": q, "price": 900.0, "url": "https://n11.com/x"}], {}
    def analyze_and_compare(self, **k):
        gorulen.append((bos(), db.conn.in_transaction))
        return {"ok": False}

time.sleep = lambda s: gorulen.append((bos(), db.conn.in_transaction))
for i in range(3):
    db.register_product("k%%d" %% i, "Philips", "Azur Utu Dst803%%d" %% i, "teknoloji_beyaz_esya", "adet", 1.0)
    db.conn.execute("INSERT INTO price_snapshots(product_key,platform,seller_name,title,url,captured_at,sale_price,effective_pack_price,"
                    "effective_unit_price,net_amount) VALUES (?,'dr','D&R',?,'https://x.com',datetime('now'),1000,1000,1000,1)",
                    ("k%%d" %% i, "Philips Azur Utu Dst803%%d" %% i))
db.conn.commit()
db.rebuild_catalog_index()
assert not bos()
m = auto_catalog.AutoCatalogEngine(db, lens_engine=Lens())
son = m.enrich_online_offers(limit=3, state_path=__import__("pathlib").Path(sys.argv[1] + ".ofs"))
assert son["scanned"] == 3 and son["indexed"] >= 3, son
assert db.conn.execute("SELECT COUNT(*) FROM product_catalog_index WHERE offer_count = 2").fetchone()[0] == 3
r = fast_radar.FastPriceRadar(db)
r.lens = Lens()
r.sync_watchlist()
r.refresh_watched_batch()
assert len(gorulen) >= 9 and all(g == (True, False) for g in gorulen), gorulen
assert not bos()
print("TAMAM")
"""


def test_internet_beklerken_kilit_birakilir(tmp_path):
    kilit = tmp_path / "k.lock"
    kilit.touch()
    c = subprocess.run(["flock", str(kilit), sys.executable, "-c", KOD % str(KOK), str(tmp_path / "d.db")],
                       capture_output=True, text=True, timeout=60, env={**os.environ, "DIPCI_YAZICI_KILIDI": str(kilit)})
    assert "TAMAM" in c.stdout, c.stdout[-500:] + c.stderr[-2500:]
