// Marks where the Nordic Chess Festival banner goes inside an article
// (user's call, 2026-12-03): just before the second bold sub-heading,
// after the first section; with fewer than two sub-headings, after the
// third paragraph (and any quoted posts that belong to it); in a short
// piece (fewer than six paragraphs), at the end. Never inside a quote,
// a post or the board. The article page moves the banner into the slot.
const MIN_PARAGRAPHS = 6;

// Learn guides use real headings (h2) instead of bold lines, and open with a
// "short answer" box the banner must stay out of (user's catch, 2026-12-31).
function isHeading(n) {
  if (n.type === 'element' && n.tagName === 'h2') return true;
  return n.type === 'element' && n.tagName === 'p' &&
    n.children?.filter((c) => !(c.type === 'text' && !c.value.trim())).length === 1 &&
    n.children.find((c) => c.type === 'element')?.tagName === 'strong';
}
const isPara = (n) => n.type === 'element' && n.tagName === 'p' && !isHeading(n);
const SLOT = { type: 'element', tagName: 'div', properties: { className: ['ncf-slot'] }, children: [] };

export default function ncfSlot() {
  return (tree, file) => {
    const path = file?.path ?? file?.history?.[0] ?? '';
    if (!path.includes('/content/articles/')) return;
    const kids = tree.children;
    const paras = kids.filter(isPara).length;
    let at = kids.length;
    if (paras >= MIN_PARAGRAPHS) {
      const headings = kids.map((n, i) => (isHeading(n) ? i : -1)).filter((i) => i >= 0);
      if (headings.length >= 2) {
        at = headings[1];
      } else {
        let seen = 0;
        for (let i = 0; i < kids.length; i++) {
          if (isPara(kids[i]) && ++seen === 3) {
            at = i + 1;
            // Skip past anything that isn't a paragraph or heading (a quoted
            // post, a list) so the banner never splits a paragraph from it.
            while (at < kids.length && kids[at].type === 'element' && !isPara(kids[at]) && !isHeading(kids[at])) at++;
            break;
          }
        }
      }
    }
    kids.splice(at, 0, structuredClone(SLOT));
  };
}
