import { SOCIAL } from './social';

// The site as an organisation, for structured data: one entity (@id) that
// the front page, every article and the publisher field all point at.
// sameAs lists the site's own profiles only -- sister sites are other
// things, not the same one.
export const PUBLISHER = {
  '@type': 'NewsMediaOrganization',
  '@id': 'https://chessherald.com/#organization',
  name: 'The Chess Herald',
  url: 'https://chessherald.com/',
  logo: { '@type': 'ImageObject', url: 'https://chessherald.com/favicon.png', width: 512, height: 512 },
  sameAs: SOCIAL.map((s) => s.url).filter(Boolean),
  publishingPrinciples: 'https://chessherald.com/about/',
};
