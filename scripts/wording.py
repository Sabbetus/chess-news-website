"""Words the site never uses, replaced in code rather than left to the prompt.

"Edged" for a narrow win has a double meaning the user doesn't want on the
site (user's rule, 2026-12-26). The noun ("a clock edge", "the edge of the
board") is fine. Quotations, links and quoted X posts are left as written.
"""
import re

_BEAT = {"edge": "beat", "edges": "beats", "edged": "beat", "edging": "beating"}
_MOVE = {"edge": "move", "edges": "moves", "edged": "moved", "edging": "moving"}
_DIRECTION = r"up|upwards?|above|ahead|closer|away|back|down|toward|towards|into|below|clear|nearer|forward"
_VERB = re.compile(
    r"(?<![-/\w])(?P<w>[Ee]dg(?:es|ed|ing))(?![-\w])(?P<out>\s+(?:out|past|by)\b)?(?P<dir>\s+(?:" + _DIRECTION + r")\b)?")
# The bare form is a verb only after "to" or before a name.
_BARE = re.compile(r"(?<![-/\w])(?:(?P<to>to\s+)(?P<a>[Ee]dge)|(?P<b>[Ee]dge))(?:\s+(?:out|past))?(?=\s+(?:the\s+)?[A-Z])")
_KEEP = re.compile(r'\]\([^)]*\)|https?://\S+|“[^”]*”')
_FM_KEEP = re.compile(r"^\s*(?:- )?(?:text|url|src|sourceUrl|gamePgn|credit):")


def _case(word: str, like: str) -> str:
    return word.capitalize() if like[0].isupper() else word


# "Small edges" is a noun: the verb has an object (a name or pronoun), "out"
# or a direction after it.
_OBJECT = re.compile(r"\s+(?:the\s+)?(?:[A-Z\d]|him\b|her\b|them\b|his\b|their\b)")
_PASSIVE = re.compile(r"\b(?:was|were|been|being|is|are|be|got|gets|getting)\s+$", re.IGNORECASE)


def _verb(m: re.Match) -> str:
    w = m.group("w")
    if w.lower() == "edges" and not (m.group("out") or m.group("dir") or _OBJECT.match(m.string, m.end())):
        return m.group(0)
    if m.group("dir"):
        return _case(_MOVE[w.lower()], w) + m.group("dir")
    beat = _BEAT[w.lower()]
    if w.lower() == "edged" and _PASSIVE.search(m.string[:m.start()]):
        beat = "beaten"
    return "Narrowly " + beat.capitalize() if w[0].isupper() else "narrowly " + beat


def _bare(m: re.Match) -> str:
    w = m.group("a") or m.group("b")
    # "a clock edge Carlsen kept": a noun before a name stays.
    if not m.group("to") and re.search(r"\b(?:an?|the|his|her|their|clock|time|rating|slight|small|clear)\s+$",
                                       m.string[:m.start()], re.IGNORECASE):
        return m.group(0)
    return (m.group("to") or "") + ("Narrowly Beat" if w[0].isupper() else "narrowly beat")


# "Mars" for spoils (user's rule, 2026-12-31: never anywhere). A person's
# middle name (Mehmet Mars Seven) stays; so do place names (Mar del Plata).
_MAR = {"mars": "spoils", "marred": "spoiled", "marring": "spoiling", "mar": "spoil"}
_MAR_RE = re.compile(r"(?<![-/.@\w])(?<!Mehmet )(?:[Mm]ars|[Mm]arred|[Mm]arring|(?<=to )mar)(?![-@\w]|\.\w)")


def _replace(text: str) -> str:
    text = _MAR_RE.sub(lambda m: _case(_MAR[m.group(0).lower()], m.group(0)), text)
    return _BARE.sub(_bare, _VERB.sub(_verb, text))


def no_edged(text: str) -> str:
    """Prose or one headline: every verb "edge" rewritten."""
    out, last = [], 0
    for m in _KEEP.finditer(text):
        out += [_replace(text[last:m.start()]), m.group(0)]
        last = m.end()
    return "".join(out) + _replace(text[last:])


def clean_article(content: str) -> str:
    """A whole article file: frontmatter fields and body."""
    out = []
    fences = 0
    for line in content.split("\n"):
        if line.strip() == "---" and fences < 2:
            fences += 1
        in_fm = fences < 2
        if in_fm and _FM_KEEP.match(line):
            out.append(line)
        elif in_fm:
            out.append(no_edged(line))
        else:
            # Straight-quoted speech in the body is someone's own words.
            parts = re.split(r'("[^"]*")', line)
            out.append("".join(p if i % 2 else no_edged(p) for i, p in enumerate(parts)))
    return "\n".join(out)
