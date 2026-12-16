// Nordic Chess Festival banner, with rotation (festival's package, 2026-12-16).
// The Chess Herald: our fill-in element is .ncf-rotator (.ncf-slot already marks
// the article section break, scripts/ncf-slot.mjs), and where our layout shows
// two photos (articles, player and event pages) the two-photo variants are used,
// as on phones.
//
// Put <div class="ncf-slot" data-lang="en"></div> where the banner should appear (data-lang: en, fi, es, pt, de or cs),
// and load this file on every page with a slot (at the end of <body>, or with `defer`).
// Each page view shows one of the banners below at random, never the same one twice in a row. On phones each banner
// is split into two (photos 1-2 and photos 3-4). The little x hides the banner on every page of the site for a week.

(function () {
  // The site's domain, for the tracking tag on the links (utm_source).
  var UTM_SOURCE = 'chessherald.com';
  var HIDE_KEY = 'ncf-banner-hidden-until';
  var LAST_KEY = 'ncf-banner-last';

  // ---- Content: edit here to add or change banners -------------------------------------------------------------
  // site: festival address per language; close: label of the hide button; copy: the text every banner uses (a banner
  // may carry its own 'copy'); photos: file -> alt text (each needs ncf-banner/<file>.webp for desktop and
  // ncf-banner/<file>-m.webp for phones); banners: four photos each (optional: path, weight, showFrom/showUntil as
  // YYYY-MM-DD, phone: [[a, b], [c, d]]).
  var DATA = {
      "site": {
          "en": "https://nordicchess.fi/",
          "fi": "https://nordicchess.fi/fi/",
          "es": "https://nordicchess.fi/",
          "pt": "https://nordicchess.fi/",
          "de": "https://nordicchess.fi/",
          "cs": "https://nordicchess.fi/"
      },
      "close": {
          "en": "Hide for a week",
          "fi": "Piilota viikoksi",
          "es": "Ocultar durante una semana",
          "pt": "Ocultar por uma semana",
          "de": "Eine Woche ausblenden",
          "cs": "Skrýt na týden"
      },
      "copy": {
          "en": {
              "meta": "9-round open in Finland · June 2027",
              "tag": "Grandmasters, content creators",
              "tagEm": "and you, across the board",
              "cta": "Learn more & register →"
          },
          "fi": {
              "meta": "9 kierroksen avoin turnaus · kesäkuu 2027",
              "tag": "Suurmestareita, sisällöntuottajia",
              "tagEm": "ja sinä, laudan toisella puolella",
              "cta": "Lue lisää ja ilmoittaudu →"
          },
          "es": {
              "meta": "Open de 9 rondas en Finlandia · junio 2027",
              "tag": "Grandes maestros, creadores de contenido",
              "tagEm": "y tú, al otro lado del tablero",
              "cta": "Más información e inscripción →"
          },
          "pt": {
              "meta": "Open de 9 rondas na Finlândia · junho de 2027",
              "tag": "Grandes mestres, criadores de conteúdo",
              "tagEm": "e você, do outro lado do tabuleiro",
              "cta": "Saiba mais e inscreva-se →"
          },
          "de": {
              "meta": "9-Runden-Open in Finnland · Juni 2027",
              "tag": "Großmeister, Content Creator",
              "tagEm": "und du, am anderen Brett",
              "cta": "Mehr erfahren und anmelden →"
          },
          "cs": {
              "meta": "Open na 9 kol ve Finsku · červen 2027",
              "tag": "Velmistři, tvůrci obsahu",
              "tagEm": "a vy, naproti u šachovnice",
              "cta": "Více informací a registrace →"
          }
      },
      "photos": {
          "nigel-short": "Nigel Short",
          "eric-rosen": "Eric Rosen",
          "bodhana-sivanandan": "Bodhana Sivanandan",
          "alexandra-prado": "Alexandra Prado",
          "tomi-nyback": "Tomi Nybäck",
          "sarunas-sulskis": "Šarūnas Šulskis",
          "boris-chatalbashev": "Boris Chatalbashev",
          "allan-stig-rasmussen": "Allan Stig Rasmussen",
          "alba-de-lomas-busquets": "Alba de Lomas Busquets",
          "mika-karttunen": "Mika Karttunen"
      },
      "banners": [
          {
              "id": "guests",
              "weight": 1,
              "path": "",
              "photos": [
                  "nigel-short",
                  "eric-rosen",
                  "bodhana-sivanandan",
                  "alexandra-prado"
              ]
          },
          {
              "id": "grandmasters",
              "weight": 1,
              "path": "",
              "photos": [
                  "tomi-nyback",
                  "sarunas-sulskis",
                  "boris-chatalbashev",
                  "allan-stig-rasmussen"
              ]
          },
          {
              "id": "creators",
              "weight": 1,
              "path": "",
              "photos": [
                  "eric-rosen",
                  "alba-de-lomas-busquets",
                  "alexandra-prado",
                  "mika-karttunen"
              ]
          }
      ]
  };
  // ---------------------------------------------------------------------------------------------------------------

  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;'); }

  // Phones show two photos at a time, so there each banner is offered as two banners.
  function variants(banners, phone) {
    if (!phone) return banners;
    var out = [];
    banners.forEach(function (b) {
      var pairs = b.phone || [b.photos.slice(0, 2), b.photos.slice(2, 4)].filter(function (p) { return p.length; });
      pairs.forEach(function (photos, i) {
        var copy = {}; for (var k in b) copy[k] = b[k];
        copy.id = b.id + '-' + (i + 1); copy.photos = photos; out.push(copy);
      });
    });
    return out;
  }

  // One that is running today, not the one shown last, at random by weight.
  function pick(banners, lastId, today) {
    var running = banners.filter(function (b) { return (!b.showFrom || b.showFrom <= today) && (!b.showUntil || today <= b.showUntil); });
    var pool = running.length > 1 ? running.filter(function (b) { return b.id !== lastId; }) : running;
    if (!pool.length) return null;
    var total = pool.reduce(function (n, b) { return n + (b.weight == null ? 1 : b.weight); }, 0);
    var r = Math.random() * total;
    for (var i = 0; i < pool.length; i++) {
      r -= pool[i].weight == null ? 1 : pool[i].weight;
      if (r < 0) return pool[i];
    }
    return pool[pool.length - 1];
  }

  function href(banner, lang) {
    var base = DATA.site[lang] || DATA.site.en;
    return base + (banner.path || '') + '?utm_source=' + encodeURIComponent(UTM_SOURCE) +
      '&utm_medium=banner&utm_campaign=festival-2027&utm_content=' + banner.id;
  }

  function html(banner, lang) {
    var c = (banner.copy && banner.copy[lang]) || DATA.copy[lang] || DATA.copy.en;
    var faces = banner.photos.map(function (file, i) {
      var img = '<img src="/ncf-banner/' + file + '.webp" width="320" height="291" alt="' + esc(DATA.photos[file] || '') + '" loading="lazy">';
      var pic = i < 2
        ? '<picture><source media="(max-width: 760px)" srcset="/ncf-banner/' + file + '-m.webp">' + img + '</picture>'
        : img;
      return '<span class="ncf-face">' + pic + '</span>';
    }).join('');
    return '<div class="ncf-wrap"><a class="ncf-banner" href="' + esc(href(banner, lang)) + '" lang="' + esc(lang) + '" target="_blank" rel="noopener">' +
      '<div class="ncf-body"><p class="ncf-title">Nordic <em>Chess</em> Festival</p>' +
      '<div class="ncf-meta">' + esc(c.meta) + '</div>' +
      '<p class="ncf-tag">' + esc(c.tag) + ' <em>' + esc(c.tagEm) + '</em></p>' +
      '<span class="ncf-cta">' + esc(c.cta) + '</span></div>' +
      '<div class="ncf-faces">' + faces + '</div></a>' +
      '<button type="button" class="ncf-close" aria-label="' + esc(DATA.close[lang] || DATA.close.en) + '"><svg viewBox="0 0 10 10" aria-hidden="true"><path d="M1 1l8 8M9 1L1 9" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" fill="none"/></svg></button></div>';
  }

  function fill() {
    var slots = document.querySelectorAll('.ncf-rotator');
    if (!slots.length || document.documentElement.classList.contains('ncf-hidden')) return;
    var lastId = '';
    try { lastId = localStorage.getItem(LAST_KEY) || ''; } catch (e) {}
    var phone = window.matchMedia('(max-width: 760px)').matches ||
      Array.prototype.some.call(slots, function (el) { return !!el.closest('.ncf-article, .ncf-hub'); });
    var banner = pick(variants(DATA.banners, phone), lastId, new Date().toISOString().slice(0, 10));
    if (!banner) return;
    Array.prototype.forEach.call(slots, function (el) {
      el.innerHTML = html(banner, el.getAttribute('data-lang') || 'en');
      el.className += ' ncf-filled';
    });
    try { localStorage.setItem(LAST_KEY, banner.id); } catch (e) {}
  }

  // The x hides the banner on every page for a week (the snippet in ncf-banner-head.html applies it before first paint).
  document.addEventListener('click', function (e) {
    if (!e.target.closest || !e.target.closest('.ncf-close')) return;
    try { localStorage.setItem(HIDE_KEY, String(Date.now() + 7 * 24 * 60 * 60 * 1000)); } catch (err) {}
    document.documentElement.classList.add('ncf-hidden');
  });

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fill); else fill();
})();
