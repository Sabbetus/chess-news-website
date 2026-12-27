import { readdirSync, readFileSync } from 'node:fs';
import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
import { visit } from 'unist-util-visit';
import generateSocialImages from './scripts/generate-social-images.mjs';
import linkHubs from './scripts/link-hubs.mjs';
import inlineTweets from './scripts/inline-tweets.mjs';
import ncfSlot from './scripts/ncf-slot.mjs';

// Every link in an article body (whether hand-written or AI-drafted) points
// off-site -- a source article, a tournament page, a Wikimedia Commons file.
// None of them should navigate the reader away from The Chess Herald in the same
// tab, so this rewrites every <a href="http(s)://..."> produced from
// Markdown to open in a new tab, site-wide, without relying on every
// caller (including future AI-generated content) remembering to add it.
function externalLinksNewTab() {
  return (tree) => {
    visit(tree, 'element', (node) => {
      if (node.tagName !== 'a') return;
      const href = node.properties?.href;
      if (typeof href !== 'string' || !/^https?:\/\//.test(href)) return;
      node.properties.target = '_blank';
      const rel = new Set((node.properties.rel || []).concat(['noopener', 'noreferrer']));
      node.properties.rel = Array.from(rel);
    });
  };
}

// Article slug -> its own last-changed date, read straight from the content
// files at config time. The sitemap integration doesn't see frontmatter, so
// without this every URL ships with no lastmod at all and crawlers get no
// freshness signal for a site whose whole point is being current.
function articleLastmod() {
  const dir = new URL('./src/content/articles/', import.meta.url);
  const dates = new Map();
  for (const name of readdirSync(dir)) {
    if (!name.endsWith('.md')) continue;
    const text = readFileSync(new URL(name, dir), 'utf-8');
    const frontmatter = text.split('---')[1] ?? '';
    // updatedDate when a piece has been corrected, publishDate otherwise --
    // matching the dateModified the article page itself reports.
    const updated = frontmatter.match(/^updatedDate:\s*"?(\d{4}-\d{2}-\d{2})/m);
    const published = frontmatter.match(/^publishDate:\s*"?(\d{4}-\d{2}-\d{2})/m);
    const date = updated?.[1] ?? published?.[1];
    if (date) dates.set(name.replace(/\.md$/, ''), date);
  }
  return dates;
}

const ARTICLE_LASTMOD = articleLastmod();

// Player and event pages carry their own review date; the rankings change
// with each FIDE list, the calendar with its data file.
function hubLastmod(section) {
  const dir = new URL(`./src/content/${section}/`, import.meta.url);
  return new Map(
    readdirSync(dir)
      .filter((n) => n.endsWith('.md'))
      .map((n) => [n.replace(/\.md$/, ''), readFileSync(new URL(n, dir), 'utf-8').match(/^updatedDate:\s*"?(\d{4}-\d{2}-\d{2})/m)?.[1]])
  );
}
const HUB_LASTMOD = { players: hubLastmod('players'), events: hubLastmod('events') };
const json = (f) => JSON.parse(readFileSync(new URL(`./data/${f}`, import.meta.url), 'utf-8'));
HUB_LASTMOD.events.set('calendar', json('chess-calendar.json').updated);
const RANKINGS_LASTMOD = json('fide-top100.json').fetchedAt;

export default defineConfig({
  site: 'https://chessherald.com',
  output: 'static',
  // Both of these lens URLs were real, published, presumably-indexed pages
  // before their lens was retired -- community-pulse -> upsets, and later
  // upsets -> results, when upsets was broadened to also cover standings/
  // contenders stories (see git log). Without these, anyone following an
  // old link or search result lands on a 404 instead of the closest
  // surviving page. GitHub Pages serves static files only, so Astro's
  // `redirects` (a build-time meta-refresh + JS redirect page, not a real
  // server 301) is what's available here.
  redirects: {
    '/lens/community': '/lens/results/',
    '/lens/upsets': '/lens/results/',
    // The parent of every article URL, never a page of its own. Search
    // Console reported it as a 404 (2026-10-07); the archive is the
    // all-articles list.
    '/articles': '/archive/',
  },
  integrations: [
    sitemap({
      // Listed in the index too, so submitting sitemap-index.xml in Search
      // Console covers the news sitemap without a separate submission.
      customSitemaps: ['https://chessherald.com/news-sitemap.xml'],
      // A redirect to /learn/, not a page.
      filter: (page) => !page.endsWith('/learn/puzzle/'),
      serialize(item) {
        const slug = item.url.match(/\/articles\/([^/]+)\/$/)?.[1];
        const [, section, hub] = item.url.match(/\.com\/(players|events)\/([^/]+)\/$/) ?? [];
        const date = slug
          ? ARTICLE_LASTMOD.get(slug)
          : hub
            ? HUB_LASTMOD[section].get(hub)
            : item.url.includes('/rankings/') && RANKINGS_LASTMOD;
        // Listing pages change whenever any article does, so stamping them
        // with a build time would be noise rather than signal, and they're
        // left without one.
        if (date) item.lastmod = new Date(`${date}T00:00:00Z`).toISOString();
        return item;
      },
    }),
    {
      name: 'social-images',
      hooks: {
        // Runs after Astro's own build, writing dist/social/<slug>.jpg for
        // every published article with a photo -- see
        // scripts/generate-social-images.mjs for why this can't just be
        // another getImage() call like the rest of the image pipeline.
        'astro:build:done': ({ dir }) => generateSocialImages(dir),
      },
    },
  ],
  markdown: {
    rehypePlugins: [linkHubs, inlineTweets, ncfSlot, externalLinksNewTab],
  },
});
