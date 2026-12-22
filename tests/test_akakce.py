"""Akakçe işi yarıda kesilse de toplanan fiyat listeye yansımış olmalı. Ağa çıkmaz."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import test_arama  # noqa: E402,F401
import akakce_katalog as ak  # noqa: E402
from memory_db import PriceMemoryDB  # noqa: E402

SAYFA = """<script type="application/ld+json">{"@type":"ItemList","itemListElement":[{"item":{"@type":"Product",
"name":"Deneme Süpürge X%d","brand":"Marka%d","offers":{"price":%d}}}]}</script>"""


def test_her_sayfadan_sonra_yansir_ve_suresinde_biter(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    n = {"i": 0}

    def getir(url):
        n["i"] += 1
        if n["i"] == 3:
            raise KeyboardInterrupt  # bekçinin işi kesmesi
        return SAYFA % (n["i"], n["i"], 100 * n["i"])

    monkeypatch.setattr(ak, "KOK", tmp_path)
    monkeypatch.setattr(ak, "DURUM", tmp_path / "d.json")
    monkeypatch.setattr(ak, "kategoriler", lambda: [{"slug": "supurge", "grup": "elektronik"}])
    monkeypatch.setattr(ak, "getir", getir)
    try:
        ak.calis(5, 2, 0)
    except KeyboardInterrupt:
        pass
    db = PriceMemoryDB(tmp_path / "data" / "dipci_platform.db")
    assert db.conn.execute("SELECT COUNT(*) FROM product_catalog_index WHERE offer_count = 1").fetchone()[0] == 2
    n["i"] = 10
    assert ak.calis(1000, 2, 0.05, sure=0.3)["sayfa_okunan"] < 20
