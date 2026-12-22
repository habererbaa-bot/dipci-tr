"""Yanlış modele fiyat yazma hatası (iPhone 15 -> iPhone 16, M4 -> M2). Ağa çıkmaz."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import test_arama  # noqa: E402,F401
import web_app as w  # noqa: E402
from auto_catalog import AutoCatalogEngine  # noqa: E402
from memory_db import PriceMemoryDB  # noqa: E402
from variant_guard import ayni_model, teklif_uyumlu  # noqa: E402

I16 = "Apple iPhone 16 128 GB"


@pytest.mark.parametrize("urun,teklif", [
    (I16, "Apple iPhone 13 128 GB Siyah"), (I16, "iPhone 15 128 GB Mavi"), (I16, "iPhone 16 Pro 128 GB"),
    (I16, "iPhone 16e 128 GB"), (I16, "iPhone 16 256 GB"), (I16, "Yenilenmiş iPhone 11 64 GB"),
    (I16, "Yenilenmiş iPhone 16 128 GB"), (I16, "Algida Maraş Usulü Dondurma 1 L"),
    ("Apple MacBook Air M2 16 GB 256 GB", "Apple MacBook Air M4 16 GB 256 GB"),
    ("Samsung Galaxy S25 256 GB", "Samsung Galaxy S25 Ultra 256 GB"),
    ("Koçtaş Makyaj Masası 1", "Makyaj Masası 2"), ("Printwell Crg-054 Toner", "Printwell Tk-18 Toner"),
    ("Philips Airfryer HD9650/90 XXL", "Philips Airfryer NA322/00 4.2 lt"),
])
def test_baska_modelin_teklifi_reddedilir(urun, teklif):
    assert not teklif_uyumlu(urun, teklif)


@pytest.mark.parametrize("urun,teklif", [
    (I16, "Apple iPhone 16 128GB Siyah MYEA3TU/A"), (I16, "iPhone16 128 GB Beyaz Cep Telefonu (Apple Türkiye Garantili)"),
    ("Apple MacBook Air M4 16 GB 256 GB SSD", "Apple Macbook Air 13.6 inç M4 16GB 256GB SSD macOS 2025"),
    ("Philips Airfryer HD9650/90 XXL Avance 7.3 lt", "Philips HD9650/90 Avance Collection Yağsız Fritöz"),
    ("Lego Shrek Donkey & Puss 72423", "LEGO 72423 Şrek, Eşek ve Çizmeli Kedi"),
    ("La Roche-Posay Anthelios UVmune 400 Invisible Fluid 50 ml 50 Faktör", "Anthelios UVMUNE 400 Fluid SPF50+ 50 ml"),
    ("Dyson V15 Detect Absolute Kablosuz Süpürge", "Dyson V15 Detect Absolute"), ("Sony Playstation 5 Slim Digital", "PS5 Slim Digital Konsol"),
    ("Eker Ayran 1.5 Lt", "Eker Ayran 1,5 L"), ("Papia Tuvalet Kağıdı 32 Rulo", "Papia 32'li Tuvalet Kağıdı 3 Katlı"),
    ("Apple AirPods Pro 2. Nesil Type-C", "Apple AirPods Pro (2. Nesil) USB-C MTJV3TU/A"),
    ("İthaki Yayınları 3Üz", "3Üz"), ("Metis Yayınları 995 Km", "995 Km"), ("İnfostar Macbook Pro Mgx92ll/a, Mgx92tu/a", "Mgx92tu-a Batarya"),
    ("Kiwi KEP-6810 Epilasyon Aleti", "Kiwi KEP6810 Şarjlı Epilatör"),
])
def test_ayni_urunun_teklifi_kalir(urun, teklif):
    assert teklif_uyumlu(urun, teklif)


def test_urun_adi_eslesmesi():
    assert ayni_model("iPhone 16 128 GB", "iPhone 16 128GB")
    for a, b in (("iPhone 15 128 GB", "iPhone 16 128 GB"), ("MacBook Air M2", "MacBook Air M4"), ("Deneme 11 Set", "Deneme 13 Set")):
        assert not ayni_model(a, b)


def test_yeni_model_ayri_urun_acar_eski_yanlis_kayit_gorunmez(tmp_path):
    db = PriceMemoryDB(tmp_path / "m.db")
    m = AutoCatalogEngine(db)

    def yaz(ad, fiyat, magaza="teknosa"):
        return m.persist_offers_for_product("Apple", ad, [{"platform": magaza, "seller_name": magaza, "title": ad, "price": fiyat,
                                                          "url": "https://ornek.com/a"}], category_hint="teknoloji_beyaz_esya")
    k16, k15 = yaz("Apple iPhone 16 128 GB", 60000), yaz("Apple iPhone 15 128 GB", 53799)
    assert k16 != k15
    # Eskiden yazılmış yanlış kayıt
    db.conn.execute("""INSERT INTO price_snapshots(product_key, platform, seller_name, title, url, captured_at, sale_price,
        effective_pack_price, effective_unit_price, net_amount) VALUES (?,'pttavm','ptt','iPhone 13 128 GB','https://ornek.com/b',?,42759,42759,42759,1)""",
                    (k16, datetime.now().isoformat()))
    db.conn.commit()
    db.rebuild_catalog_index([k16])
    assert db.conn.execute("SELECT best_pack_price FROM product_catalog_index WHERE product_key = ?", (k16,)).fetchone()[0] == 60000
    assert [q.sale_price for q in db.get_latest_market_quotes(k16)] == [60000]
    assert db.conn.execute("SELECT COUNT(*) FROM price_snapshots WHERE product_key = ?", (k16,)).fetchone()[0] == 2  # silinmedi


def test_genis_arama(monkeypatch):
    simdi = datetime.now().isoformat()
    n = 20300
    w.db.conn.executemany(
        "INSERT OR REPLACE INTO product_catalog_index(product_key, brand, family_name, category, base_unit, search_norm, offer_count, "
        "best_pack_price, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
        [(f"tb{i}", "Tablomega", f"Kanvas Tablo {i}", "ev_yasam_mutfak", "adet", f"tablomega kanvas tablo {i}", 2 if i < 5 else 1, 10, simdi)
         for i in range(n)])
    w.db.conn.commit()
    d = test_arama.ara("tablo")
    assert d["pagination"]["total_matching"] == n and len(d["items"]) == 72
    assert [x["offer_count"] for x in d["items"][:6]] == [2] * 5 + [1]
    assert len({x["product_key"] for x in d["items"]}) == 72


def test_amazon_ortaklik_etiketi_bizim():
    from lens_engine import AMAZON_ASSOCIATE_TAG as T, _apply_affiliate_url as f
    assert f("https://www.amazon.com.tr/dp/B0X?tag=akakcetr-21&th=1") == f"https://www.amazon.com.tr/dp/B0X?tag={T}&th=1"
    assert f("https://www.amazon.com.tr/dp/B0X") == f"https://www.amazon.com.tr/dp/B0X?tag={T}"


def test_marka_onbellegi_ayni_urunu_bulur_ve_hizlidir(tmp_path):
    import time
    from auto_catalog import AutoCatalogEngine
    from memory_db import PriceMemoryDB
    db = PriceMemoryDB(tmp_path / "m.db")
    db.conn.executemany(
        "INSERT INTO canonical_products(product_key, brand, family_name, category, base_unit, reference_net_amount) "
        "VALUES (?, 'Philips', ?, 'teknoloji_beyaz_esya', 'adet', 1)", [(f"p{i}", f"Seri Cihaz Kodlu Kx{i}") for i in range(20000)])
    db.conn.commit()
    m = AutoCatalogEngine(db)
    def yaz(ad, fiyat):
        return m.persist_offers_for_product("Philips", ad, [{"platform": "n11", "seller_name": "n11", "title": ad, "price": fiyat,
                                                             "url": "https://n11.com/x"}], commit=False, update_index=False)
    ilk = yaz("Azur Buharlı Ütü Dst8031", 900.0)
    assert yaz("Buharlı Ütü Azur Dst8031", 950.0) == ilk  # yeni açılan ürün önbellekte de var
    t = time.time()
    for i in range(20):
        yaz(f"Yepyeni Blender Hr{3000 + i}", 500.0 + i)
    assert time.time() - t < 1.5
    assert db.conn.execute("SELECT COUNT(*) FROM canonical_products").fetchone()[0] == 20021


def test_kesin_ayni():
    from variant_guard import kesin_ayni as k
    for a, b in (("Audi A3 Jant", "Audi Tt Jant"), ("Dienni Dolap 44x44x243", "Dienni Dolap 60x44x163"),
                 ("Alvinka Mb-e90s45s40-2", "Alvinka Mb-e90s40s45-2"), ("Vivense Milda 55 140x200", "Vivense Milda 55 100x300"),
                 ("Süsle Albüm Pembe", "Süsle Albüm Mavi"), ("Citroen C1 Kolçak İnce Bej", "Citroen C1 Kolçak Kalın Siyah"),
                 ("Startcar S5 Kılıf Bej Elit", "Startcar S5 Kılıf Füme Exclusive")):
        assert not k(a, b), (a, b)
    assert k("Apple iPhone 16 128 GB", "Apple iPhone 16 128 GB Siyah")
