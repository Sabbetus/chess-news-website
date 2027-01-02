"""Monthly upkeep of the player pages from data/fide-top100.json, after each
new FIDE list: new classical peaks (only where the page states a peak), the
"On FIDE's <month> list: ..." line, and "A Indian" -> "An Indian". It prints
federation and title differences for a person to check. Never removes a page.

    python3 scripts/refresh_player_pages.py
"""
import json
import re
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LISTS = [("players", "top 100"), ("women", "women's top 25"), ("juniors", "junior top 25"),
         ("girls", "girls top 25"), ("rapid", "rapid top 100"), ("rapidWomen", "rapid women's top 25"),
         ("rapidJuniors", "rapid junior top 25"), ("rapidGirls", "rapid girls top 25"),
         ("blitz", "blitz top 100"), ("blitzWomen", "blitz women's top 25"),
         ("blitzJuniors", "blitz junior top 25"), ("blitzGirls", "blitz girls top 25")]
LINE_RE = re.compile(r"On FIDE's \w+ \d{4} list: [^\n]*")


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def refresh(text: str, data: dict, today: str) -> tuple[str, list[str]]:
    """The page's new text and notes about what a person should check."""
    notes: list[str] = []
    found = re.search(r'^fideId: "(\d+)"', text, re.M)
    if not found:
        return text, notes
    fide_id = found.group(1)
    month = datetime.strptime(data["period"], "%Y-%m").strftime("%B %Y")
    entries = [(label, p) for key, label in LISTS for p in data.get(key, []) if str(p["fideId"]) == fide_id]
    new = text
    rating = next((p["rating"] for key in ("players", "women", "juniors", "girls") for p in data.get(key, [])
                   if str(p["fideId"]) == fide_id), None) or data.get("pageRatings", {}).get(fide_id, {}).get("standard")
    peak = re.search(r'peakRating:\n  rating: (\d+)\n  month: "[^"]*"', new)
    if peak and rating and rating > int(peak.group(1)):
        new = new.replace(peak.group(0), f'peakRating:\n  rating: {rating}\n  month: "{month}"')
        notes.append(f"peak {peak.group(1)} -> {rating}")
        if peak.group(1) in new:
            notes.append(f"text still says {peak.group(1)}")
    line = LINE_RE.search(new)
    if line and entries:
        places = ", ".join(f"{ordinal(p['rank'])} in the {label}" for label, p in entries)
        new = new.replace(line.group(0), f"On FIDE's {month} list: {places}.")
    new = re.sub(r"\bA (?=(?:Indian|American|Iranian|Azerbaijani|Armenian|Austrian|English|Estonian|Argentinian|Argentine|Australian|Italian|Israeli|Egyptian|Algerian)\b)", "An ", new)
    if entries:
        listed = entries[0][1]
        for field in ("federation", "title"):
            have = re.search(rf'^{field}: "(.*?)"', new, re.M)
            if listed.get(field) and (have.group(1) if have else "") != listed[field]:
                notes.append(f"{field}: page {have.group(1) if have else 'none'}, list {listed[field]}")
    if new != text:
        new = re.sub(r'^updatedDate: ".*?"', f'updatedDate: "{today}"', new, flags=re.M)
    return new, notes


def main() -> None:
    data = json.loads((ROOT / "data" / "fide-top100.json").read_text(encoding="utf-8"))
    changed = 0
    for path in sorted((ROOT / "src" / "content" / "players").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        new, notes = refresh(text, data, date.today().isoformat())
        if new != text:
            path.write_text(new, encoding="utf-8")
            changed += 1
        for note in notes:
            print(f"{path.stem}: {note}")
    print(f"{changed} page(s) changed.")


if __name__ == "__main__":
    main()
