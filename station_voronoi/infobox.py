import re

from bs4 import BeautifulSoup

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
        if not (header in ("Passengers", "Traffic") and (DATE.search(label) or not label) or label == "Passengers"):
            continue
        found = []
        row = [(value, unit) for value, unit in counts(data) if value]
        # weekend counts are an alternative to weekday ones, when there are any
        if not all(WEEKEND.search(unit) for _, unit in row):
            row = [(value, unit) for value, unit in row if not WEEKEND.search(unit)]
        # a row giving counts from several years gives the latest year's
        years = [max(re.findall(r"(?:19|20)\d\d", " ".join(re.findall(r"\(([^()]*)\)", unit))), default="") for _, unit in row]
        row = [c for c, year in zip(row, years, strict=True) if year in ("", max(years, default=""))]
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


def ridership(html):
    """Daily boardings in a page's first infobox, and how their units were decided, or None."""
    return boardings(rows(html))


def rows(html):
    """(header, label, data) texts of the first infobox's data rows, without footnote markers."""
    table = BeautifulSoup(html, "html.parser").find("table", class_="infobox")
    if table is None:
        return []
    for tag in table.find_all(["sup", "style"]):
        tag.decompose()
    # nested boxes' cells and line breaks would otherwise run into their neighbors' text
    for tag in table.find_all(["br", "tr", "th", "td"]):
        tag.insert_before(" ")
    result, header, first = [], "", False
    for tr in table.find_all("tr"):
        if tr.find_parent("table") is not table:
            continue
        cells = {}
        for cell in tr.find_all(["th", "td"], recursive=False):
            kind = next(
                (
                    c.removeprefix("infobox-")
                    for c in cell.get("class", [])
                    if c in ("infobox-header", "infobox-label", "infobox-data", "infobox-full-data")
                ),
                None,
            )
            if kind:
                cells[kind] = " ".join(cell.get_text().split())
        if "header" in cells:
            header, first = cells["header"], True
        elif "data" in cells:
            result.append((header, cells.get("label", ""), cells["data"]))
        # a full-width cell is its header's data only as the first row under it, and not when it holds a subbox
        elif first and cells.get("full-data") and not tr.find("table"):
            result.append((header, "", cells["full-data"]))
        if "header" not in cells and any(cells.values()):
            first = False
    return result
