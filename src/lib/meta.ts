// Meta descriptions aim at 120-160 characters (Bing flags shorter ones,
// 2026-11-30). `fitDescription` starts from the required text and adds
// optional sentences in order while the total stays within 160.
export const META_MAX = 160;

// An array entry lists alternatives: the first one that fits is used.
type Extra = string | false | null | undefined;
export function fitDescription(base: string, extras: (Extra | Extra[])[]): string {
  let out = base.trim();
  for (const e of extras) {
    for (const alt of Array.isArray(e) ? e : [e]) {
      if (!alt) continue;
      const next = `${out} ${alt.trim()}`;
      if (next.length <= META_MAX) { out = next; break; }
    }
  }
  return out;
}

// Shortens text to META_MAX at a word boundary, ending with an ellipsis.
export function trimDescription(text: string): string {
  if (text.length <= META_MAX) return text;
  return `${text.slice(0, META_MAX - 1).replace(/[\s,:;]+\S*$/, '')}…`;
}
