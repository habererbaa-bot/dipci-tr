"""Arama sıralaması ve arka plan keşfi. Ağa çıkmaz; geçici veritabanı kullanır."""
import os
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

os.environ["DIPCI_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ["DIPCI_YAZICI_KILIDI"] = os.path.join(tempfile.mkdtemp(), "yok.lock")  # gerçek kilide dokunma
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import web_app as w  # noqa: E402
from arama_siralama import ilgi, kademe  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

URUNLER = [
    ("Apple", "iPhone 15 MagSafe Silikon Kılıf", 1799, 1),
    ("Apple iPhone", "iPhone 15 128 GB", 53799, 3),
    ("Plm", "iPhone 15 Uyumlu Ekran Koruyucu", 200, 1),
    ("Dyson", "V15 Detect Absolute Kablosuz Süpürge", 27440, 2),
    ("Supervac", "Dyson V15 Uyumlu Hepa Filtre", 356, 1),
]


def setup_module():
    simdi = datetime.now().isoformat()
    for i, (marka, ad, fiyat, magaza) in enumerate(URUNLER):
        w.db.register_product(f"u{i}", marka, ad, "teknoloji_beyaz_esya", "adet", 1.0)
        for m in range(magaza):
            w.db.conn.execute(
                """INSERT INTO price_snapshots(product_key, platform, seller_name, title, url, captured_at, sale_price,
                   effective_pack_price, effective_unit_price, net_amount) VALUES (?,?,?,?,?,?,?,?,?,1)""",
                (f"u{i}", f"m{m}", f"Magaza{m}", ad, f"https://ornek.com/{i}/{m}", simdi, fiyat + m, fiyat + m, fiyat + m))
    w.db.conn.commit()
    w.db.rebuild_catalog_index()


def ara(q):
    return TestClient(w.app).get("/api/products", params={"q": q}).json()


def test_once_urunun_kendisi():
    assert ara("iphone 15")["items"][0]["family_name"] == "iPhone 15 128 GB"
    assert ara("dyson v15")["items"][0]["family_name"].startswith("V15 Detect")


def test_aksesuar_aranirsa_aksesuar_one_gelir():
    assert "Kılıf" in ara("iphone 15 kılıf")["items"][0]["family_name"]


def test_aksesuar_sanilmayacaklar():
    for ad, q in (("Philips Kablosuz Süpürge", "süpürge"), ("Rowenta Torbasız Süpürge", "süpürge"),
                  ("Arzum Filtre Kahve Makinesi", "kahve makinesi"), ("Karaca Kapaklı Tencere", "tencere")):
        assert kademe(ad, q) == 3, (ad, ilgi(ad, q))


def test_sonucsuz_arama_bekletmez(monkeypatch):
    bitti = threading.Event()

    def yavas(query="", detected_gtin=""):
        bitti.wait(5)
        return None

    monkeypatch.setattr(w.auto_catalog, "discover_and_persist_query", yavas)
    t = time.time()
    d = ara("iphone 15 512 gb mor")
    assert time.time() - t < 2
    assert d["araniyor"] and d["yakin_sonuc"]
    assert d["items"][0]["family_name"] == "iPhone 15 128 GB"
    bitti.set()


def test_yalniz_aksesuar_cikarsa_urun_aranir(monkeypatch):
    istenen = []
    monkeypatch.setattr(w.auto_catalog, "discover_and_persist_query", lambda query="", detected_gtin="": istenen.append(query))
    w.db.register_product("t1", "Plm", "Galaxy S99 Uyumlu Kılıf", "teknoloji_beyaz_esya", "adet", 1.0)
    w.db.conn.execute("""INSERT INTO price_snapshots(product_key, platform, seller_name, title, url, captured_at, sale_price,
        effective_pack_price, effective_unit_price, net_amount) VALUES ('t1','dr','dr','Galaxy S99 Kılıf','https://ornek.com',?,9,9,9,1)""",
                      (datetime.now().isoformat(),))
    w.db.conn.commit()
    w.db.rebuild_catalog_index(["t1"])
    d = ara("galaxy s99")
    assert d["araniyor"] and d["yakin_sonuc"] and len(d["items"]) == 1
    assert not ara("galaxy s99 kılıf")["araniyor"] and not ara("dyson v15")["araniyor"]
    time.sleep(0.2)
    assert istenen == ["galaxy s99"]
