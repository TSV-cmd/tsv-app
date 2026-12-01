#!/usr/bin/env python3
"""
Abholdienst für die TSV-Eitlbrunn-App.

Liest die Jimdo-Webseite https://www.tsveitlbrunn.de aus, zerlegt jede Seite in
Beiträge (getrennt durch Trennlinien/Überschriften) und schreibt das Ergebnis nach
www/data/website.json. Die App lädt diese Datei bei jedem Öffnen.

Nur Python-Standardbibliothek – läuft ohne Installation (z. B. in GitHub Actions).
Aufruf:  python scraper/scrape.py            (live von der Webseite)
         python scraper/scrape.py --offline  (Testdaten aus scraper/testdata/)
"""
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BASE = "https://www.tsveitlbrunn.de"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "www", "data", "website.json")
STATUS = os.path.join(ROOT, "www", "data", "status.json")
STATE = os.path.join(ROOT, "scraper", "state.json")
TESTDATA = os.path.join(ROOT, "scraper", "testdata")

# Seiten, die keine Neuigkeiten enthalten (werden nicht in den Feed übernommen)
NO_FEED = ("/mitglied-werden", "/ansprechpartner", "/sponsoren", "/about", "/j/", "/impressum", "/datenschutz")
SKIP = ("/app/", "/j/", "/login", "/sitemap", "/cart", "/checkout", "/search")
SPARTEN = {"fitness": "fitness", "stocksport": "stocksport", "karate": "karate",
           "fußball": "fussball", "fussball": "fussball"}
MAX_PAGES = 80
UA = "Mozilla/5.0 (TSV-Eitlbrunn-App Abholdienst; +https://www.tsveitlbrunn.de)"


# ---------------------------------------------------------------- Laden
def fetch(path):
    if "--offline" in sys.argv:
        name = path.strip("/").replace("/", "_") or "start"
        f = os.path.join(TESTDATA, name + ".html")
        return open(f, encoding="utf-8").read() if os.path.exists(f) else None
    url = urllib.parse.urljoin(BASE, urllib.parse.quote(path, safe="/%"))
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "de"})
            with urllib.request.urlopen(req, timeout=30) as r:
                if r.status != 200:
                    return None
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            print(f"  ! {path}: {e}", file=sys.stderr)
            time.sleep(2 * (attempt + 1))
    return None


def norm_path(href):
    """Interne Links auf einen einheitlichen Pfad bringen, externe verwerfen."""
    if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
        return None
    u = urllib.parse.urlparse(urllib.parse.urljoin(BASE + "/", html.unescape(href)))
    if u.netloc and u.netloc.replace("www.", "") != "tsveitlbrunn.de":
        return None
    p = urllib.parse.unquote(u.path or "/")
    if any(p.startswith(s) for s in SKIP) or re.search(r"\.(pdf|jpe?g|png|gif|mp4|mp3|zip|docx?|xlsx?)$", p, re.I):
        return None
    return p if p.endswith("/") else p + "/"


def discover():
    """Alle Seiten finden: Sitemap + Links aus dem Menü (Breitensuche)."""
    pages, queue = [], ["/"]
    xml = fetch("/sitemap.xml") if "--offline" not in sys.argv else None
    if xml:
        try:
            for loc in ET.fromstring(xml.encode()).iter():
                if loc.tag.endswith("loc") and loc.text:
                    p = norm_path(loc.text.strip())
                    if p:
                        queue.append(p)
        except ET.ParseError:
            pass
    if "--offline" in sys.argv:
        queue += ["/" + f[:-5].replace("_", "/") + "/" for f in sorted(os.listdir(TESTDATA)) if f != "start.html"]
    seen, cache = set(), {}
    while queue and len(pages) < MAX_PAGES:
        p = queue.pop(0)
        if p in seen:
            continue
        seen.add(p)
        doc = fetch(p)
        if not doc:
            continue
        cache[p] = doc
        pages.append(p)
        nav = doc[: doc.find('id="content_area"')] if 'id="content_area"' in doc else doc
        for href in re.findall(r'<a[^>]+href="([^"]+)"', nav):
            q = norm_path(href)
            if q and q not in seen:
                queue.append(q)
    return pages, cache


# ---------------------------------------------------------------- Zerlegen
def content_area(doc):
    i = doc.find('id="content_area"')
    if i < 0:
        return ""
    start = doc.rfind("<div", 0, i)
    depth, pos = 0, start
    for m in re.finditer(r"<div\b|</div\s*>", doc[start:]):
        depth += 1 if m.group(0).startswith("<div") else -1
        if depth == 0:
            return doc[start:start + m.end()]
        pos = m.end()
    return doc[start:]


def to_text(fragment):
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", fragment)
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|li|h\d|div|tr)>", "\n", s)
    s = re.sub(r"(?i)<li[^>]*>", "• ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in s.split("\n")]
    out, blank = [], False
    for l in lines:
        if l:
            out.append(l)
            blank = False
        elif out and not blank:
            out.append("")
            blank = True
    return "\n".join(out).strip()


def links(fragment):
    res = []
    for href, label in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', fragment):
        if href.startswith(("javascript", "#")):
            continue
        t = to_text(label)
        u = urllib.parse.urljoin(BASE + "/", html.unescape(href))
        if t and len(t) < 120:
            res.append({"t": t, "u": u})
    return res


def images(fragment):
    res = []
    for tag in re.findall(r"(?is)<img\b[^>]*>", fragment):
        m = re.search(r'\bsrc="([^"]+)"', tag)
        if not m or "jimstatic.com" in m.group(1) or "image.jimcdn.com" not in m.group(1):
            continue
        src = html.unescape(m.group(1))
        if src.startswith("//"):
            src = "https:" + src
        if src not in res:
            res.append(src)
    return res


def img_id(url):
    m = re.search(r"/image/(i[0-9a-f]+)/", url)
    return m.group(1) if m else url


def img_date(url):
    m = re.search(r"/version/(\d{9,10})/", url)
    return int(m.group(1)) if m else None


def modules(area):
    parts = list(re.finditer(r'<div id="cc-m-(\d+)" class="j-module n j-(\w+)[^"]*"[^>]*>', area))
    for i, m in enumerate(parts):
        end = parts[i + 1].start() if i + 1 < len(parts) else len(area)
        yield m.group(1), m.group(2), area[m.end():end]


def page_title(doc, area):
    m = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", area)
    if m:
        return to_text(m.group(1))
    m = re.search(r"(?is)<title>(.*?)</title>", doc)
    t = to_text(m.group(1)) if m else ""
    return re.sub(r"\s*-\s*\d+s Webseite!?\s*$", "", t)


def split_posts(area):
    posts, cur = [], None

    def new():
        return {"titel": "", "text": [], "bilder": [], "links": [], "mods": []}

    def flush():
        nonlocal cur
        if cur and (cur["titel"] or cur["text"] or cur["bilder"]):
            posts.append(cur)
        cur = new()

    cur = new()
    first = True
    for mid, typ, frag in modules(area):
        if typ == "hr":
            flush()
        elif typ == "header":
            m = re.search(r"(?is)<h(\d)[^>]*>(.*?)</h\1>", frag)
            level, t = (int(m.group(1)), to_text(m.group(2))) if m else (2, to_text(frag))
            if level == 1 and first:
                first = False
                continue  # Seitentitel
            if cur["titel"] or cur["text"] or cur["bilder"]:
                flush()
            cur["titel"] = t
        elif typ in ("text", "textWithImage", "imageSubtitle", "gallery", "downloadDocument", "calltoaction", "table"):
            t = to_text(frag)
            if typ == "downloadDocument":
                t = re.sub(r"(?s)Datei-Download:.*$", "", t).strip()
            if typ == "imageSubtitle":
                cap = re.search(r"(?is)<figcaption[^>]*>(.*?)</figcaption>", frag)
                t = to_text(cap.group(1)) if cap else ""
            if typ == "gallery":
                t = ""
            if t:
                cur["text"].append(t)
            cur["bilder"] += [b for b in images(frag) if b not in cur["bilder"]]
            cur["links"] += links(frag)
        else:
            continue
        first = False if typ != "header" else first
        cur["mods"].append(mid)
    flush()
    return posts


def sparte_of(path):
    seg = path.strip("/").split("/")
    if len(seg) >= 2 and seg[0] == "abteilungen":
        return SPARTEN.get(seg[1].lower())
    return None


# ---------------------------------------------------------------- Hauptprogramm
def main():
    now = dt.datetime.now(dt.timezone.utc)
    state = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {}
    first_run = not state
    pages, cache = discover()
    print(f"{len(pages)} Seiten gefunden")
    # spezifische Seiten zuerst, Startseite zuletzt (Startseite wiederholt oft Beiträge)
    pages.sort(key=lambda p: (p == "/", p))
    seen_imgs, all_posts, training = set(), [], {}
    for p in pages:
        doc = cache[p]
        area = content_area(doc)
        if not area:
            continue
        title = page_title(doc, area)
        sp = sparte_of(p)
        url = urllib.parse.urljoin(BASE, urllib.parse.quote(p, safe="/"))
        if "trainingszeit" in p.lower() and sp:
            txt = to_text(re.sub(r"(?is)<h1.*?</h1>", "", area))
            if txt:
                training.setdefault(sp, []).append({"titel": title, "url": url, "text": txt[:1500]})
        for post in split_posts(area):
            ids = [img_id(b) for b in post["bilder"]]
            if ids and all(i in seen_imgs for i in ids) and not post["text"]:
                continue  # gleicher Beitrag schon von einer anderen Seite übernommen
            seen_imgs.update(ids)
            text = "\n\n".join(post["text"]).strip()
            key = hashlib.sha1((post["titel"] + "|" + text[:300] + "|" + ",".join(sorted(ids))).encode()).hexdigest()[:12]
            if key not in state:
                state[key] = {"seit": now.isoformat(timespec="seconds"), "erstlauf": first_run}
            dates = [d for d in (img_date(b) for b in post["bilder"]) if d]
            if dates:
                ts = max(dates)
            elif not state[key].get("erstlauf"):
                ts = int(dt.datetime.fromisoformat(state[key]["seit"]).timestamp())
            else:
                ts = 0
            all_posts.append({
                "id": key,
                "titel": post["titel"],
                "text": text[:2500],
                "bilder": post["bilder"][:12],
                "links": [l for i, l in enumerate(post["links"]) if l not in post["links"][:i]][:6],
                "datum": dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d") if ts else None,
                "_ts": ts,
                "seite": title,
                "url": url,
                "pfad": p,
                "sparte": sp or "verein",
            })
    feed = [x for x in all_posts if not x["pfad"].startswith(NO_FEED)
            and not any(w in x["pfad"].lower() for w in ("trainingszeit", "ansprechpartner", "trainer", "satzung", "beitrag"))]
    feed.sort(key=lambda x: -x["_ts"])
    sparten = {}
    for x in sorted(all_posts, key=lambda x: -x["_ts"]):
        if x["sparte"] != "verein":
            sparten.setdefault(x["sparte"], [])
            if len(sparten[x["sparte"]]) < 10:
                sparten[x["sparte"]].append(x)
    clean = lambda l: [{k: v for k, v in x.items() if not k.startswith("_")} for x in l]
    data = {
        "quelle": BASE,
        "seiten": len(pages),
        "feed": clean(feed[:40]),
        "sparten": {k: clean(v) for k, v in sparten.items()},
        "trainingszeiten": training,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    new_json = json.dumps(data, ensure_ascii=False, indent=1)
    old_json = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
    changed = new_json != old_json
    if changed:
        open(OUT, "w", encoding="utf-8").write(new_json)
    # nur noch existierende Beiträge im Zustand behalten (plus 90 Tage Gedächtnis)
    live = {x["id"] for x in all_posts}
    cutoff = now - dt.timedelta(days=90)
    state = {k: v for k, v in state.items() if k in live or dt.datetime.fromisoformat(v["seit"]) > cutoff}
    json.dump(state, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    json.dump({"geprueft": now.strftime("%Y-%m-%d"), "geaendert": changed}, open(STATUS, "w", encoding="utf-8"))
    print(f"{len(feed)} Beiträge im Feed, {sum(len(v) for v in sparten.values())} in Sparten – "
          + ("Änderungen gespeichert" if changed else "keine Änderungen"))
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a") as f:
            f.write(f"changed={'true' if changed else 'false'}\n")


if __name__ == "__main__":
    main()
