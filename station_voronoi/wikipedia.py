import csv
import hashlib
import html.parser
import json
import os
import re
import time

import requests

HEADERS = {"User-Agent": "station-voronoi/0.1 (https://github.com/kavigupta/station-voronoi)"}
WIKIDATA = "https://www.wikidata.org/w/api.php"
WIKIPEDIA = "https://en.wikipedia.org/w/api.php"
DAYS = 60
PAGEVIEW_BATCH = 50
WIKIDATA_BATCH = 50
WIKITEXT_BATCH = 50
RENDER_BATCH = 20
UNDATED = "undated"
STATION_INFOBOX = re.compile(r"\{\{\s*Infobox[ _](station|NYCS|New York City Subway station)\s*[|\n]", re.I)


def get(url, params, cache_dir, post=False):
    """The JSON response to a request, cached in `cache_dir` by its parameters."""
    key = json.dumps([url, sorted(params.items())])
    path = os.path.join(cache_dir, hashlib.sha256(key.encode()).hexdigest() + ".json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    for attempt in range(6):
        if post:
            response = requests.post(url, data=params, headers=HEADERS, timeout=120)
        else:
            response = requests.get(url, params=params, headers=HEADERS, timeout=60)
        if response.status_code != 429:
            break
        time.sleep(10 * (attempt + 1))
    response.raise_for_status()
    os.makedirs(cache_dir, exist_ok=True)
    with open(path + ".tmp", "w") as f:
        f.write(response.text)
    os.replace(path + ".tmp", path)
    return response.json()


def titles(qids, cache_dir):
    """English Wikipedia title of each Wikidata item that has one."""
    result = {}
    for i in range(0, len(qids), WIKIDATA_BATCH):
        params = dict(
            action="wbgetentities", ids="|".join(qids[i : i + WIKIDATA_BATCH]), props="sitelinks", sitefilter="enwiki", format="json"
        )
        for qid, entity in get(WIKIDATA, params, cache_dir)["entities"].items():
            link = entity.get("sitelinks", {}).get("enwiki")
            if link:
                result[qid] = link["title"]
    return result


def views(batch, cache_dir):
    """Views over the last DAYS days of each title in `batch`, following redirects."""
    params = dict(action="query", prop="pageviews", pvipdays=DAYS, titles="|".join(batch), redirects=1, format="json", formatversion=2)
    totals = {}
    while True:
        response = get(WIKIPEDIA, params, cache_dir)
        query = response["query"]
        for page in query["pages"]:
            totals[page["title"]] = totals.get(page["title"], 0) + sum(v or 0 for v in page.get("pageviews", {}).values())
        if "continue" not in response:
            break
        params = params | response["continue"]
    return {title: totals.get(now, 0) for title, now in follow(batch, query).items()}


class Infobox(html.parser.HTMLParser):
    """`rows` are (header, label, data) texts of the first infobox's rows, with footnote markers dropped."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.depth, self.done, self.cell, self.skip = [], 0, False, None, 0

    def handle_starttag(self, tag, attrs):
        classes = (dict(attrs).get("class") or "").split()
        if tag == "table" and not self.done and (self.depth or "infobox" in classes):
            self.depth += 1
        elif self.depth and tag in ("sup", "style"):
            self.skip += 1
        elif tag == "br" or self.depth > 1 and tag in ("tr", "th", "td"):
            self.handle_data(" ")
        elif self.depth == 1 and tag == "tr":
            self.rows.append({})
        elif self.depth == 1 and tag in ("th", "td") and self.rows:
            kind = next((c.removeprefix("infobox-") for c in classes if c in ("infobox-header", "infobox-label", "infobox-data")), None)
            self.cell = kind
            if kind:
                self.rows[-1][kind] = ""

    def handle_endtag(self, tag):
        if tag == "table" and self.depth:
            self.depth -= 1
            self.done = self.depth == 0
        elif self.depth and tag in ("sup", "style"):
            self.skip -= 1

    def handle_data(self, data):
        if self.depth and self.cell and not self.skip and self.rows:
            self.rows[-1][self.cell] += data


def follow(requested, query):
    """The title each requested title ends up at after normalization and redirects."""
    target = {t: t for t in requested}
    for step in query.get("normalized", []) + query.get("redirects", []):
        for title, now in target.items():
            if now == step["from"]:
                target[title] = step["to"]
    return target


def wikitexts(names, cache_dir):
    """Current wikitext of each page in `names` that exists."""
    result = {}
    for i in range(0, len(names), WIKITEXT_BATCH):
        batch = names[i : i + WIKITEXT_BATCH]
        params = dict(
            action="query",
            prop="revisions",
            rvprop="content",
            rvslots="main",
            titles="|".join(batch),
            redirects=1,
            format="json",
            formatversion=2,
        )
        query = get(WIKIPEDIA, params, cache_dir)["query"]
        content = {page["title"]: page["revisions"][0]["slots"]["main"]["content"] for page in query["pages"] if "revisions" in page}
        result |= {title: content[now] for title, now in follow(batch, query).items() if now in content}
    return result


def template_at(text, start):
    """Top-level parameters of the template opening at `start`, as (name or position, value) pairs."""
    depth, parts, piece, i = 0, [], start + 2, start + 2
    while i < len(text):
        pair = text[i : i + 2]
        if pair in ("{{", "[["):
            depth += 1
            i += 2
        elif pair in ("}}", "]]"):
            if depth == 0:
                parts.append(text[piece:i])
                break
            depth -= 1
            i += 2
        elif text[i] == "|" and depth == 0:
            parts.append(text[piece:i])
            piece = i = i + 1
        else:
            i += 1
    params = []
    for k, part in enumerate(parts[1:]):
        name, eq, value = part.partition("=")
        params.append((name.strip(), value.strip()) if eq else (str(k + 1), part.strip()))
    return params


def passenger_snippet(title, text):
    """An infobox holding just the passenger fields of the page's station infobox, or None."""
    text = re.sub(r"<!--.*?-->|<ref[^>/]*/>|<ref[^>]*>.*?</ref>", "", text, flags=re.S)
    m = STATION_INFOBOX.search(text)
    if not m:
        return None
    params = dict(template_at(text, m.start()))
    if m.group(1).lower() != "station":
        station = params.get("pass_station_name") or title
        params["passengers"] = "{{Infobox New York City Subway station/ridership|" + station + "|" + params.get("passengers", "") + "}}"
        params["pass_year"] = "{{Infobox New York City Subway station/ridership/year}}"
        params["pass_system"] = "annual entries"
    fields = {k: v for k, v in params.items() if re.match(r"m?pass", k) and v}
    if not any("passengers" in k for k in fields):
        return None
    # the infobox hides passengers without a year
    if "passengers" in fields and "pass_year" not in fields:
        fields["pass_year"] = UNDATED
    return "{{Infobox station\n" + "".join(f"| {k} = {v}\n" for k, v in fields.items()) + "}}"


def render(snippets, cache_dir):
    """Infobox rows (header, label, data) of each snippet, rendered in batches."""
    result = {}
    titles = sorted(snippets)
    for i in range(0, len(titles), RENDER_BATCH):
        batch = titles[i : i + RENDER_BATCH]
        text = "".join(f"\n\nSNIPPET{k}END\n\n{snippets[t]}" for k, t in enumerate(batch))
        params = dict(action="parse", text=text, prop="text", contentmodel="wikitext", disablelimitreport=1, format="json", formatversion=2)
        pieces = re.split(r"SNIPPET(\d+)END", get(WIKIPEDIA, params, cache_dir, post=True)["parse"]["text"])
        for k, piece in zip(pieces[1::2], pieces[2::2], strict=True):
            parser = Infobox()
            parser.feed(piece)
            result[batch[int(k)]] = rows(parser.rows)
    return result


def rows(raw):
    result, header = [], ""
    for row in raw:
        row = {k: " ".join(v.split()) for k, v in row.items()}
        if "header" in row:
            header = row["header"]
        elif "data" in row:
            result.append((header, row.get("label", ""), row["data"]))
    return result


# unlabeled counts at least this large are taken to be annual
ANNUAL_ABOVE = 20000
COUNT = re.compile(r"(?<![\d.,])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(\s*million)?(?![\d%])")
DATE = re.compile(r"(?:19|20)\d\d|FY\s?\d\d")
YEAR = re.compile(r"^(?:FY\s?)?(?:19|20)\d\d(?:\s?[–-]\s?(?:\d\d){1,2})?\b")
ANNUAL = re.compile(r"annual|yearly|total boardings|per year|a year|/\s?y(?:ea)?r", re.I)
MONTHLY = re.compile(r"monthly|per month|a month|/\s?mo(?:nth)?\b", re.I)
DAILY = re.compile(r"daily|weekday|wkdy|per day|a day|/\s?day|average day", re.I)
BOTH_WAYS = re.compile(r"(?:boardings|entries|ons)\s*(?:and|&|\+|/)\s*(?:alightings|exits|offs)|exits and entries|on-offs", re.I)
RANK = re.compile(r"\b(?:rank|of)\s*$", re.I)
RANK_OF = re.compile(r"\s*(?:out\s+)?of\s+\d", re.I)
WEEKEND = re.compile(r"weekend|saturday|sunday", re.I)
ONE_WAY_OUT = re.compile(r"\s*(?:alightings|exits|offs)\b", re.I)


def counts(text):
    """Each count in a Passengers entry, with the text up to the next count."""
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r"[\d.,]+\s*%", "", text)
    found = []
    for m in COUNT.finditer(text):
        if m.group(1).isdigit() and not m.group(3) and YEAR.match(text[m.start() :]) and 1900 <= int(m.group(1)[:4]) <= 2035:
            continue
        if ONE_WAY_OUT.match(text, m.end()) or RANK.search(text[: m.start()]) or RANK_OF.match(text, m.end()):
            continue
        value = float(m.group(1).replace(",", "") + "." + (m.group(2) or "0")) * (1e6 if m.group(3) else 1)
        found.append((value, m.start(), m.end()))
    return [(value, text[end : found[i + 1][1] if i + 1 < len(found) else len(text)]) for i, (value, _, end) in enumerate(found)]


def system(text):
    """The row's last parenthetical that isn't a unit, which names the system the count is for."""
    names = [
        p.strip() for p in re.findall(r"\(([^()]*)\)", text) if not any(unit.search(p) for unit in (DAILY, MONTHLY, ANNUAL, BOTH_WAYS))
    ]
    return names[-1] if names else ""


def daily(value, unit, system):
    """Daily boardings and how the unit was decided."""
    # Amtrak counts are annual boardings plus alightings
    if "Amtrak" in system:
        return value / 2 / 365, "annual"
    if BOTH_WAYS.search(unit):
        value /= 2
    if ANNUAL.search(unit):
        return value / 365, "annual"
    if MONTHLY.search(unit):
        return value * 12 / 365, "monthly"
    if DAILY.search(unit):
        return value, "daily"
    if value >= ANNUAL_ABOVE:
        return value / 365, "guessed annual"
    return value, "guessed daily"


def boardings(rows):
    """Daily boardings summed over the counts in each system's first row, with each unit's source, or None."""
    per_system = {}
    for header, label, data in rows:
        if not (header in ("Passengers", "Traffic") and (DATE.search(label) or label == UNDATED) or label == "Passengers"):
            continue
        found = []
        row = [(value, unit) for value, unit in counts(data) if value]
        # weekend counts are an alternative to weekday ones, when there are any
        if not all(WEEKEND.search(unit) for _, unit in row):
            row = [(value, unit) for value, unit in row if not WEEKEND.search(unit)]
        for value, unit in row:
            text = f"{label} {unit}"
            # a unit stated once for the row applies to counts that state none
            if DAILY.search(data) and not any(u.search(text) for u in (ANNUAL, MONTHLY, DAILY)):
                text += " daily"
            found.append(daily(value, text, system(unit) or system(data)))
        # a row stating daily counts gives its other counts as the same riders in other units
        if any(u == "daily" for _, u in found):
            found = [c for c in found if c[1] == "daily"]
        if found and system(data) not in per_system:
            per_system[system(data)] = found
    if not per_system:
        return None
    found = [c for cs in per_system.values() for c in cs]
    return sum(v for v, _ in found), "; ".join(sorted({u for _, u in found}))


def fetch(data_dir, cache_dir):
    qids = set()
    for name in ("osm_stations.csv", "bus_stations.csv"):
        with open(os.path.join(data_dir, name)) as f:
            qids |= {row["wikidata"] for row in csv.DictReader(f) if row["wikidata"].startswith("Q")}
    qids = sorted(qids)
    title = titles(qids, os.path.join(cache_dir, "wikidata"))
    names = sorted(set(title.values()))
    total = {}
    for i in range(0, len(names), PAGEVIEW_BATCH):
        total |= views(names[i : i + PAGEVIEW_BATCH], os.path.join(cache_dir, "pageviews"))
    text = wikitexts(names, os.path.join(cache_dir, "wikitext"))
    snippets = {name: passenger_snippet(name, text[name]) for name in text}
    rendered = render({name: s for name, s in snippets.items() if s}, os.path.join(cache_dir, "render"))
    with open(os.path.join(data_dir, "wikipedia.csv"), "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["wikidata", "title", "views", "boardings", "boardings_unit"])
        for qid in qids:
            if qid in title:
                found = boardings(rendered.get(title[qid], []))
                writer.writerow([qid, title[qid], total[title[qid]], *(found and (round(found[0], 1), found[1]) or ("", ""))])
