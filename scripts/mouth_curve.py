#!/usr/bin/env python3
"""Mouth-open curve per clip with MediaPipe FaceLandmarker (Tasks API): ratio = inner-lip gap (13-14) / nose length (168-2),
plus the jawOpen blendshape.  Works on source clips or on a final render (use --fps-override for CFR renders).

Example:
  python scripts/mouth_curve.py --download-model models/face_landmarker.task
  python scripts/mouth_curve.py --model models/face_landmarker.task --out work/mouth_curves.json clips/*.mp4
"""
import argparse, os, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lipsync_core as L
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clips", nargs="*"); ap.add_argument("--out")
    ap.add_argument("--model", default="models/face_landmarker.task")
    ap.add_argument("--download-model", metavar="PATH", help="download the FaceLandmarker model to PATH and exit")
    ap.add_argument("--time-offset", type=float, default=0.0, help="add to every timestamp (e.g. song start for a render)")
    a = ap.parse_args()
    if a.download_model:
        os.makedirs(os.path.dirname(a.download_model) or ".", exist_ok=True)
        urllib.request.urlretrieve(MODEL_URL, a.download_model); print("saved", a.download_model); return
    if not a.clips or not a.out: ap.error("clips and --out are required")
    import cv2, numpy as np, mediapipe as mp
    from mediapipe.tasks.python import vision, BaseOptions
    out = L.load_json(a.out) if os.path.exists(a.out) else {}
    for f in a.clips:
        lm = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=a.model), running_mode=vision.RunningMode.VIDEO,
            num_faces=1, output_face_blendshapes=True))
        cap = cv2.VideoCapture(f); fps = cap.get(cv2.CAP_PROP_FPS) or 24.0; i = 0; rows = []
        while True:
            ok, fr = cap.read()
            if not ok: break
            r = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)), int(i * 1000 / fps))
            ts = round(a.time_offset + i / fps, 4)
            if r.face_landmarks:
                p = np.array([[q.x * fr.shape[1], q.y * fr.shape[0]] for q in r.face_landmarks[0]])
                jaw = next((b.score for b in r.face_blendshapes[0] if b.category_name == "jawOpen"), None) if r.face_blendshapes else None
                rows.append([ts, round(L.mouth_ratio(p), 4), None if jaw is None else round(jaw, 4),
                             [int(p[13][0] / 2 + p[14][0] / 2), int(p[13][1] / 2 + p[14][1] / 2)]])
            else: rows.append([ts, None, None, None])
            i += 1
        lm.close()
        key = os.path.splitext(os.path.basename(f))[0]
        out[key] = {"fps": fps, "rows": rows}
        miss = sum(1 for r in rows if r[1] is None)
        print(f"{key}: {len(rows)} frames, face missing in {miss}")
    L.save_json(out, a.out)

if __name__ == "__main__":
    main()
