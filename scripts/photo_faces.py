"""Record where the main face sits in every article photo (data/photo-faces.json).

The site cuts tall photos to a 4:3 slice near the top, and share cards to a
wider one. That suits most portraits, but on a close-up it cut the chin off
(Khagan Ahmad, 2026-12-28). src/lib/photoCrop.mjs reads this file and moves
the slice only for a photo whose face the usual one cuts.

    python3 scripts/photo_faces.py            # photos not yet in the file

Each entry is [top, bottom] of the largest face as shares of the photo's
height (forehead to chin), or null when no face was found. Detector: YuNet
(MIT), scripts/models/. Needs opencv-python-headless.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "src" / "content" / "articles" / "_images"
OUT = ROOT / "data" / "photo-faces.json"
MODEL = ROOT / "scripts" / "models" / "face_detection_yunet_2023mar.onnx"
MIN_SCORE = 0.6


def main() -> None:
    faces = json.loads(OUT.read_text()) if OUT.exists() else {}
    files = {p.name: p for p in IMAGES.glob("*.webp")}
    new = sorted(set(files) - set(faces))
    if new:
        import cv2

        detector = cv2.FaceDetectorYN.create(str(MODEL), "", (320, 320), MIN_SCORE)
        for name in new:
            img = cv2.imread(str(files[name]))
            if img is None:
                print(f"  photo faces: can't read {name}")
                continue
            h, w = img.shape[:2]
            scale = 640 / max(h, w)
            small = cv2.resize(img, None, fx=scale, fy=scale)
            sh, sw = small.shape[:2]
            detector.setInputSize((sw, sh))
            _, found = detector.detect(small)
            box = max(found, key=lambda f: f[2] * f[3]) if found is not None and len(found) else None
            faces[name] = None if box is None else [round(float(box[1]) / sh, 3), round(float(box[1] + box[3]) / sh, 3)]
    faces = {name: faces[name] for name in sorted(faces) if name in files}
    OUT.write_text("{\n" + ",\n".join(f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in faces.items()) + "\n}\n")
    print(f"  photo faces: {len(new)} new photo(s), {len(faces)} in all")


if __name__ == "__main__":
    main()
