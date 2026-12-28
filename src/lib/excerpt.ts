// Cards and the lead dek show a short excerpt rather than requiring a
// separate frontmatter field -- derived from the article body so the
// drafting pipeline doesn't need to produce yet another string.
export function excerptFrom(bodyMarkdown: string, maxLen = 200): string {
  const plain = bodyMarkdown
    // HTML tags in the body (a guide's short-answer box) are markup, not text:
    // the front page showed '<div class="short-answer"' (2026-12-28).
    .replace(/<\/?[a-z][^>]*>/gi, ' ')
    .replace(/^#.*$/gm, '')
    // A bold line of its own is a sub-heading: run into the next sentence it
    // read "The new champion Viswanathan Anand reviewed..." (2026-12-23).
    .replace(/^\s*\*\*[^*\n]+\*\*\s*$/gm, '')
    .replace(/[*_`>#]/g, '')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/\s+/g, ' ')
    .trim();

  if (plain.length <= maxLen) return plain;
  const cut = plain.slice(0, maxLen);
  const lastSpace = cut.lastIndexOf(' ');
  return `${cut.slice(0, lastSpace)}…`;
}
