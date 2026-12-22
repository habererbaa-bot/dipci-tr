"""Ürün birleştirme, liste yenileme ve barkod düzeltmeleri. Ağa çıkmaz."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import test_arama  # noqa: E402,F401  (geçici veritabanı yolunu ayarlar)
import urun_birlestir as ub  # noqa: E402
import web_app as w  # noqa: E402
from auto_catalog import deterministic_ean13  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from indeks_tazele import calis  # noqa: E402
from memory_db import PriceMemoryDB  # noqa: E402


def ekle(db, k, marka, ad, fiyat, magaza, zaman=None):
    db.register_product(k, marka, ad, "teknoloji_beyaz_esya", "adet", 1.0)
    db.conn.execute(
        """INSERT INTO price_snapshots(product_key, platform, seller_name, title, url, captured_at, sale_price,
           effective_pack_price, effective_unit_price, net_amount) VALUES (?,?,?,?,?,?,?,?,?,1)""",
        (k, magaza, magaza, ad, f"https://ornek.com/{k}", (zaman or datetime.now()).isoformat(), fiyat, fiyat, fiyat))
    db.conn.commit()


@pytest.fixture
def db(tmp_path):
    return PriceMemoryDB(tmp_path / "b.db")


def ciftler(db):
    db.rebuild_catalog_index()
    return {(a[0], d[0]) for _, a, d in ub.adaylar(db)}


def test_birlesmesi_gerekenler(db):
    ekle(db, "a1", "Philips", "Airfryer HD9650/90 XXL 7.3 lt Yağsız Fritöz", 8800, "trendyol")
    ekle(db, "a2", "Philips", "HD9650/90 Airfryer XXL Fritöz 7.3 lt", 8500, "default")
    ekle(db, "b1", "Lego", "Botanicals Pembe Gül Buketi 10374", 2339, "dr")
    ekle(db, "b2", "Lego", "10374 Pembe Güller", 2400, "trendyol")
    ekle(db, "c1", "Dyson", "Airwrap Origin Saç Şekillendirici", 18000, "dr")
    ekle(db, "c2", "Popüler", "Dyson Saç Şekillendirici Airwrap Origin", 18500, "default")
    ekle(db, "d1", "Kiwi", "KEP-6810 Epilasyon Aleti", 546, "default")
    ekle(db, "d2", "Kiwi", "Kep-6810 Şarjlı Epilasyon Cihazı Beyaz 20 W", 615, "koctas")
    assert {frozenset(x) for x in ciftler(db)} == {
        frozenset(x) for x in (("a1", "a2"), ("b1", "b2"), ("c1", "c2"), ("d1", "d2"))}


def test_ayri_kalmasi_gerekenler(db):
    for i, (marka, x, y, fx, fy, mx, my) in enumerate([
        ("Apple", "iPhone 16 MYY73ZM Siyah Kılıf Silikon", "iPhone 16 MYY73ZM Mavi Kılıf Silikon", 1000, 1000, "dr", "default"),   # renk
        ("Samsung", "Galaxy SM-S931B Telefon 128 GB", "Galaxy SM-S931B Telefon 256 GB", 40000, 45000, "dr", "default"),          # kapasite
        ("Philips", "Airfryer HD9880 Fritöz", "Airfryer HD9880 Uyumlu Izgara Teli", 900, 850, "dr", "default"),                  # aksesuar
        ("Bosch", "WGA254 Çamaşır Makinesi", "WGA254 Çamaşır Makinesi Beyaz Eşya", 20000, 60000, "dr", "default"),               # fiyat uçurumu
        ("Vestel", "CMI9712 Çamaşır Makinesi", "CMI9712 Makine", 20000, 20500, "dr", "dr"),                                      # aynı mağaza
        ("Sony", "WH1000XM5 Kulaklık", "WH1000XM4 Kulaklık", 9000, 8000, "dr", "default"),                                       # model
        ("Can Yayınları", "Suç ve Ceza Ciltli Özel Baskı", "Suç ve Ceza Ciltli Özel Baskı 2 li", 300, 320, "dr", "default"),      # adet
        ("Dell", "Tower QVT1260 i7 16GB Ubuntu", "Tower QVT1260 i7 16GB Windows 11 Pro", 59999, 77229, "koctas", "default"),      # işletim sistemi
        ("Daikin", "ATXF50F Sensira Klima", "ATXF50F Sensira Klima Montaj Dahil", 53475, 73921, "koctas", "default"),            # montaj
        ("Powertec", "TR901 Fön Makinesi", "TR-901 Fön Makinesi + Vigo", 1089, 1149, "koctas", "default"),                       # yanında ürün
        ("Bosch", "AdvancedShear 18V-10 Akülü Budama Makinesi", "GFP 18v-10 Akülü Gres Tabancası", 6587, 9639, "koctas", "default"),
        ("Tontilika", "Çöl Temalı Ahşap Tablo Seti-30x42", "Doğa Temalı Ahşap Tablo Seti-30x42", 599, 599, "koctas", "trendyol"),
        ("Shimano", "Deore CS-M4100-10 10 Vites 11-46T Ruble", "Kaset Deore 10 Vites 11-42t Cs-m4100-10", 2697, 3210, "koctas", "default"),
        ("Giz Home", "Kilim 1718225a 120x180 Brown", "Kilim 1718225a 120x180 Gold", 1899, 1899, "koctas", "default"),
        ("Altus", "ALA310HW ALA535HW Ankastre Set", "ALA310HW ALA535HW Beyaz Ankastre 3 Set", 24337, 25784, "koctas", "default"),
        ("Bosch", "Climate 2001 CL2001U W 35 E A++ 12000 BTU Inverter Klima", "Climate 2001 CL2001U W 53 E A++ 18000 BTU Inverter Klima", 23751, 30449, "koctas", "default"),
        ("Timberland", "TB0A41W7EDM1 Low Lace Up Bot", "TB0A41W7EDM1 Mid Lace Up Bot", 5000, 5200, "dr", "default"),
        ("Fressi", "Fr-sm2503 Allegro Stand Mikser Kıyma Sucuk Aparatı", "Fr-sm2503 Allegro Stand Mikser Salata Dilimleme Aparatı", 1000, 900, "koctas", "default"),
        ("Asus", "Prime B850-plus Wifi Ddr5 Am5 Atx", "TUF Gaming B850-PLUS Wi-Fi AM5 DDR5 ATX Anakart", 14159, 14499, "koctas", "default"),
        ("İnfostar", "Lenovo Ideapad Yoga 530-14arr Batarya Pil", "Lenovo Ideapad Yoga 530-14arr Şarj Aleti", 999, 785, "dr", "koctas"),
        ("Zilan", "Zln2816 Ceviz Kurabiye Yapma Makinesi", "Zln2816 Waffle Makinesi", 900, 950, "koctas", "default"),
        ("Singer", "Simple 3223r Dikiş ve Nakış Makinesi - Fuşya", "Simple 3223R Kırmızı Dikiş Makinesi", 7406, 7303, "koctas", "default"),
        ("Orcamp", "Alüminyum El Tostu Out-1600", "Granit Kaplama El Tostu OUT-1600", 1091, 991, "koctas", "default"),
        ("Samsung", "SM-S931B Telefon 128 GB", "SM-S931B Telefon", 40000, 42000, "dr", "default"),                               # kapasite belirsiz
    ]):
        ekle(db, f"x{i}", marka, x, fx, mx)
        ekle(db, f"y{i}", marka, y, fy, my)
    assert ciftler(db) == set()


def test_uygula_ve_geri_al(db):
    ekle(db, "a1", "Philips", "Airfryer HD9650/90 Fritöz", 8800, "trendyol")
    ekle(db, "a2", "Philips", "HD9650/90 Airfryer Fritöz", 8500, "default")
    db.rebuild_catalog_index()
    onceki = [tuple(r) for r in db.conn.execute("SELECT id, product_key FROM price_snapshots ORDER BY id")]
    assert ub.uygula(db, ub.adaylar(db)) == 1
    r = db.conn.execute("SELECT product_key, offer_count, best_pack_price FROM product_catalog_index").fetchall()
    assert [tuple(x) for x in r] == [("a1", 2, 8500.0)]
    assert ub.yeni_anahtar(db.conn, "a2") == "a1"
    assert ub.geri_al(db) == 1
    assert [tuple(r) for r in db.conn.execute("SELECT id, product_key FROM price_snapshots ORDER BY id")] == onceki
    assert db.conn.execute("SELECT COUNT(*) FROM product_catalog_index").fetchone()[0] == 2


def test_eski_adres_yonlenir_ve_urun_yeniden_ayrilmaz():
    ekle(w.db, "z1", "Philips", "Airfryer HD1111/22 Fritöz", 8800, "trendyol")
    ekle(w.db, "philips_hd1111_22_airfryer_fritoz", "Philips", "HD1111/22 Airfryer Fritöz", 8500, "default")
    w.db.rebuild_catalog_index()
    ub.uygula(w.db, [c for c in ub.adaylar(w.db) if c[1][0] == "philips_hd1111_22_airfryer_fritoz" or c[1][0] == "z1"])
    yeni = ub.yeni_anahtar(w.db.conn, "z1") or ub.yeni_anahtar(w.db.conn, "philips_hd1111_22_airfryer_fritoz")
    eski = "z1" if yeni != "z1" else "philips_hd1111_22_airfryer_fritoz"
    c = TestClient(w.app)
    r = c.get(f"/urun/{eski.replace('_', '-')}", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == f"/urun/{yeni.replace('_', '-')}"
    assert len(c.get(f"/api/products/{eski}").json()["offers"]) == 2


def test_uydurma_barkod_gosterilmez_gercek_barkod_kaydedilir():
    k = "u1"
    w.db.register_barcode(deterministic_ean13(k), k, "1 adet", 1)
    h = TestClient(w.app).get(f"/urun/{k}").text
    assert "gtin13" not in h and "Resmi Barkod" not in h
    teklif = [{"platform": "dr", "seller_name": "D&R", "title": "Marka Deneme Saksı Büyük", "price": 50.0, "url": "https://ornek.com/s"}]
    k1 = w.auto_catalog.persist_offers_for_product("Marka", "Marka Deneme Saksı Büyük", teklif)
    k2 = w.auto_catalog.persist_offers_for_product("Marka", "Marka Deneme Saksı Büyük", teklif, gtin="4006381333931")
    assert k1 == k2 == w.db.lookup_by_barcode("4006381333931")["product_key"]


def test_eski_kalan_liste_satiri_yenilenir(db):
    ekle(db, "a1", "Philips", "Ütü", 1000, "dr", datetime.now() - timedelta(hours=5))
    db.rebuild_catalog_index()
    ekle(db, "a1", "Philips", "Ütü", 800, "dr", datetime.now() + timedelta(seconds=1))
    assert calis(db)["yenilenen"] == 1
    assert db.conn.execute("SELECT best_pack_price FROM product_catalog_index").fetchone()[0] == 800


def test_liste_yenileme_kilidi_parcalar_arasinda_birakir(db, tmp_path, monkeypatch):
    import fcntl
    import indeks_tazele as it
    import yazici_kilidi as yk
    kilit = tmp_path / "k.lock"
    kilit.write_text("")
    monkeypatch.setattr(yk, "KILIT", str(kilit))
    ekle(db, "a1", "Philips", "Ütü", 1000, "dr")
    with open(kilit) as f:
        monkeypatch.setattr(it.time, "sleep", lambda s: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB))  # serbest değilse hata
        assert calis(db)["yenilenen"] == 1


def test_flock_ile_baslayan_is_indirirken_kilidi_birakir(tmp_path):
    import os
    import subprocess
    k = tmp_path / "k.lock"
    k.write_text("")
    kod = ("import subprocess, sys; sys.path.insert(0, sys.argv[1]); import yazici_kilidi as y\n"
           "dene = lambda: subprocess.run(['flock', '-n', y.KILIT, 'true']).returncode\n"
           "a = dene()\nwith y.serbest():\n    b = dene()\nprint(a, b, dene())")
    kok = str(Path(__file__).resolve().parent.parent)
    r = subprocess.run(["flock", str(k), sys.executable, "-c", kod, kok], capture_output=True, text=True, timeout=30,
                       env={**os.environ, "DIPCI_YAZICI_KILIDI": str(k)})
    assert r.stdout.split() == ["1", "0", "1"], r.stderr


def test_yenileme_arama_dizinini_sismez(db):
    ekle(db, "a1", "Philips", "Ütü", 1000, "dr")
    for _ in range(3):
        db.rebuild_catalog_index(["a1"])
    assert db.conn.execute("SELECT COUNT(*) FROM product_search_fts").fetchone()[0] == 1


def test_arama_dizini_onarimi(db):
    """Satır numarası kaymış dizin: onarım kimseyi aramadan düşürmez, sonrasında yenileme başkasının satırını silmez."""
    import arama_dizini_temizle as t
    adlar = {"a1": "Ütü", "a2": "Süpürge", "a3": "Kettle", "a4": "Blender"}
    for k, ad in adlar.items():
        ekle(db, k, "Philips", ad, 1000, "dr")
    db.rebuild_catalog_index()
    satir = db.conn.execute("SELECT rowid, product_key, search_norm FROM product_catalog_index ORDER BY rowid").fetchall()
    db.conn.execute("DELETE FROM product_search_fts")
    for r in satir[:3]:  # bir kayık: ilk ürünün satırı ikincinin numarasında; dördüncü ürün hiç yok
        db.conn.execute("INSERT INTO product_search_fts(rowid, product_key, search_norm) VALUES (?, ?, ?)", (r[0] + 1, r[1], r[2]))
    db.conn.execute("INSERT INTO product_search_fts(rowid, product_key, search_norm) VALUES (99, 'a1', 'philips utu')")
    db.conn.commit()
    assert t.durum(db)["aramada_olmayan_urun"] == 1
    t.onar(db, t.uyumsuzlar(db), parca=1)
    assert t.durum(db) == {"dizin_satiri": 4, "urun": 4, "aramada_olmayan_urun": 0, "uyumsuz": 0}
    db.rebuild_catalog_index(["a2"])
    for k, w in (("a1", "utu"), ("a2", "supurge"), ("a3", "kettle"), ("a4", "blender")):
        assert [r[0] for r in db.conn.execute(
            "SELECT product_key FROM product_search_fts WHERE product_search_fts MATCH ?", (w + "*",))] == [k]


def test_eski_tetikleyiciler_degisir(db):
    import arama_dizini_temizle as t
    c = db.conn
    for ad in ("ai", "au", "ad"):
        c.execute(f"DROP TRIGGER trg_catidx_fts_{ad}")
    # canlıdaki eski biçim: product_key ile siler, kendi rowid'ini verir
    c.execute("""CREATE TRIGGER trg_catidx_fts_ai AFTER INSERT ON product_catalog_index BEGIN
        DELETE FROM product_search_fts WHERE product_key = new.product_key;
        INSERT INTO product_search_fts(product_key, search_norm) VALUES (new.product_key, new.search_norm); END""")
    c.execute("INSERT INTO product_search_fts(rowid, product_key, search_norm) VALUES (50, 'yok', 'eski urun')")
    for k, ad in (("a1", "Ütü"), ("a2", "Kettle")):
        ekle(db, k, "Philips", ad, 1000, "dr")
    db.rebuild_catalog_index()
    assert t.durum(db)["uyumsuz"] > 0
    assert t.tetikleyicileri_degistir(db) > 0
    assert t.durum(db)["uyumsuz"] == 0 and t.durum(db)["aramada_olmayan_urun"] == 0
    assert not [r for r in c.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name LIKE 'trg_catidx%'")
                if "product_key =" in r[0]]
    ekle(db, "a3", "Philips", "Blender", 1000, "dr")
    db.rebuild_catalog_index(["a1", "a3"])
    c.execute("UPDATE product_catalog_index SET search_norm = 'philips tost makinesi' WHERE product_key = 'a2'")
    c.execute("DELETE FROM product_catalog_index WHERE product_key = 'a1'")
    c.commit()
    ara = lambda w: [r[0] for r in c.execute("SELECT product_key FROM product_search_fts WHERE product_search_fts MATCH ?", (w,))]
    assert (ara("utu*"), ara("kettle"), ara("tost"), ara("blender")) == ([], [], ["a2"], ["a3"])
    assert t.durum(db)["uyumsuz"] == 0


def test_guvenli_grup(db):
    from urun_birlestir import adaylar, guvenli
    for a, b, marka, x, y, kat in (("n1", "n2", "Nike", "Court Vision DH2987-100 Beyaz Ayakkabı", "Court Vision DH2987-100 Spor Ayakkabı", "giyim_aksesuar"),
                                   ("k1", "k2", "Kiwi", "KEP-6810 Epilasyon Aleti", "Kep-6810 Epilasyon Cihazı", "teknoloji_beyaz_esya")):
        ekle(db, a, marka, x, 1000, "dr")
        ekle(db, b, marka, y, 1050, "koctas")
        db.conn.execute("UPDATE canonical_products SET category = ? WHERE product_key IN (?, ?)", (kat, a, b))
    db.rebuild_catalog_index()
    c = adaylar(db)
    assert len(c) == 2 and [{x[1][0], x[2][0]} for x in guvenli(c)] == [{"n1", "n2"}]


def test_son_kayit_yanlissa_onceki_dogru_teklif_gorunur(db):
    from datetime import datetime, timedelta
    db.register_product("ip16", "Apple", "iPhone 16 128 GB", "teknoloji_beyaz_esya", "adet", 1.0)
    for gun, ad, f in ((2, "Apple iPhone 16 128 GB Siyah", 69000), (1, "Apple iPhone 13 128 GB", 42000), (9, "Apple iPhone 16 128 GB", 60000)):
        db.conn.execute("INSERT INTO price_snapshots(product_key,platform,seller_name,seller_type,seller_rating,title,url,captured_at,sale_price,"
                        "effective_pack_price,effective_unit_price,net_amount,pack_tier) VALUES ('ip16','pttavm','PTT','OFFICIAL',9.5,?,'https://x.com',?,?,?,?,1,'SINGLE')",
                        (ad, (datetime.now() - timedelta(days=gun)).isoformat(), f, f, f))
    db.conn.commit()
    db.rebuild_catalog_index(["ip16"])
    r = db.conn.execute("SELECT offer_count, best_pack_price FROM product_catalog_index WHERE product_key = 'ip16'").fetchone()
    assert tuple(r) == (1, 69000)
    assert [q.effective_pack_price for q in db.get_latest_market_quotes("ip16")] == [69000]
