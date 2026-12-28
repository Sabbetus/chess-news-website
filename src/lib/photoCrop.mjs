// Which horizontal slice of a tall photo to show. The usual slice starts a
// little below the top and stays exactly as it was for every photo it suits;
// it only moves when it would cut the main face (data/photo-faces.json,
// written by scripts/photo_faces.py). All values are in source pixels.
import faces from '../../data/photo-faces.json' with { type: 'json' };

// A cut smaller than this share of the face isn't visible.
const MIN_CUT = 0.02;
// Room left under the chin, as a share of the slice.
const CHIN_ROOM = 0.05;
// Faces smaller than this share of the slice are bystanders in a wide shot.
const MIN_FACE = 0.2;
// A face taller than this share of the slice doesn't fit with any hair.
const MAX_FACE = 0.85;

/** `src` is any path or URL ending in the photo's file name. */
export function photoName(src) {
  const file = decodeURIComponent(String(src).split('?')[0].split('/').pop() ?? '');
  // Astro's built name: <name>.<hash>.webp
  return file in faces ? file : file.replace(/\.[\w-]{8}(\.\w+)$/, '$1');
}

/**
 * The slice's top, given its usual top and its height.
 * `fits` is false when the face is too tall for the slice.
 */
export function sliceTop(name, photoHeight, usualTop, sliceHeight) {
  const face = faces[name];
  const usual = { top: usualTop, moved: false, fits: true, face: null };
  if (!face) return usual;
  const [top, bottom] = face.map((v) => v * photoHeight);
  const size = bottom - top;
  if (size < sliceHeight * MIN_FACE || bottom - (usualTop + sliceHeight) < size * MIN_CUT) return usual;
  const wanted = bottom + sliceHeight * CHIN_ROOM - sliceHeight;
  const moved = Math.min(Math.max(wanted, usualTop), photoHeight - sliceHeight);
  return { top: moved, moved: true, fits: size <= sliceHeight * MAX_FACE, face: [top, bottom] };
}
