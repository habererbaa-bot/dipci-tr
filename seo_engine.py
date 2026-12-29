"""
dipci.tr — Kurumsal Kimlik, Google Rich Snippets (Schema.org JSON-LD), SSR Meta Enjeksiyonu,
Dinamik XML Sitemap Ailesi, Barkod SEO Sayfaları, IndexNow ve AI Arama (llms.txt) Altyapısı.
"""

import html
import json
import re
import threading
import time
from datetime import datetime
from typing import Dict, List, Optional

from audit_engine import MarketDedektifiAuditEngine
from memory_db import PriceMemoryDB
from social_community import SocialCommunityService

CANONICAL_ORIGIN = "https://dipci.tr"
BRAND_NAME = "dipci.tr"
BRAND_SLOGAN = "Sahte İndirimi Değil, Gerçek Birim Dibi Yakala"
INDEXNOW_KEY = "dipci2026tr90daypriceindexkey"

CATEGORY_META: Dict[str, Dict[str, str]] = {
    "gida": {
        "slug": "gida",
        "title": "Süpermarket & Temel Gıda En Ucuz Kg/Litre Birim Fiyatları",
        "desc": "Peynir, yağ, bakliyat, çay, kahve ve temel gıdada gizli gramaj küçültmeyi (shrinkflation) yakalayan 90 günlük gerçek kg/litre fiyat hafızası.",
    },
    "temizlik": {
        "slug": "temizlik",
        "title": "Ev & Temizlik Ürünleri En Ucuz Birim Fiyatları (TL/Yıkama & Rulo)",
        "desc": "Bulaşık kapsülü, çamaşır deterjanı ve kağıt ürünlerinde paket oyununa gelmeden 1 yıkama ve rulo bazında en dip fiyatları karşılaştırın.",
    },
    "kisisel_bakim": {
        "slug": "kisisel-bakim",
        "title": "Kozmetik, Dermokozmetik & Kişisel Bakım En Ucuz Birim Fiyatları",
        "desc": "Şampuan, diş macunu, güneş kremi, cilt bakımı ve kişisel bakımda ml/litre birim maliyetini mağazalar arasında karşılaştırın.",
    },
    "anne_bebek": {
        "slug": "anne-bebek",
        "title": "Anne & Bebek Bezi, Mama En Ucuz Adet/Birim Fiyatları",
        "desc": "Bebek bezi, ıslak mendil ve devam sütlerinde koli tuzağına düşmeden tekli adet birim maliyetini resmi satıcı garantisiyle bulun.",
    },
    "teknoloji_beyaz_esya": {
        "slug": "teknoloji-beyaz-esya",
        "title": "Elektronik, Telefon, TV & Bilgisayar En Ucuz Fiyat Karşılaştırma",
        "desc": "Cep telefonu, kulaklık, bilgisayar, televizyon ve beyaz eşyada tüm online mağazaların güncel kasa ve taksitli reel fiyatlarını inceleyin.",
    },
    "ev_yasam_mutfak": {
        "slug": "ev-yasam-mutfak",
        "title": "Küçük Ev Aletleri, Süpürge & Mutfak En Ucuz Fiyat Karşılaştırma",
        "desc": "Kahve makinesi, robot süpürge, dikey süpürge, airfryer, tencere seti ve mutfak gereçlerinde mağazalar arası en düşük fiyatları karşılaştırın.",
    },
    "evcil_hayvan": {
        "slug": "evcil-hayvan",
        "title": "Petshop, Kedi & Köpek Maması En Ucuz Kg Birim Fiyatları",
        "desc": "Kedi maması, köpek maması, kedi kumu ve evcil hayvan ürünlerinde paket boyutuna göre 1 kg gerçek birim maliyetleri karşılaştırın.",
    },
    "saglik_spor_outdoor": {
        "slug": "saglik-spor-outdoor",
        "title": "Sağlık, Termos, Takviye & Outdoor Fiyat Karşılaştırma",
        "desc": "Çelik termos, vitamin takviyeleri, ağız sağlığı elektroniği ve outdoor ekipmanlarında resmi satıcı fiyatlarını en düşükten en yükseğe görün.",
    },
    "yapi_oto_bahce": {
        "slug": "yapi-oto-bahce",
        "title": "Yapı Market, Oto & Bahçe Ürünleri En Ucuz Fiyat Karşılaştırma",
        "desc": "Matkap, el aletleri, oto lastik ve aksesuar, bahçe makineleri ve yapı market ürünlerinde mağazalar arası en düşük fiyatları görün.",
    },
    "giyim_aksesuar": {
        "slug": "giyim-aksesuar",
        "title": "Giyim, Ayakkabı, Saat & Aksesuar En Ucuz Fiyat Karşılaştırma",
        "desc": "Spor ayakkabı, mont, akıllı olmayan saat, çanta ve aksesuarlarda mağazalar arası en düşük fiyatları karşılaştırın.",
    },
    "kitap_hobi": {
        "slug": "kitap-hobi",
        "title": "Kitap, Müzik & Hobi Ürünleri Fiyat Karşılaştırma",
        "desc": "Kitap, müzik, film, kırtasiye ve hobi ürünlerinde mağazalar arası fiyatları görün.",
    },
}



def _betik_json(obj) -> str:
    """<script> içine güvenli JSON: ürün/satıcı adındaki "</script>" vb. betiği kıramasın (Codex denetimi, 1 Ara 2026)."""
    t = json.dumps(obj, ensure_ascii=False)
    for k in ("<", ">", "&", chr(0x2028), chr(0x2029)):
        t = t.replace(k, "%su%04x" % (chr(92), ord(k)))
    return t

def key_to_slug(product_key: str) -> str:
    return product_key.replace("_", "-").lower()


def slug_to_key(slug: str) -> str:
    return slug.replace("-", "_").lower()


def cat_slug_to_db(cat_slug: str) -> Optional[str]:
    for db_cat, meta in CATEGORY_META.items():
        if meta["slug"] == cat_slug:
            return db_cat
    return None


def build_organization_and_website_schema() -> List[Dict]:
    return [
        {
            "@context": "https://schema.org",
            "@type": "Organization",
            "@id": f"{CANONICAL_ORIGIN}/#organization",
            "name": "dipci.tr",
            "alternateName": "Dipçi — Gerçek Dip Fiyat Radarı",
            "url": CANONICAL_ORIGIN,
            "logo": {
                "@type": "ImageObject",
                "url": f"{CANONICAL_ORIGIN}/static/brand/logo-light.svg?v=8",
                "width": 260,
                "height": 64,
            },
            "description": (
                "Türkiye'nin 90 günlük fiyat hafızası, birim maliyet normalizasyonu, gizli gramaj düşüşü "
                "(shrinkflation) radarı, reyon barkod kamerası ve SMS doğrulamalı tüketici alışveriş ağı."
            ),
            "sameAs": [
                "https://basinca.com",
            ],
            "contactPoint": {
                "@type": "ContactPoint",
                "contactType": "customer support",
                "email": "iletisim@dipci.tr",
                "areaServed": "TR",
                "availableLanguage": ["Turkish"],
            },
        },
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "@id": f"{CANONICAL_ORIGIN}/#website",
            "url": CANONICAL_ORIGIN,
            "name": "dipci.tr",
            "inLanguage": "tr-TR",
            "publisher": {"@id": f"{CANONICAL_ORIGIN}/#organization"},
            "potentialAction": {
                "@type": "SearchAction",
                "target": {
                    "@type": "EntryPoint",
                    "urlTemplate": f"{CANONICAL_ORIGIN}/?q={{search_term_string}}",
                },
                "query-input": "required name=search_term_string",
            },
        },
    ]


# ---- Google'ın ilk okumada gördüğü iç bağlantılar (Kemal, 26 Kas 2026: "ürünlerin Google'da daha hızlı çıkması için çalış").
# Sayfalar JavaScript ile çiziliyordu; ham HTML'de ürünler arası bağlantı yoktu (kategori sayfasında 0). Google yeni ürünü
# yalnız site haritasından buluyor, sayfanın önemini de bağlantılardan ölçüyordu. Bu bloklar sunucuda yazılır, görünürdür.
SSR_CSS = (
    "<style>.dpc-ssr{max-width:72rem;margin:24px auto 96px;padding:0 16px;font-family:Inter,system-ui,sans-serif;color:#0f172a}"
    ".dpc-ssr h2{font-size:15px;font-weight:700;margin:20px 0 10px}.dpc-ssr ul{list-style:none;padding:0;margin:0;"
    "display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:6px 16px}.dpc-ssr li{font-size:13px;line-height:1.4}"
    ".dpc-ssr a{color:#334155;text-decoration:none}.dpc-ssr a:hover{color:#059669;text-decoration:underline}"
    ".dpc-ssr .f{color:#64748b;white-space:nowrap}.dpc-ssr nav{display:flex;flex-wrap:wrap;gap:8px 14px;font-size:13px;margin-top:12px}"
    "@media (min-width:768px){.dpc-ssr{margin-bottom:32px}}</style>"
)
KATEGORI_SAYFA_BOYU = 60
KATEGORI_EN_COK_SAYFA = 200


def _urun_li(r) -> str:
    ad = html.escape(f"{r['brand']} {r['family_name']}".strip())
    fiyat = f" <span class=\"f\">· {r['best_pack_price']:,.0f} TL".replace(",", ".") + (
        f", {int(r['offer_count'])} mağaza" if int(r["offer_count"] or 0) >= 2 else "") + "</span>" if r["best_pack_price"] else ""
    return f'<li><a href="/urun/{key_to_slug(r["product_key"])}">{ad}</a>{fiyat}</li>'


def kategori_baglantilari() -> str:
    return "<nav aria-label=\"Kategoriler\">" + "".join(
        f'<a href="/kategori/{m["slug"]}">{html.escape(m["title"].split(" En Ucuz")[0])}</a>' for m in CATEGORY_META.values()
    ) + "</nav>"


# ---- Marka sayfaları (/marka/arzum): "arzum fiyatları" gibi aramalara karşılık gelen, ürünleri birbirine bağlayan sayfalar.
# Yalnız en az MARKA_EN_AZ ürünü birden çok mağazada bulunan markalar açılır; boş ya da zayıf sayfa üretilmez (26 Ara 2026).
MARKA_EN_AZ = 5
MARKA_HARITA_SURESI = 6 * 3600
MARKA_DISI = {"genel", "diger", "markasiz", "no-brand", "bilinmeyen", "belirtilmemis", "marka-yok", "other"}
_MARKA: Dict = {"zaman": 0.0, "harita": {}}
_MARKA_KILIT = threading.Lock()


def marka_slug(ad: str) -> str:
    t = (ad or "").replace("İ", "i").replace("I", "i").lower()
    t = t.translate(str.maketrans("ıçğöşüâîû", "icgosuaiu"))
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def _marka_haritasi_kur(db: PriceMemoryDB) -> None:
    with _MARKA_KILIT:
        if time.time() - _MARKA["zaman"] <= MARKA_HARITA_SURESI:
            return  # sırada beklerken başkası hazırladı
        harita: Dict[str, Dict] = {}
        for r in db.conn.execute(
                "SELECT brand, COUNT(*) AS n FROM product_catalog_index WHERE offer_count >= 2 GROUP BY brand").fetchall():
            slug = marka_slug(r["brand"])
            if len(slug) < 2 or slug in MARKA_DISI:
                continue
            m = harita.setdefault(slug, {"ad": r["brand"], "adlar": [], "n": 0, "enk": 0})
            m["adlar"].append(r["brand"])
            m["n"] += r["n"]
            if r["n"] > m["enk"]:
                m["ad"], m["enk"] = r["brand"], r["n"]
        _MARKA.update(zaman=time.time(), harita={k: v for k, v in harita.items() if v["n"] >= MARKA_EN_AZ})


def marka_haritasi(db: PriceMemoryDB, bekle: bool = False) -> Dict[str, Dict]:
    """Eskiyince arka planda yenilenir. bekle=True ilk hesabı bekler (yoksa var olan marka sayfası açılışta 404 verirdi)."""
    if time.time() - _MARKA["zaman"] > MARKA_HARITA_SURESI:
        if bekle and not _MARKA["harita"]:
            _marka_haritasi_kur(db)
        elif not _MARKA_KILIT.locked():
            threading.Thread(target=_marka_haritasi_kur, args=(db,), daemon=True).start()
    return _MARKA["harita"]


def marka_listesi_html(db: PriceMemoryDB, slug: str, sayfa: int) -> Optional[Dict]:
    m = marka_haritasi(db, bekle=True).get(slug)
    if not m:
        return None
    son = max(1, min(KATEGORI_EN_COK_SAYFA, (m["n"] + KATEGORI_SAYFA_BOYU - 1) // KATEGORI_SAYFA_BOYU))
    if not 1 <= sayfa <= son:
        return None
    yer = ",".join("?" * len(m["adlar"]))
    rows = db.conn.execute(
        "SELECT product_key, brand, family_name, best_pack_price, offer_count FROM product_catalog_index "
        f"WHERE brand COLLATE NOCASE IN ({yer}) AND offer_count >= 2 ORDER BY offer_count DESC, savings_pct DESC, product_key LIMIT ? OFFSET ?",
        (*m["adlar"], KATEGORI_SAYFA_BOYU, (sayfa - 1) * KATEGORI_SAYFA_BOYU)).fetchall()
    def url(n): return f"/marka/{slug}" + (f"?sayfa={n}" if n > 1 else "")
    sayfalar = sorted({1, 2, sayfa - 1, sayfa, sayfa + 1, son} & set(range(1, son + 1)))
    gezinme = "".join(f'<a href="{url(n)}"' + (' aria-current="page"' if n == sayfa else "") + f">{n}</a>" for n in sayfalar)
    ad = html.escape(m["ad"])
    return {"ad": m["ad"], "n": m["n"], "yol": url(sayfa), "html": (
        f'{SSR_CSS}<section class="dpc-ssr" aria-label="{ad} ürünleri"><h1>{ad} Fiyatları</h1>'
        f'<p>{m["n"]} {ad} ürününün fiyatı mağazalar arasında karşılaştırıldı.</p><ul>{"".join(_urun_li(r) for r in rows)}</ul>'
        f'<nav aria-label="Sayfalar">{gezinme}</nav>{kategori_baglantilari()}</section>')}


def build_brands_sitemap_xml(db: PriceMemoryDB) -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    return _wrap_urlset([{"loc": f"{CANONICAL_ORIGIN}/marka/{s}", "lastmod": today, "changefreq": "daily", "priority": "0.85"}
                         for s in sorted(marka_haritasi(db, bekle=True))])


def benzer_urunler_html(db: PriceMemoryDB, category: str, brand: str, haric: str, adet: int = 24) -> str:
    """Ürün sayfasının altına: aynı markadan ve aynı kategoriden karşılaştırmalı ürünler."""
    try:
        rows = db.conn.execute(
            "SELECT product_key, brand, family_name, best_pack_price, offer_count FROM product_catalog_index "
            # NOCASE şart: marka dizini NOCASE; onsuz tüm tablo taranıyor, ürün sayfası 1+ sn sürüyordu (22 Ara 2026)
            "WHERE brand = ? COLLATE NOCASE AND product_key <> ? AND offer_count >= 1 ORDER BY offer_count DESC LIMIT 8",
            (brand, haric)).fetchall()
        gorulen = {r["product_key"] for r in rows}
        rows += [r for r in db.conn.execute(
            "SELECT product_key, brand, family_name, best_pack_price, offer_count FROM product_catalog_index "
            "WHERE category = ? AND product_key <> ? AND offer_count >= 1 ORDER BY offer_count DESC, savings_pct DESC LIMIT ?",
            (category, haric, adet)).fetchall() if r["product_key"] not in gorulen][: adet - len(rows)]
    except Exception:
        rows = []
    cat = CATEGORY_META.get(category)
    kat_link = (f'<p style="font-size:13px;margin:8px 0 0"><a href="/kategori/{cat["slug"]}">'
                f'{html.escape(cat["title"].split(" En Ucuz")[0])} kategorisindeki tüm ürünler →</a></p>') if cat else ""
    m_slug = marka_slug(brand)
    if m_slug in marka_haritasi(db):
        kat_link += f'<p style="font-size:13px;margin:8px 0 0"><a href="/marka/{m_slug}">Tüm {html.escape(brand)} fiyatları →</a></p>'
    if not rows:
        return ""
    return (f'{SSR_CSS}<section class="dpc-ssr" aria-label="Benzer ürünler"><h2>Benzer ürünlerin fiyat karşılaştırması</h2>'
            f'<ul>{"".join(_urun_li(r) for r in rows)}</ul>{kat_link}{kategori_baglantilari()}</section>')


def kategori_listesi_html(db: PriceMemoryDB, category: str, sayfa: int) -> str:
    """Kategori sayfasına: sunucuda yazılmış, sayfalı ürün listesi (karşılaştırmalı ürünler önde)."""
    cat = CATEGORY_META[category]
    toplam = db.conn.execute("SELECT COUNT(*) FROM product_catalog_index WHERE category = ? AND offer_count >= 1",
                             (category,)).fetchone()[0]
    son = max(1, min(KATEGORI_EN_COK_SAYFA, (toplam + KATEGORI_SAYFA_BOYU - 1) // KATEGORI_SAYFA_BOYU))
    sayfa = max(1, min(sayfa, son))
    rows = db.conn.execute(
        "SELECT product_key, brand, family_name, best_pack_price, offer_count FROM product_catalog_index "
        "WHERE category = ? AND offer_count >= 1 ORDER BY offer_count DESC, savings_pct DESC, product_key LIMIT ? OFFSET ?",
        (category, KATEGORI_SAYFA_BOYU, (sayfa - 1) * KATEGORI_SAYFA_BOYU)).fetchall()
    def url(n): return f"/kategori/{cat['slug']}" + (f"?sayfa={n}" if n > 1 else "")
    sayfalar = sorted({1, 2, 3, sayfa - 2, sayfa - 1, sayfa, sayfa + 1, sayfa + 2, son} & set(range(1, son + 1)))
    gezinme = "".join(f'<a href="{url(n)}"' + (' aria-current="page" style="font-weight:700;color:#059669"' if n == sayfa else "")
                      + f">{n}</a>" for n in sayfalar)
    baslik = html.escape(cat["title"].split(" En Ucuz")[0])
    return (f'{SSR_CSS}<section class="dpc-ssr" aria-label="{baslik} ürünleri"><h2>{baslik}: fiyatı karşılaştırılan ürünler'
            f'{" (sayfa " + str(sayfa) + ")" if sayfa > 1 else ""}</h2><ul>{"".join(_urun_li(r) for r in rows)}</ul>'
            f'<nav aria-label="Sayfalar">{gezinme}</nav>{kategori_baglantilari()}</section>')


def build_product_seo_bundle(
    db: PriceMemoryDB,
    audit_engine: MarketDedektifiAuditEngine,
    social: SocialCommunityService,
    product_key: str,
    focused_gtin: Optional[str] = None,
) -> Optional[Dict]:
    prod = db.conn.execute(
        "SELECT * FROM canonical_products WHERE product_key = ?", (product_key,)
    ).fetchone()
    if not prod:
        return None

    quotes = db.get_latest_market_quotes(product_key)
    trusted = [q for q in quotes if q.seller_type in ("OFFICIAL", "AUTHORIZED") and q.seller_rating >= 8.8]
    active_quotes = sorted(
        trusted if trusted else quotes,
        key=lambda q: (q.effective_pack_price, q.effective_unit_price),
    )
    lead_q = active_quotes[0] if active_quotes else None
    finding = audit_engine.audit_quote(product_key, lead_q) if lead_q else None

    barcodes = [
        b["gtin"]
        for b in db.conn.execute(
            "SELECT gtin FROM product_barcodes WHERE product_key = ?", (product_key,)
        ).fetchall()
    ]
    # Sistemin ürün adından türettiği barkod gerçek değildir: Google'a ve ziyaretçiye "resmi barkod" diye verilmez (22 Ara 2026)
    from auto_catalog import deterministic_ean13  # auto_catalog bu modülü kullanıyor: içeride alınır
    uydurma = deterministic_ean13(product_key)
    primary_gtin = next((g for g in ([focused_gtin] if focused_gtin else []) + barcodes if g != uydurma), "")
    slug = key_to_slug(product_key)
    cat_info = CATEGORY_META.get(prod["category"], {"slug": "genel", "title": "Genel"})

    low_pack = min((q.effective_pack_price for q in active_quotes), default=0.0)
    high_pack = max((q.effective_pack_price for q in active_quotes), default=0.0)
    low_unit = min((q.effective_unit_price for q in active_quotes), default=0.0)

    full_name = f"{prod['brand']} {prod['family_name']}".strip()
    if prod["official_model_code"] and prod["official_model_code"] not in full_name:
        full_name = f"{full_name} ({prod['official_model_code']})"

    if focused_gtin:
        # Barkod sayfası ürün sayfasının kopyası: Google'a asıl adres /urun/ gösterilir (760 bin kopya adres tarama payını yiyordu, 26 Kas)
        canonical_url = f"{CANONICAL_ORIGIN}/urun/{slug}"
        page_title = (
            f"{focused_gtin} Barkodlu {full_name} En Ucuz Fiyatı "
            f"({low_pack:,.2f} TL) | dipci.tr"
        )
    else:
        canonical_url = f"{CANONICAL_ORIGIN}/urun/{slug}"
        page_title = (
            f"{full_name} En Ucuz Fiyatları ({low_pack:,.2f} TL • {len(active_quotes)} Mağaza) | dipci.tr"
        )
    if not active_quotes:
        page_title = f"{full_name} Fiyatı | dipci.tr"

    top_sellers_preview = ", ".join(dict.fromkeys(q.seller_name for q in active_quotes[:4]))
    meta_desc = (
        f"{full_name} en ucuz {low_pack:.2f} TL fiyatla {len(active_quotes)} farklı mağazada ({top_sellers_preview}) "
        f"en düşükten en yükseğe sıralandı. Birim maliyet: {low_unit:.2f} TL/{prod['base_unit']}."
    )

    if not active_quotes:
        meta_desc = f"{full_name} için şu an güncel mağaza fiyatı yok."

    # Schema.org Product + AggregateOffer (En düşükten en yükseğe tüm satıcılar)
    offer_items = [
        {
            "@type": "Offer",
            "url": canonical_url,
            "priceCurrency": "TRY",
            "price": f"{q.effective_pack_price:.2f}",
            "availability": "https://schema.org/InStock",
            "itemCondition": "https://schema.org/NewCondition",
            "seller": {"@type": "Organization", "name": q.seller_name},
        }
        for q in active_quotes[:15]
    ]

    prod_img = (
        prod["image_url"]
        if ("image_url" in prod.keys() and prod["image_url"])
        else f"{CANONICAL_ORIGIN}/static/brand/icon-512.png"
    )
    product_ld: Dict = {
        "@context": "https://schema.org",
        "@type": "Product",
        "@id": f"{CANONICAL_ORIGIN}/urun/{slug}#product",
        "name": full_name,
        "brand": {"@type": "Brand", "name": prod["brand"]},
        "sku": product_key,
        "description": meta_desc,
        "image": [prod_img],
        "offers": {
            "@type": "AggregateOffer",
            "url": canonical_url,
            "priceCurrency": "TRY",
            "lowPrice": f"{low_pack:.2f}",
            "highPrice": f"{high_pack:.2f}",
            "offerCount": len(active_quotes),
            "offers": offer_items,
        },
    }
    if primary_gtin and len(primary_gtin) == 13:
        product_ld["gtin13"] = primary_gtin
    if prod["official_model_code"]:
        product_ld["mpn"] = prod["official_model_code"]

    # Puan/yorum işaretlemesi yok: üyeler yıldız vermiyor. Sabit 4,8 puan yazmak Google'ın sahte yorum kuralına aykırı (26 Ara 2026)
    if not active_quotes:
        product_ld.pop("offers")

    breadcrumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Ana Sayfa", "item": CANONICAL_ORIGIN},
            {
                "@type": "ListItem",
                "position": 2,
                "name": cat_info["title"].split(" En Ucuz")[0],
                "item": f"{CANONICAL_ORIGIN}/kategori/{cat_info['slug']}",
            },
            {"@type": "ListItem", "position": 3, "name": full_name, "item": canonical_url},
        ],
    }

    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": f"{full_name} şu an en ucuz hangi mağazada?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": (
                        f"{full_name} ürünü şu an en düşük birim maliyetle "
                        f"{lead_q.seller_name if lead_q else 'resmi mağaza'} üzerinde "
                        f"{low_pack:.2f} TL ({low_unit:.2f} TL/{prod['base_unit']}) fiyatla satılmaktadır."
                    ),
                },
            },
            {
                "@type": "Question",
                "name": f"{full_name} indirimi gerçek mi, son 90 günde fiyatı düştü mü?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": " ".join(finding.evidence_notes) if (finding and finding.evidence_notes) else meta_desc,
                },
            },
        ],
    }

    ssr_offers_li = "".join(
        f"<li><strong>{html.escape(q.seller_name)}</strong>: {q.effective_pack_price:.2f} TL "
        f"({q.effective_unit_price:.2f} TL/{html.escape(q.base_unit)})</li>"
        for q in active_quotes
    )
    ssr_semantic_block = f"""
    {SSR_CSS}<section id="ssr-seo-snapshot" class="dpc-ssr" aria-label="Fiyat özeti">
      <h1>{html.escape(full_name)} En Ucuz Fiyat ve Birim Maliyet Analizi</h1>
      <p>{html.escape(meta_desc)}</p>
      {f'<p>Resmi Barkod (EAN-13): {html.escape(primary_gtin)}</p>' if primary_gtin else ''}
      <h2>Mağaza Fiyat Karşılaştırma Listesi</h2>
      <ul>{ssr_offers_li}</ul>
    </section>
    """ + benzer_urunler_html(db, prod["category"], prod["brand"], product_key)

    return {
        "product_key": product_key,
        "title": page_title,
        "description": meta_desc,
        "canonical": canonical_url,
        "og_type": "product",
        "price_amount": f"{low_pack:.2f}" if active_quotes else None,
        "image": prod["image_url"] if ("image_url" in prod.keys() and prod["image_url"]) else None,
        "indexable": bool(active_quotes),
        "json_ld_list": build_organization_and_website_schema() + [product_ld, breadcrumb_ld] + ([faq_ld] if active_quotes else []),
        "ssr_html": ssr_semantic_block,
    }


def render_seo_hydrated_spa(
    raw_index_html: str,
    title: str,
    description: str,
    canonical_url: str,
    json_ld_objects: List[Dict],
    ssr_html: str = "",
    initial_product_key: Optional[str] = None,
    initial_view: str = "xray",
    price_amount: Optional[str] = None,
    image_url: Optional[str] = None,
    indexable: bool = True,
    initial_brand: Optional[str] = None,
) -> str:
    """
    Tek sayfa uygulamasını (SPA) Googlebot için tam SSR meta etiketleri, Canonical URL,
    OpenGraph, Twitter Card, Schema.org JSON-LD ve semantik HTML içeriğiyle zenginleştirir.
    """
    esc_title = html.escape(title)
    esc_desc = html.escape(description)
    esc_canon = html.escape(canonical_url)

    # Sosyal önizlemeler SVG göstermez: ürün görseli, yoksa PNG logo
    esc_img = html.escape(image_url or f"{CANONICAL_ORIGIN}/static/brand/icon-512.png")
    robots = "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1" if indexable else "noindex, follow"

    ld_scripts = "\n  ".join(
        f'<script type="application/ld+json">{_betik_json(obj)}</script>'
        for obj in json_ld_objects
    )

    product_meta = ""
    if price_amount:
        product_meta = (
            f'\n  <meta property="product:price:amount" content="{html.escape(price_amount)}" />'
            f'\n  <meta property="product:price:currency" content="TRY" />'
        )

    seo_head = f"""<title>{esc_title}</title>
  <meta name="description" content="{esc_desc}" />
  <meta name="robots" content="{robots}" />
  <link rel="canonical" href="{esc_canon}" />
  <link rel="alternate" hreflang="tr-TR" href="{esc_canon}" />
  <link rel="icon" type="image/svg+xml" href="/static/brand/favicon.svg?v=3" />
  <link rel="icon" type="image/png" sizes="48x48" href="/static/brand/favicon-48.png" />
  <link rel="icon" type="image/png" sizes="96x96" href="/static/brand/favicon-96.png" />
  <link rel="apple-touch-icon" href="/static/brand/apple-touch-icon.png" />
  <link rel="icon" type="image/png" sizes="32x32" href="/static/brand/favicon-32.png" />
  <link rel="manifest" href="/static/manifest.json" />
  <meta name="theme-color" content="#0B132B" />

  <!-- OpenGraph (WhatsApp, Facebook, LinkedIn Önizlemesi) -->
  <meta property="og:site_name" content="dipci.tr" />
  <meta property="og:locale" content="tr_TR" />
  <meta property="og:type" content="{'product' if price_amount else 'website'}" />
  <meta property="og:title" content="{esc_title}" />
  <meta property="og:description" content="{esc_desc}" />
  <meta property="og:url" content="{esc_canon}" />
  <meta property="og:image" content="{esc_img}" />{product_meta}

  <!-- X / Twitter Card -->
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc_title}" />
  <meta name="twitter:description" content="{esc_desc}" />
  <meta name="twitter:image" content="{esc_img}" />

  <!-- Google Rich Snippets (Schema.org JSON-LD) -->
  {ld_scripts}"""

    boot_cfg = {
        "initialProductKey": initial_product_key,
        "initialView": initial_view,
        "canonicalOrigin": CANONICAL_ORIGIN,
    }
    if initial_brand:
        boot_cfg["initialBrand"] = initial_brand
    boot_script = f"<script>window.__DIPCI_BOOT__ = {_betik_json(boot_cfg)};</script>"

    enriched = raw_index_html.replace(
        "<title>dipci.tr — Fiyat Röntgeni, Reyon Kamerası & Doğrulanmış Alışveriş Ağı</title>",
        f"{seo_head}\n  {boot_script}",
    )
    enriched = enriched.replace("</body>", f"{ssr_html}\n</body>")
    return enriched


def build_robots_txt() -> str:
    return f"""User-agent: *
Allow: /
Allow: /urun/
Allow: /barkod/
Allow: /kategori/
Allow: /sepet
Allow: /kurumsal
Disallow: /api/auth/
Disallow: /api/social/posts/*/helpful
Disallow: /api/social/deals/*/vote

# Yapay Zeka ve Arama Motoru Botları İçin Açık İzin (GEO / AI Search)
User-agent: Googlebot
Allow: /

User-agent: OAI-SearchBot
Allow: /

User-agent: PerplexityBot
Allow: /

Host: dipci.tr
Sitemap: {CANONICAL_ORIGIN}/sitemap.xml
"""


SITEMAP_PAGE_SIZE = 5000


def build_llms_txt(db: PriceMemoryDB) -> str:
    total_cnt = db.conn.execute(
        "SELECT COUNT(*) AS c FROM canonical_products WHERE is_private_label = 0"
    ).fetchone()["c"]
    prods = db.conn.execute(
        "SELECT product_key, brand, family_name, base_unit FROM canonical_products WHERE is_private_label = 0 LIMIT 120"
    ).fetchall()
    prod_lines = "\n".join(
        f"- [{r['brand']} {r['family_name']}]({CANONICAL_ORIGIN}/urun/{key_to_slug(r['product_key'])}): "
        f"En düşük mağaza fiyatı, birim maliyet ({r['base_unit']}) ve 90g fiyat geçmişi."
        for r in prods
    )
    return f"""# dipci.tr — Türkiye'nin Çok Mağazalı Fiyat Karşılaştırma ve Birim Maliyet Platformu ({total_cnt}+ Ürün)

> dipci.tr; süpermarket, temizlik, anne-bebek, kişisel bakım, beyaz eşya ve tüketici elektroniği ürünlerinde
> tüm zincir market ve online pazaryerlerini en düşük fiyattan en yükseğe sıralayan, aynı zamanda gerçek birim maliyeti
> (TL/kg, TL/litre, TL/yıkama, TL/adet) hesaplayan bağımsız fiyat karşılaştırma platformudur.

## Ana Bölümler
- [Ana Sayfa]({CANONICAL_ORIGIN}/)
- [Market Öz Marka Sepeti]({CANONICAL_ORIGIN}/sepet)
- [Marka Seçimli Kendi Sepetim]({CANONICAL_ORIGIN}/kendi-sepetim)
- [Fotoğrafla & Barkodla Ürün Bul]({CANONICAL_ORIGIN}/lens)
- [Kurumsal Kimlik ve Şeffaflık İlkeleri]({CANONICAL_ORIGIN}/kurumsal)
- [Ana Site Haritası İndeksi]({CANONICAL_ORIGIN}/sitemap.xml)

## Örnek Ürün Karşılaştırma Sayfaları
{prod_lines}
"""


def build_sitemap_index_xml(db: Optional[PriceMemoryDB] = None) -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    locs = [
        f"{CANONICAL_ORIGIN}/sitemap-pages.xml",
        f"{CANONICAL_ORIGIN}/sitemap-categories.xml",
        f"{CANONICAL_ORIGIN}/sitemap-brands.xml",
    ]
    prod_pages = 1
    bc_pages = 1
    if db is not None:
        prod_cnt = db.conn.execute(
            "SELECT COUNT(*) AS c FROM product_catalog_index WHERE offer_count >= 1"
        ).fetchone()["c"]
        if not prod_cnt:
            prod_cnt = db.conn.execute(
                "SELECT COUNT(*) AS c FROM canonical_products WHERE is_private_label = 0"
            ).fetchone()["c"]
        bc_cnt = db.conn.execute("SELECT COUNT(*) AS c FROM product_barcodes").fetchone()["c"]
        prod_pages = max(1, (prod_cnt + SITEMAP_PAGE_SIZE - 1) // SITEMAP_PAGE_SIZE)
        bc_pages = max(1, (bc_cnt + SITEMAP_PAGE_SIZE - 1) // SITEMAP_PAGE_SIZE)

    for p in range(1, prod_pages + 1):
        suffix = "" if p == 1 else f"-{p}"
        locs.append(f"{CANONICAL_ORIGIN}/sitemap-products{suffix}.xml")
    # Barkod sayfaları /urun/ sayfasına kanonik (26 Kas): haritaya konmaz

    nodes = "\n".join(
        f"""  <sitemap>
    <loc>{loc}</loc>
    <lastmod>{today}</lastmod>
  </sitemap>"""
        for loc in locs
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{nodes}
</sitemapindex>"""


def _wrap_urlset(entries: List[Dict[str, str]]) -> str:
    body = "\n".join(
        f"""  <url>
    <loc>{html.escape(e['loc'])}</loc>
    <lastmod>{e['lastmod']}</lastmod>
    <changefreq>{e['changefreq']}</changefreq>
    <priority>{e['priority']}</priority>
  </url>"""
        for e in entries
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{body}
</urlset>"""


def build_pages_sitemap_xml() -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    return _wrap_urlset(
        [
            {"loc": f"{CANONICAL_ORIGIN}/", "lastmod": today, "changefreq": "hourly", "priority": "1.0"},
            {"loc": f"{CANONICAL_ORIGIN}/sepet", "lastmod": today, "changefreq": "hourly", "priority": "0.95"},
            {"loc": f"{CANONICAL_ORIGIN}/kendi-sepetim", "lastmod": today, "changefreq": "hourly", "priority": "0.95"},
            {"loc": f"{CANONICAL_ORIGIN}/lens", "lastmod": today, "changefreq": "daily", "priority": "0.9"},
            {"loc": f"{CANONICAL_ORIGIN}/firsatlar", "lastmod": today, "changefreq": "hourly", "priority": "0.9"},
            {"loc": f"{CANONICAL_ORIGIN}/kurumsal", "lastmod": today, "changefreq": "monthly", "priority": "0.7"},
        ]
    )


def build_products_sitemap_xml(db: PriceMemoryDB, page: int = 1) -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    offset = max(0, (page - 1) * SITEMAP_PAGE_SIZE)
    rows = db.conn.execute(
        """
        SELECT product_key, offer_count, updated_at
        FROM product_catalog_index
        WHERE offer_count >= 1
        ORDER BY CASE WHEN offer_count >= 2 THEN 1 ELSE 0 END DESC,
                 offer_count DESC,
                 savings_pct DESC,
                 product_key ASC
        LIMIT ? OFFSET ?
        """,
        (SITEMAP_PAGE_SIZE, offset),
    ).fetchall()
    return _wrap_urlset(
        [
            {
                "loc": f"{CANONICAL_ORIGIN}/urun/{key_to_slug(r['product_key'])}",
                # Google lastmod'u yalnız doğruysa dikkate alır: her gün "bugün" yazmak yerine fiyatın son güncellendiği gün
                "lastmod": (r["updated_at"] or today)[:10],
                "changefreq": "hourly" if int(r["offer_count"] or 0) >= 2 else "daily",
                "priority": "0.95" if int(r["offer_count"] or 0) >= 2 else "0.75",
            }
            for r in rows
        ]
    )


def build_barcodes_sitemap_xml(db: PriceMemoryDB, page: int = 1) -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    offset = max(0, (page - 1) * SITEMAP_PAGE_SIZE)
    rows = db.conn.execute(
        "SELECT gtin FROM product_barcodes ORDER BY gtin LIMIT ? OFFSET ?",
        (SITEMAP_PAGE_SIZE, offset),
    ).fetchall()
    return _wrap_urlset(
        [
            {
                "loc": f"{CANONICAL_ORIGIN}/barkod/{r['gtin']}",
                "lastmod": today,
                "changefreq": "daily",
                "priority": "0.8",
            }
            for r in rows
        ]
    )


def build_categories_sitemap_xml() -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    return _wrap_urlset(
        [
            {
                "loc": f"{CANONICAL_ORIGIN}/kategori/{meta['slug']}",
                "lastmod": today,
                "changefreq": "hourly",
                "priority": "0.85",
            }
            for meta in CATEGORY_META.values()
        ]
    )


def build_corporate_identity_html() -> str:
    """
    https://dipci.tr/kurumsal — Hem Google E-E-A-T güven sinyali hem de
    Amazon Gelir Ortaklığı / ReklamAction / Admitad yayıncı incelemeleri için
    resmi Kurumsal Kimlik, Etik Duvar, KVKK ve #işbirliği Şeffaflık Sayfası.
    """
    org_ld = _betik_json(build_organization_and_website_schema()[0])
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Kurumsal Kimlik, Algoritmik Şeffaflık &amp; Yasal İlkeler | dipci.tr</title>
  <meta name="description" content="dipci.tr kurumsal kimlik kılavuzu, 7 katmanlı bağımsız fiyat denetim metodolojisi, KVKK aydınlatma ilkeleri ve gelir ortaklığı şeffaflık beyanı." />
  <link rel="canonical" href="{CANONICAL_ORIGIN}/kurumsal" />
  <link rel="icon" type="image/svg+xml" href="/static/brand/favicon.svg?v=3" />
  <link rel="icon" type="image/png" sizes="48x48" href="/static/brand/favicon-48.png" />
  <link rel="icon" type="image/png" sizes="96x96" href="/static/brand/favicon-96.png" />
  <link rel="stylesheet" href="/static/app.css" />
  <script type="application/ld+json">{org_ld}</script>
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-6500093308715717" crossorigin="anonymous"></script>
</head>
<body class="bg-slate-50 text-slate-900 antialiased">
  <header class="bg-white border-b border-slate-200">
    <div class="max-w-4xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
      <a href="/" class="flex items-center gap-3">
        <img src="/static/brand/logo-light.svg?v=8" alt="dipci.tr Logo" class="h-8 w-auto" />
      </a>
      <a href="/" class="px-3.5 py-2 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800 transition">
        ← Ana Sayfaya Dön
      </a>
    </div>
  </header>

  <main class="max-w-4xl mx-auto px-4 sm:px-6 py-8 space-y-6">
    <!-- 1. Marka Özeti -->
    <section class="p-6 rounded-2xl bg-white border border-slate-200 space-y-3">
      <span class="text-xs font-medium text-slate-500 uppercase tracking-wide">Kurumsal Bilgiler</span>
      <h1 class="text-xl font-semibold tracking-tight text-slate-900">dipci.tr — Bağımsız Birim Fiyat ve Market Karşılaştırma Platformu</h1>
      <p class="text-sm text-slate-600 leading-relaxed">
        <strong>dipci.tr</strong>, tüketicilerin zincir market ve online mağaza fiyatlarını gerçek birim maliyet (kilogram, litre, yıkama, adet) bazında karşılaştırabilmesi için geliştirilmiş bağımsız bir veri platformudur. İlgili yayınımız <a href="https://basinca.com" rel="nofollow" class="text-slate-900 font-medium underline">basinca.com</a> ile entegre çalışır.
      </p>
    </section>

    <!-- 2. Görsel Kurumsal Kimlik & Renk Sistemi -->
    <section class="p-6 rounded-2xl bg-white border border-slate-200 space-y-4">
      <h2 class="text-base font-semibold text-slate-900">Logo ve Kurumsal Renk Standartları</h2>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div class="p-5 rounded-xl bg-slate-50 border border-slate-200 flex flex-col items-center justify-center gap-2">
          <img src="/static/brand/logo-light.svg?v=8" alt="dipci.tr Açık Zemin Logo" class="h-10" />
          <span class="text-xs text-slate-500">Açık Zemin Resmi Logo (SVG)</span>
        </div>
        <div class="p-5 rounded-xl bg-[#0F172A] flex flex-col items-center justify-center gap-2">
          <img src="/static/brand/logo-dark.svg?v=8" alt="dipci.tr Koyu Zemin Logo" class="h-10" />
          <span class="text-xs text-slate-400">Koyu Zemin Resmi Logo (SVG)</span>
        </div>
      </div>

      <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2">
        <div class="p-3 rounded-xl border border-slate-200">
          <div class="h-9 rounded-lg bg-[#0F172A] mb-2"></div>
          <div class="text-xs font-semibold">Kurumsal Antrasit</div>
          <div class="text-xs font-mono text-slate-500">#0F172A</div>
        </div>
        <div class="p-3 rounded-xl border border-slate-200">
          <div class="h-9 rounded-lg bg-[#059669] mb-2"></div>
          <div class="text-xs font-semibold">Avantaj Yeşili</div>
          <div class="text-xs font-mono text-slate-500">#059669</div>
        </div>
        <div class="p-3 rounded-xl border border-slate-200">
          <div class="h-9 rounded-lg bg-[#F59E0B] mb-2"></div>
          <div class="text-xs font-semibold">Muadil Kehribarı</div>
          <div class="text-xs font-mono text-slate-500">#F59E0B</div>
        </div>
        <div class="p-3 rounded-xl border border-slate-200">
          <div class="h-9 rounded-lg bg-[#F8FAFC] border border-slate-200 mb-2"></div>
          <div class="text-xs font-semibold">Açık Yüzey</div>
          <div class="text-xs font-mono text-slate-500">#F8FAFC</div>
        </div>
      </div>
    </section>

    <!-- 3. Etik Duvar, Gelir Ortaklığı (#işbirliği) ve KVKK Beyanı -->
    <section class="p-6 rounded-2xl bg-white border border-slate-200 space-y-4 text-sm text-slate-700 leading-relaxed">
      <h2 class="text-base font-semibold text-slate-900">Editöryal Bağımsızlık, #işbirliği Şeffaflığı ve KVKK</h2>
      <div>
        <h3 class="font-bold text-slate-900">1. Algoritmik Etik Duvar</h3>
        <p class="text-xs sm:text-sm text-slate-600 mt-0.5">
          Sıralama ve puanlama motorumuz mağaza komisyon oranlarına %100 kördür. En düşük gerçek birim fiyat komisyon anlaşmamız olmayan bir zincir marketteyse (ör. BİM, A101, Tarım Kredi) sistem açıkça orayı birinci sırada gösterir.
        </p>
      </div>
      <div>
        <h3 class="font-bold text-slate-900">2. Gelir Ortaklığı Beyanı (Amazon Ortakları &amp; Yayıncı Ağları)</h3>
        <p class="text-xs sm:text-sm text-slate-600 mt-0.5">
          <strong>dipci.tr</strong>, Amazon Gelir Ortaklığı Programı ve yetkili performans ağlarının katılımcısıdır. "Mağazaya Git" bağlantıları üzerinden yapılan uygun alışverişlerden, tüketicinin ödeyeceği fiyata hiçbir ek maliyet yansımaksızın yayıncı komisyonu elde edilebilir (#işbirliği).
        </p>
      </div>
      <div>
        <h3 class="font-bold text-slate-900">3. KVKK ve 5651 Sayılı Kanun Uyumu</h3>
        <p class="text-xs sm:text-sm text-slate-600 mt-0.5">
          Topluluk alanında T.C. Kimlik Numarası talep edilmez. Sahte yorumları önlemek amacıyla kullanılan cep telefonu doğrulaması tek yönlü kriptografik özet (<code>SHA-256</code>) ile saklanır ve tüm kullanıcı paylaşımları 7/24 yapay zeka ön-moderasyonundan geçer.
        </p>
      </div>
    </section>
  </main>

  <footer class="max-w-4xl mx-auto px-4 py-6 text-center text-xs text-slate-400">
    © 2026 dipci.tr • Sitemap: <a href="/sitemap.xml" class="underline">/sitemap.xml</a> • İletişim: iletisim@dipci.tr
  </footer>
</body>
</html>"""


_LEGAL_PAGES = {
    "gizlilik": (
        "Gizlilik Politikası",
        """
<p>Bu sayfa dipci.tr'nin (Dipçi) hangi kişisel bilgileri neden topladığını ve nasıl koruduğunu anlatır. 6698 sayılı KVKK kapsamında veri sorumlusu dipci.tr'dir.</p>
<h2>Topladığımız bilgiler</h2>
<ul>
<li><b>Google ile giriş:</b> Google hesabınızdaki adınız, e-posta adresiniz ve profil fotoğrafınız. Şifrenizi asla görmeyiz.</li>
<li><b>E-posta ile giriş:</b> e-posta adresiniz ve size gönderilen tek kullanımlık doğrulama kodu.</li>
<li><b>Fiyat alarmları ve listeler:</b> takip ettiğiniz ürünler, hedef fiyatlar ve alışveriş listeleriniz.</li>
<li><b>Fotoğrafla ürün bulma:</b> yüklediğiniz fotoğraf yalnız ürünü tanımak için işlenir, profilinize bağlanmaz.</li>
<li><b>Teknik kayıtlar:</b> güvenlik ve kötüye kullanımı önlemek için IP adresi ve tarayıcı bilgisi (5651 sayılı Kanun gereği).</li>
</ul>
<h2>Bilgileri ne için kullanırız</h2>
<ul>
<li>Hesabınızı açmak ve oturumunuzu korumak.</li>
<li>İstediğiniz fiyat alarmlarını ve indirim bildirimlerini göndermek.</li>
<li>Siteyi güvenli ve çalışır tutmak.</li>
</ul>
<p>Bilgilerinizi <b>satmayız</b>, reklam amacıyla üçüncü kişilerle paylaşmayız. Google hesap bilgileri yalnız giriş için kullanılır.</p>
<h2>Bağlantılar ve gelir ortaklığı</h2>
<p>Bazı mağaza bağlantıları gelir ortaklığı (komisyon) bağlantısıdır. Bu bağlantıya tıkladığınızda mağaza kendi gizlilik kurallarını uygular; size ek ücret yansımaz.</p>
<h2>Çerezler</h2>
<p>Oturumunuzu ve sepetinizi hatırlamak için tarayıcınızda küçük kayıtlar tutarız. Reklam takip çerezi kullanmayız.</p>
<h2>Haklarınız</h2>
<p>Bilgilerinize erişme, düzeltme ve silinmesini isteme hakkınız vardır. Hesabınızın ve bilgilerinizin silinmesi için <a href="mailto:iletisim@dipci.tr">iletisim@dipci.tr</a> adresine yazmanız yeterlidir; en geç 30 gün içinde yerine getirilir.</p>
""",
    ),
    "kullanim-kosullari": (
        "Kullanım Koşulları",
        """
<p>dipci.tr'yi kullanarak aşağıdaki koşulları kabul etmiş olursunuz.</p>
<h2>Hizmet</h2>
<p>dipci.tr market ve online mağaza fiyatlarını karşılaştıran ücretsiz bir hizmettir. Fiyatlar mağazalardan otomatik toplanır; mağazadaki güncel fiyat farklı olabilir. Satın almadan önce fiyatı mağazada kontrol edin.</p>
<h2>Satış yapmayız</h2>
<p>dipci.tr ürün satmaz. Satın alma, ödeme, teslimat ve iade işlemleri ilgili mağaza ile sizin aranızdadır.</p>
<h2>Hesap ve paylaşımlar</h2>
<p>Hesabınızın güvenliğinden siz sorumlusunuz. Yanıltıcı, hakaret içeren ya da yasa dışı paylaşımlar kaldırılır, hesap kapatılabilir.</p>
<h2>Gelir ortaklığı</h2>
<p>Bazı bağlantılar komisyon bağlantısıdır; bu, gösterilen fiyatları ve sıralamayı etkilemez.</p>
<h2>İletişim</h2>
<p><a href="mailto:iletisim@dipci.tr">iletisim@dipci.tr</a> — ayrıntılar için <a href="/gizlilik">Gizlilik Politikası</a>.</p>
""",
    ),
}


def build_legal_page_html(slug: str) -> str:
    """Google girişi (OAuth onay ekranı) için gereken Gizlilik ve Kullanım Koşulları sayfaları (Kemal, 17 Kas 2026)."""
    title, body = _LEGAL_PAGES[slug]
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title} | dipci.tr</title>
  <link rel="canonical" href="{CANONICAL_ORIGIN}/{slug}" />
  <link rel="icon" type="image/svg+xml" href="/static/brand/favicon.svg?v=3" />
  <link rel="icon" type="image/png" sizes="48x48" href="/static/brand/favicon-48.png" />
  <link rel="icon" type="image/png" sizes="96x96" href="/static/brand/favicon-96.png" />
  <style>
    body{{margin:0;background:#f8fafc;color:#0f172a;font-family:Inter,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.65}}
    header{{background:#fff;border-bottom:1px solid #e2e8f0}}
    .w{{max-width:760px;margin:0 auto;padding:0 16px}}
    header .w{{height:64px;display:flex;align-items:center}}
    main{{background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:24px;margin:24px auto}}
    h1{{font-size:26px;margin:0 0 12px}} h2{{font-size:18px;margin:24px 0 6px}}
    a{{color:#047857}} li{{margin:4px 0}} footer{{color:#64748b;font-size:13px;padding:0 16px 32px}}
  </style>
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-6500093308715717" crossorigin="anonymous"></script>
</head>
<body>
  <header><div class="w"><a href="/"><img src="/static/brand/logo-light.svg?v=8" alt="dipci.tr" style="height:32px" /></a></div></header>
  <div class="w"><main><h1>{title}</h1>{body}<p style="color:#64748b;font-size:13px;margin-top:24px">Son güncelleme: 17 Kasım 2026</p></main></div>
  <footer class="w"><a href="/gizlilik">Gizlilik</a> · <a href="/kullanim-kosullari">Kullanım Koşulları</a> · <a href="/kurumsal">Kurumsal</a></footer>
</body>
</html>"""
