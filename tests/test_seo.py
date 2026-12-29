"""Google'a verilen sayfalar. Ağa çıkmaz; geçici veritabanı kullanır."""
from datetime import datetime

import test_arama  # noqa: F401  (geçici veritabanını kurar)
import web_app as w
from fastapi.testclient import TestClient

GOOGLEBOT = {"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"}
TARAYICI = {"user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/140 Safari/537.36"}


def setup_module():
    w.db.register_product("seo_urun", "Arzum", "Okka Kahve Makinesi", "ev_yasam_mutfak", "adet", 1.0)
    w.db.register_product("seo_fiyatsiz", "Arzum", "Fiyatsız Ürün", "ev_yasam_mutfak", "adet", 1.0)
    simdi = datetime.now().isoformat()
    for m in range(2):
        w.db.conn.execute(
            """INSERT INTO price_snapshots(product_key, platform, seller_name, title, url, captured_at, sale_price,
               effective_pack_price, effective_unit_price, net_amount) VALUES (?,?,?,?,?,?,?,?,?,1)""",
            ("seo_urun", f"m{m}", f"Magaza{m}", "Arzum Okka Kahve Makinesi", f"https://ornek.com/s/{m}", simdi, 500, 500, 500))
    w.db.conn.commit()
    w.db.rebuild_catalog_index()


def al(yol, ua=GOOGLEBOT):
    return TestClient(w.app).get(yol, headers=ua, follow_redirects=False)


def test_urun_sayfasi_dizine_acik_ve_sahte_puansiz(monkeypatch):
    monkeypatch.setattr(w.social_service, "list_product_posts",
                        lambda k: [{"author_name": "A", "created_at": "2026-12-01", "content": "iyi"}])
    r = al("/urun/seo-urun")
    assert r.status_code == 200 and 'content="index, follow' in r.text
    assert "AggregateRating" not in r.text and "ratingValue" not in r.text
    assert "og-cover.svg" not in r.text and "2 Mağaza" in r.text


def test_fiyatsiz_urun_dizine_girmez():
    r = al("/urun/seo-fiyatsiz")
    assert r.status_code == 200 and 'content="noindex, follow"' in r.text
    assert "0.00 TL" not in r.text.split("</head>")[0]


def test_olmayan_adres_robota_404_ziyaretciye_gercek_adres(monkeypatch):
    cagri = []
    monkeypatch.setattr(w.auto_catalog, "discover_and_persist_query", lambda **k: cagri.append(k) or "seo_urun")
    assert al("/urun/olmayan-bir-urun").status_code == 404 and not cagri
    r = al("/urun/olmayan-bir-urun", TARAYICI)
    assert r.status_code == 302 and r.headers["location"] == "/urun/seo-urun"


def test_marka_sayfasi(monkeypatch):
    import seo_engine
    simdi = datetime.now().isoformat()
    for i, marka in enumerate(["IŞIK", "Işık", "Işık", "Işık", "Işık", "Tekil"]):
        w.db.register_product(f"mrk{i}", marka, f"Ürün {i}", "ev_yasam_mutfak", "adet", 1.0)
        for m in range(2):
            w.db.conn.execute(
                """INSERT INTO price_snapshots(product_key, platform, seller_name, title, url, captured_at, sale_price,
                   effective_pack_price, effective_unit_price, net_amount) VALUES (?,?,?,?,?,?,?,?,?,1)""",
                (f"mrk{i}", f"m{m}", f"M{m}", f"{marka} Ürün {i}", f"https://ornek.com/m/{i}/{m}", simdi, 100, 100, 100))
    w.db.conn.commit()
    w.db.rebuild_catalog_index()
    monkeypatch.setitem(seo_engine._MARKA, "zaman", 0.0)
    monkeypatch.setitem(seo_engine._MARKA, "harita", {})
    r = al("/marka/isik")
    assert r.status_code == 200 and "<h1>Işık Fiyatları</h1>" in r.text
    assert r.text.count('href="/urun/mrk') == 5  # yazımı farklı aynı marka tek sayfada
    assert 'rel="canonical" href="https://dipci.tr/marka/isik"' in r.text
    assert '"initialBrand": "Işık"' in r.text
    assert al("/marka/tekil").status_code == 404 and al("/marka/isik?sayfa=9").status_code == 404
    assert "https://dipci.tr/marka/isik" in al("/sitemap-brands.xml").text
    assert "sitemap-brands.xml" in al("/sitemap.xml").text
    assert 'href="/marka/isik"' in al("/urun/mrk1").text


def test_basinca_baglantilari_nofollow():
    import re
    for yol in ("/", "/kurumsal", "/urun/seo-urun"):
        baglar = re.findall(r'<a [^>]*href="https://basinca\.com[^>]*>', al(yol).text)
        assert baglar and all("nofollow" in b for b in baglar), yol
