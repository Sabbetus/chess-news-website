"""Publish the Learn guide due today from guides-queue/ (one a day, 28
December 2026 to 10 January 2027; user's call, 2026-12-27).

The morning review runs this before its tests and build. Each queued file is
"<date>_<slug>.md", complete and already approved by the user; every file
dated today or earlier moves into src/content/articles/, replacing the old
version of a rewritten guide. A missed day is caught up on the next run.

    python3 scripts/publish_guide.py [YYYY-MM-DD]
"""

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "guides-queue"
ARTICLES = ROOT / "src" / "content" / "articles"
SOCIAL = ROOT / "data" / "social-queue.json"


def dead_links(text: str, articles: Path) -> list[str]:
    """Slugs of linked articles that aren't published."""
    out = []
    for slug in sorted(set(re.findall(r"\]\(/articles/([^/)]+)/\)", text))):
        f = articles / f"{slug}.md"
        if not f.exists() or 'reviewStatus: "published"' not in f.read_text(encoding="utf-8"):
            out.append(slug)
    return out


def publish_due(today: str, queue: Path = QUEUE, articles: Path = ARTICLES) -> list[str]:
    done = []
    for f in sorted(queue.glob("*.md")):
        date, slug = f.stem.split("_", 1)
        if date > today:
            break
        text = f.read_text(encoding="utf-8")
        dead = dead_links(text, articles)
        if dead:
            raise SystemExit(f"{slug} links to unpublished articles: {', '.join(dead)}")
        text = re.sub(r"^publishDate: .*$", f'publishDate: "{today}"', text, count=1, flags=re.M)
        (articles / f"{slug}.md").write_text(text, encoding="utf-8")
        f.unlink()
        done.append(slug)
    return done


def requeue_social(slugs: list[str], path: Path = SOCIAL) -> None:
    """A rewritten guide was posted in October: forget that, so that
    social_post.py posts it again with its new headline and copy."""
    queue = json.loads(path.read_text(encoding="utf-8"))
    kept = [e for e in queue if e["slug"] not in slugs]
    if len(kept) != len(queue):
        path.write_text(json.dumps(kept, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    day = sys.argv[1] if len(sys.argv) > 1 else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    slugs = publish_due(day)
    requeue_social(slugs)
    print("Published:", ", ".join(slugs) or "nothing due")
