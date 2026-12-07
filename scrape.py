"""Fetch NORECO II outage posters, read them with OCR, and update data/outages.json.

NORECO II posts its outage notices as poster images on two pages of its website.
This script finds posters it has not seen yet, runs tesseract on them, and pulls
out the dates, times and places. Old posters stay in the file, so the history
grows even after NORECO II takes a poster down.

Needs: python3, tesseract (brew install tesseract / apt install tesseract-ocr).
Run: python3 scrape.py
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

PAGES = {
    "Scheduled": "https://www.noreco2.com.ph/power-outage",
    "Unplanned": "https://www.noreco2.com.ph/unplanned-power-outage",
}
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "outages.json")
UA = "brownout-tracker (personal project; checks once a day)"

# The 30 barangays of Dumaguete City.
BARANGAYS = [
    "Bagacay", "Bajumpandan", "Balugo", "Banilad", "Bantayan", "Batinguel",
    "Bunao", "Cadawinonan", "Calindagan", "Camanjac", "Candau-ay", "Cantil-e",
    "Daro", "Junob", "Looc", "Mangnao-Canal", "Motong", "Piapi", "Pulantubig",
    "Tabuctubig", "Taclobo", "Talay",
] + ["Poblacion %d" % i for i in range(1, 9)]

# Other towns and cities NORECO II serves.
TOWNS = [
    "Sibulan", "Valencia", "Bacong", "Dauin", "Zamboanguita", "Siaton",
    "Santa Catalina", "Amlan", "San Jose", "Tanjay", "Pamplona", "Bais",
]

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE_RE = re.compile(r"(%s)\s+(\d{1,2})\s*[,.]?\s*(20\d\d)" % MONTHS, re.I)
CLOCK_RE = re.compile(r"(\d{1,2})[:.](\d{2})\s*([AP])\.?\s*M\b", re.I)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def poster_ids(page_html):
    # Poster images are hosted on Wix's image server. The id stays the same
    # for the life of a poster, so it works as a key.
    ids = re.findall(r"(2c4ad4_[0-9a-f]{32}~mv2\.(?:jpe?g|png))", page_html)
    return list(dict.fromkeys(ids))  # keep page order, drop repeats


def ocr(image_bytes):
    with tempfile.NamedTemporaryFile(suffix=".jpg") as f:
        f.write(image_bytes)
        f.flush()
        out = subprocess.run(
            ["tesseract", f.name, "stdout", "--psm", "6"],
            capture_output=True, text=True, check=True,
        )
    return out.stdout


def name_re(name):
    # Match a place name as whole words, allowing "Candau-ay", "Candauay" or "Candau ay".
    parts = re.split(r"[-\s]+", name)
    return re.compile(r"\b" + r"[-\s]?".join(map(re.escape, parts)) + r"\b", re.I)


PLACE_RES = [(b, name_re(b)) for b in BARANGAYS if not b.startswith("Poblacion")]
PLACE_RES += [("Mangnao-Canal", re.compile(r"\bMangnao\b", re.I))]
PLACE_RES += [("Poblacion %d" % i, re.compile(r"\bPoblacion\s*(?:No\.?\s*)?%d\b" % i, re.I)) for i in range(1, 9)]
PLACE_RES += [("Dumaguete City", re.compile(r"\bDumaguete\b", re.I))]
PLACE_RES += [(t, name_re(t)) for t in TOWNS]
PLACE_RES += [("Santa Catalina", re.compile(r"\bSta\.?\s*Catalina\b", re.I))]


def find_places(text):
    found = []
    for name, rx in PLACE_RES:
        if name not in found and rx.search(text):
            found.append(name)
    return found


def to_iso(m):
    d = dt.datetime.strptime("%s %s %s" % (m.group(1).title(), m.group(2), m.group(3)), "%B %d %Y")
    return d.date().isoformat()


def time_range(chunk):
    c = CLOCK_RE.findall(chunk)[:2]
    if len(c) < 2:
        return ""
    return " - ".join("%d:%s %s.M." % (int(h), mm, ap.upper()) for h, mm, ap in c)


def parse(text):
    """Split the poster text into one entry per date.

    The first date on a poster is the day it was posted. Every later date
    starts a new entry, and the text up to the next date is its areas.
    """
    dates = list(DATE_RE.finditer(text))
    if not dates:
        return None, []
    posted = to_iso(dates[0])
    entries = []
    for i, m in enumerate(dates[1:], start=1):
        end = dates[i + 1].start() if i + 1 < len(dates) else len(text)
        chunk = text[m.end():end]
        entries.append({
            "date": to_iso(m),
            "time": time_range(chunk),
            "places": find_places(chunk),
        })
    # Merge entries for the same date (some posters list a date twice).
    merged = {}
    for e in entries:
        if e["date"] in merged:
            old = merged[e["date"]]
            old["places"] += [p for p in e["places"] if p not in old["places"]]
            old["time"] = old["time"] or e["time"]
        else:
            merged[e["date"]] = e
    return posted, sorted(merged.values(), key=lambda e: e["date"])


def title_of(text):
    t = text.lower()
    if "vegetation" in t or "clearing" in t:
        return "For Vegetation Clearing"
    if "ngcp" in t and "unplanned" in t:
        return "NGCP Unplanned Power Outage"
    if "ngcp" in t:
        return "NGCP Work"
    if "maintenance" in t:
        return "For Maintenance"
    if "unplanned" in t:
        return "Unplanned Power Outage"
    return ""


def main():
    data = {"updated": None, "posters": []}
    if os.path.exists(DATA):
        with open(DATA) as f:
            data = json.load(f)
    known = {p["id"] for p in data["posters"]}
    today = dt.date.today().isoformat()
    added = 0

    for kind, url in PAGES.items():
        html = get(url).decode("utf-8", "ignore")
        ids = poster_ids(html)
        print("%s: %d posters on page" % (kind, len(ids)))
        for pid in ids:
            if pid in known:
                continue
            img_url = "https://static.wixstatic.com/media/" + pid
            try:
                text = ocr(get(img_url))
            except Exception as e:  # one bad poster should not stop the run
                print("  skip %s: %s" % (pid, e), file=sys.stderr)
                continue
            posted, entries = parse(text)
            data["posters"].append({
                "id": pid,
                "kind": kind,
                "image": img_url,
                "source": url,
                "first_seen": today,
                "posted": posted,
                "title": title_of(text),
                "entries": entries,
                "text": text.strip(),
            })
            known.add(pid)
            added += 1
            print("  new %s posted=%s dates=%s" % (pid[:14], posted, [e["date"] for e in entries]))

    if added == 0:
        print("nothing new")
        return
    data["posters"].sort(key=lambda p: (p["posted"] or p["first_seen"]), reverse=True)
    data["updated"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    with open(DATA, "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    print("added %d, total %d" % (added, len(data["posters"])))


if __name__ == "__main__":
    main()
