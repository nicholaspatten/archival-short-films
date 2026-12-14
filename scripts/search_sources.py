#!/usr/bin/env python3
"""search_sources.py - query 11 open archives for one keyword and write a candidate pool.

  python3 search_sources.py "clock" --type video -n 6 -o pool.json
  python3 search_sources.py "jazz" --sources ia,commons --type audio --pd-only
  python3 search_sources.py download URL -o raw/clip.mp4

Sources: ia nasa loc europeana commons smithsonian met rijks nga nypl pfa
Python stdlib only. Keys (all optional, defaults work): EUROPEANA_KEY (default api2demo),
SI_API_KEY (default DEMO_KEY - tiny quota), CACHE_DIR (default ~/.cache/archival-film-skill).
"""
import argparse, concurrent.futures as cf, csv, io, json, os, re, sys, time, urllib.parse, urllib.request

UA = "archival-film-skill/1.0 (open-archive research; +https://github.com/)"
CACHE = os.path.expanduser(os.environ.get("CACHE_DIR", "~/.cache/archival-film-skill"))
PD_WORDS = ("public domain", "publicdomain", "cc0", "zero", "pdm", "pd-", "no known", "not in copyright", "us government", "open data", "nasa media")
LIKELY_WORDS = ("mostly pd", "not aware of any", "no restrictions", "open access")


def http(url, params=None, headers=None, timeout=45, raw=False, retries=2):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params, doseq=True)
    url = urllib.parse.quote(url, safe=":/?&=%+,@!~*'()[]#$;|")
    h = {"User-Agent": UA, "Accept": "application/json"}
    h.update(headers or {})
    for a in range(retries + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                b = r.read()
                return b if raw else json.loads(b.decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and a < retries:
                time.sleep(2 + 3 * a); continue
            raise
        except Exception:
            if a < retries: time.sleep(1.5); continue
            raise


def item(source, id, title, typ, media_url, page_url, license, **kw):
    d = dict(source=source, id=str(id), title=(title or "")[:140], type=typ, media_url=media_url,
             page_url=page_url, license=license or "check page")
    low = d["license"].lower()
    d["pd"] = True if any(w in low for w in PD_WORDS) else ("likely" if any(w in low for w in LIKELY_WORDS) else False)
    d.update(kw)
    return d


def words_ok(q, text):
    t = text.lower()
    return all(w in t for w in re.findall(r"\w+", q.lower()))


# ---------------------------------------------------------------- Internet Archive
def s_ia(q, typ, n):
    mt = {"video": "movies", "audio": "audio", "image": "image"}.get(typ, "(movies OR audio OR image)")
    lic = "(licenseurl:*publicdomain* OR licenseurl:*zero* OR collection:(prelinger OR nasa OR FedFlix))"
    d = http("https://archive.org/advancedsearch.php", {"q": f"({q}) AND mediatype:{mt} AND {lic}",
             "fl[]": ["identifier", "title", "licenseurl", "mediatype"], "rows": n, "output": "json", "sort[]": "downloads desc"})
    out = []
    for doc in d["response"]["docs"]:
        try:
            m = http(f"https://archive.org/metadata/{doc['identifier']}")
        except Exception:
            continue
        fs = [f for f in m.get("files", []) if f.get("source") in ("original", "derivative")]
        def size(f): return int(f.get("size") or 0)
        kind = doc.get("mediatype")
        if kind == "movies":
            c = sorted([f for f in fs if f["name"].lower().endswith(".mp4")], key=size) or [f for f in fs if f["name"].lower().endswith(".ogv")]
            small = [f for f in c if size(f) < 150e6]
            f = (small or c or [None])[-1] if small else (c[0] if c else None)
            t = "video"
        elif kind == "audio":
            c = [f for f in fs if f["name"].lower().endswith(".mp3")]
            f = (sorted(c, key=size)[-1] if c else None); t = "audio"
        else:
            c = [f for f in fs if f["name"].lower().endswith((".jpg", ".jpeg"))]
            f = (sorted(c, key=size)[-1] if c else None); t = "image"
        if not f: continue
        url = f"https://archive.org/download/{doc['identifier']}/{urllib.parse.quote(f['name'])}"
        lic = doc.get("licenseurl") or "no license field - Prelinger/NASA/FedFlix collection (mostly PD); verify on item page"
        out.append(item("ia", doc["identifier"], doc.get("title"), t, url, f"https://archive.org/details/{doc['identifier']}", lic,
                        duration=f.get("length"), size=size(f)))
    return out


# ---------------------------------------------------------------- NASA
def s_nasa(q, typ, n):
    mts = {"video": "video", "audio": "audio", "image": "image"}.get(typ, "video,audio,image")
    d = http("https://images-api.nasa.gov/search", {"q": q, "media_type": mts, "page_size": n})
    out = []
    for it in d["collection"]["items"][:n]:
        dd = it["data"][0]
        try:
            hrefs = [i["href"] for i in http(f"https://images-assets.nasa.gov/{dd['media_type']}/{urllib.parse.quote(dd['nasa_id'])}/collection.json")] \
                if False else [i["href"] for i in http("https://images-api.nasa.gov/asset/" + urllib.parse.quote(dd["nasa_id"]))["collection"]["items"]]
        except Exception:
            continue
        hrefs = [h.replace("http://", "https://") for h in hrefs]
        pref = {"video": ["~medium.mp4", "~small.mp4", "~large.mp4", "~orig.mp4"], "audio": ["~128k.mp3", "~orig.mp3"],
                "image": ["~large.jpg", "~orig.jpg", "~medium.jpg"]}[dd["media_type"]]
        url = next((h for p in pref for h in hrefs if h.endswith(p)), None)
        if url:
            out.append(item("nasa", dd["nasa_id"], dd.get("title"), dd["media_type"], url,
                            "https://images.nasa.gov/details/" + urllib.parse.quote(dd["nasa_id"]),
                            "NASA media - generally public domain (no endorsement/likeness use)", center=dd.get("center")))
    return out


# ---------------------------------------------------------------- Library of Congress
def s_loc(q, typ, n):
    fmt = {"video": "video", "audio": "audio", "image": "image"}.get(typ)
    p = {"q": q, "fo": "json", "c": n}
    if fmt: p["fa"] = f"online-format:{fmt}"
    d = http("https://www.loc.gov/search/", p)
    def one(r):
        iid = r["id"].replace("http://", "https://").rstrip("/")
        kinds = r.get("online_format") or []
        want = fmt or ("video" if "video" in kinds else "audio" if "audio" in kinds else "image")
        media, lic = None, "see item page rights advisory"
        if want == "image":
            imgs = r.get("image_url") or []
            media = imgs[-1].split("#")[0] if imgs else None
        else:
            try:
                j = http(iid + "/?fo=json", timeout=60)
            except Exception:
                return None
            it = j.get("item", {}); ra = it.get("rights_advisory") or it.get("rights") or ""
            lic = re.sub(r"<[^>]+>", "", " ".join(ra) if isinstance(ra, list) else str(ra))[:160] or lic
            cands = []
            for res in j.get("resources", []):
                for fl in res.get("files", []):
                    for f in (fl if isinstance(fl, list) else [fl]):
                        if (f.get("mimetype") or "").startswith(want + "/") and f.get("url"): cands.append(f)
            cands.sort(key=lambda f: (f["mimetype"] not in ("video/mp4", "audio/mpeg"), f.get("size") or 0))
            media = cands[0]["url"] if cands else None
        if media:
            note = "National Jukebox = 78rpm shellac, never use as film music" if "jukebox" in iid else ""
            return item("loc", iid.split("/item/")[-1], r.get("title"), want, media, iid + "/", lic, note=note)
    with cf.ThreadPoolExecutor(3) as ex:
        return [x for x in ex.map(one, d.get("results", [])[:n]) if x]


# ---------------------------------------------------------------- Europeana
def s_europeana(q, typ, n):
    tt = {"video": "VIDEO", "audio": "SOUND", "image": "IMAGE"}.get(typ)
    p = {"wskey": os.environ.get("EUROPEANA_KEY", "api2demo"), "query": q, "reusability": "open", "rows": n, "profile": "standard"}
    if tt: p["qf"] = f"TYPE:{tt}"
    d = http("https://api.europeana.eu/record/v2/search.json", p)
    out = []
    for r in d.get("items", []):
        shown = (r.get("edmIsShownBy") or [None])[0]
        if not shown: continue
        t = (r.get("type") or "").lower().replace("sound", "audio")
        out.append(item("europeana", r["id"], (r.get("title") or [""])[0], t, shown, (r.get("guid") or "").split("?")[0],
                        (r.get("rights") or ["?"])[0]))
    return out


# ---------------------------------------------------------------- Wikimedia Commons
def s_commons(q, typ, n):
    ft = {"video": "video", "audio": "audio", "image": "bitmap"}.get(typ, "video")
    params = {"action": "query", "generator": "search", "gsrsearch": f"filetype:{ft} {q}",
              "gsrnamespace": 6, "gsrlimit": min(50, n * 4), "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata",
              "iiextmetadatafilter": "LicenseShortName", "format": "json"}
    for attempt in range(6):  # GOTCHA: HTTP 200 + error 'cirrussearch-too-busy-error' happens often; just retry
        d = http("https://commons.wikimedia.org/w/api.php", params)
        if "error" not in d: break
        time.sleep(2 + attempt * 2)
    if "error" in d: raise RuntimeError(d["error"].get("code"))
    out = []
    for p in sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
        ii = p["imageinfo"][0]
        lic = ii["extmetadata"].get("LicenseShortName", {}).get("value", "?")
        t = ii["mime"].split("/")[0]
        if t == "application":  # .ogv/.ogg arrive as application/ogg
            t = "video" if ii["url"].split("?")[0].lower().endswith((".ogv", ".webm")) else "audio"
        out.append(item("commons", p["title"], p["title"][5:], t, ii["url"].split("?")[0],
                        "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(p["title"].replace(" ", "_")), lic,
                        duration=ii.get("duration"), width=ii.get("width"), height=ii.get("height")))
    out.sort(key=lambda x: x["pd"] is not True)
    return out[:n]


# ---------------------------------------------------------------- Smithsonian (images only)
def s_smithsonian(q, typ, n):
    if typ in ("video", "audio"): return []
    d = http("https://api.si.edu/openaccess/api/v1.0/search", {"api_key": os.environ.get("SI_API_KEY", "DEMO_KEY"),
             "q": f"{q} AND online_media_type:Images AND media_usage:CC0", "rows": n})
    out = []
    for r in d["response"]["rows"]:
        m = (r["content"].get("descriptiveNonRepeating", {}).get("online_media", {}).get("media") or [None])[0]
        if m and m.get("content"):
            url = m["content"] + ("&" if "?" in m["content"] else "?") + "max=2400"
            out.append(item("smithsonian", r["id"], r["title"], "image", url,
                            r["content"].get("descriptiveNonRepeating", {}).get("record_link", ""), "CC0"))
    return out


# ---------------------------------------------------------------- The Met (images only)
def s_met(q, typ, n):
    if typ in ("video", "audio"): return []
    d = http("https://collectionapi.metmuseum.org/public/collection/v1.1/search",
             {"q": q, "hasImages": "true", "isPublicDomain": "true", "limit": n, "offset": 0})
    out = []
    for oid in (d.get("objectIDs") or [])[:n]:
        try: o = http(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}")
        except Exception: continue
        if o.get("primaryImage"):
            out.append(item("met", oid, f"{o['title']} ({o.get('artistDisplayName') or o.get('culture') or ''})", "image",
                            o["primaryImage"], o["objectURL"], "Met Open Access CC0"))
    return out


# ---------------------------------------------------------------- Rijksmuseum (images only, Linked Art, no key)
def s_rijks(q, typ, n):
    if typ in ("video", "audio"): return []
    H = {"Accept": "application/ld+json"}
    d = http("https://data.rijksmuseum.nl/search/collection", {"title": q, "imageAvailable": "true"}, headers=H)
    out = []
    for it in d.get("orderedItems", [])[:n]:
        try:
            o = http(it["id"], headers=H)
            names = [x.get("content", "") for x in o.get("identified_by", []) if x.get("content")]
            title = next((x for x in names if " " in x), names[0] if names else it["id"])
            vi = http(o["shows"][0]["id"], headers=H)
            do = http(vi["digitally_shown_by"][0]["id"], headers=H)
            iiif = do["access_point"][0]["id"]
        except Exception:
            continue
        base = iiif.split("/full/")[0]
        out.append(item("rijks", it["id"].rsplit("/", 1)[-1], title, "image", base + "/full/2400,/0/default.jpg",
                        "https://www.rijksmuseum.nl/en/collection/" + names[0], "Rijksmuseum open data (CC0 / public domain images)"))
    return out


# ---------------------------------------------------------------- National Gallery of Art (CSV open data)
def cached(url, name):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, name)
    if not os.path.exists(p) or os.path.getsize(p) < 1000:
        sys.stderr.write(f"[cache] downloading {name} (one time)...\n")
        urllib.request.urlretrieve(url, p) if False else open(p, "wb").write(http(url, raw=True, timeout=600))
    return p


def s_nga(q, typ, n):
    if typ in ("video", "audio"): return []
    p = cached("https://raw.githubusercontent.com/NationalGalleryOfArt/opendata/main/data/published_images.csv", "nga_published_images.csv")
    csv.field_size_limit(10 ** 9)
    out = []
    with open(p, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["openaccess"] == "1" and r["viewtype"] == "primary" and words_ok(q, r["assistivetext"]):
                out.append(item("nga", r["uuid"], r["assistivetext"][:110], "image", r["iiifurl"] + "/full/!2400,2400/0/default.jpg",
                                f"https://www.nga.gov/collection/art-object-page.{r['depictstmsobjectid']}.html", "NGA Open Access CC0"))
                if len(out) >= n: break
    return out


# ---------------------------------------------------------------- NYPL (public-domain CSV mirror; API needs token)
def s_nypl(q, typ, n):
    if typ in ("video", "audio"): return []
    p = cached("https://raw.githubusercontent.com/NYPL-publicdomain/data-and-utilities/master/items/pd_items_1.csv", "nypl_pd_items_1.csv")
    csv.field_size_limit(10 ** 9)
    out = []
    with open(p, newline="", encoding="utf-8", errors="ignore") as f:
        for r in csv.DictReader(f):
            if r["Resource Type"] == "still image" and words_ok(q, r["Title"] + " " + r["Subject Topical"] + " " + r["Description"]):
                m = re.search(r"id=([^&]+)", r["First Image"])
                if not m: continue
                out.append(item("nypl", r["UUID"], r["Title"], "image", f"https://images.nypl.org/index.php?id={m.group(1)}&t=g",
                                r["Digital Collections URL"].replace("http://", "https://"), "NYPL public domain (no known restrictions)",
                                note="t=g is full resolution (can be 9000px); t=w is ~760px"))
                if len(out) >= n: break
    return out


# ---------------------------------------------------------------- publicfootagearchive.com
def s_pfa(q, typ, n):
    if typ in ("audio", "image"): return []
    coll = os.environ.get("PFA_IN", "")  # "", spies, stock-shots, iron-curtain
    d = http("https://publicfootagearchive.com/api/search", {"in": coll, "q": q})
    out = []
    for s in d[:n]:
        out.append(item("pfa", s["id"], s["caption"], "video", f"https://publicfootagearchive.com/media/{s['id']}.mp4",
                        f"https://publicfootagearchive.com/search/?shot={s['id']}", "US government film (NARA) - public domain",
                        start=s["from"], duration=s["length"], levels=s["levels"]))
    return out


SOURCES = dict(ia=s_ia, nasa=s_nasa, loc=s_loc, europeana=s_europeana, commons=s_commons, smithsonian=s_smithsonian,
               met=s_met, rijks=s_rijks, nga=s_nga, nypl=s_nypl, pfa=s_pfa)


def download(url, out):
    url = url.replace("http://", "https://") if "nasa.gov" in url else url
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    data = http(url, raw=True, timeout=600, headers={"Accept": "*/*", "User-Agent": "Mozilla/5.0 " + UA})
    open(out, "wb").write(data)
    print(f"saved {out} ({len(data)/1e6:.1f} MB)")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "download":
        ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("url"); ap.add_argument("-o", required=True)
        a = ap.parse_args(); return download(a.url, a.o)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query"); ap.add_argument("--sources", default=",".join(SOURCES)); ap.add_argument("--type", default="any", choices=["any", "video", "audio", "image"])
    ap.add_argument("-n", type=int, default=6, help="results per source"); ap.add_argument("-o", default="pool.json"); ap.add_argument("--pd-only", action="store_true")
    a = ap.parse_args()
    names = [s.strip() for s in a.sources.split(",") if s.strip()]
    pool, report = [], {}
    def run(nm):
        t0 = time.time()
        try: return nm, SOURCES[nm](a.query, a.type, a.n), None, time.time() - t0
        except Exception as e: return nm, [], f"{type(e).__name__}: {e}", time.time() - t0
    with cf.ThreadPoolExecutor(6) as ex:
        for nm, res, err, dt in ex.map(run, names):
            report[nm] = (len(res), err, dt); pool += res
    if os.path.exists(a.o):
        try: old = json.load(open(a.o)); seen = {(x["source"], x["id"]) for x in pool}; pool += [x for x in old if (x["source"], x["id"]) not in seen]
        except Exception: pass
    if a.pd_only: pool = [x for x in pool if x["pd"]]  # True or "likely"
    json.dump(pool, open(a.o, "w"), indent=1)
    for nm, (c, err, dt) in report.items():
        print(f"{nm:12s} {c:3d} results  {dt:4.1f}s  {'ERROR ' + err if err else ''}")
    for x in pool[: 60]:
        print(f"  [{x['source']:11s}] {x['type']:5s} {'PD ' if x['pd'] is True else 'PD?' if x['pd'] else 'lic'} {x['title'][:60]:60s} {x['media_url'][:70]}")
    print(f"wrote {len(pool)} candidates -> {a.o}")


if __name__ == "__main__":
    main()
