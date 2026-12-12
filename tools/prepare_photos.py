"""Straighten, crop and size the artwork photos.

Run from the repo root:  python3 tools/prepare_photos.py
Reads raw/photos.json and the photos in raw/, writes img/ and photos.js.

For each raw photo:
  1. perspective fix: the 4 canvas corners (raw/photos.json) are pulled to a rectangle,
     so only the artwork is left (no wall, floor or easel);
  2. aspect fix: the rectangle is set to the real proportions from the artwork's
     dimensions in index.html (e.g. 100 x 80 cm), changing x/y slightly instead of
     cutting the artwork;
  3. the result is saved at full resolution plus 1600 px and 800 px versions for phones.
Detail entries ("from" + "detail") are close-up crops of an already straightened photo.
Optional light fixes, all measured on the bare wall around the canvas (the wall is the reference
white, the artwork is never sampled): "wb" removes the colour cast of the room light ("canvas": a black-and-white
work is its own grey reference), "flat" evens
out light falloff (one side of the canvas darker than the other).
"inspiration" entries are the artist's source photos, only cropped to 4:5 and shown last.
"neutral" and "gamma" are for a photo with no usable wall (e.g. backlit by a window).
"trim" [top, bottom] is for a canvas whose corners fall outside the photo: those corners are
extrapolated from the edges and the rows with nothing behind them are cut off.
Nothing is painted, cloned or retouched: only geometry, crop, white balance and gentle contrast.
"""
import json, re, os, subprocess
import cv2, numpy as np

html = open("index.html", encoding="utf-8").read()
data = html[html.index("// ===== EDIT HERE"):html.index("// ===== END EDIT")]
works = json.loads(subprocess.check_output(["node", "-e", data + "\nconsole.log(JSON.stringify(WORKS))"]))
# multi-panel works ("2 panels, 40 x 40 cm each") keep the photo's own proportions
dims = {w["no"]: [float(x) for x in re.findall(r"[\d.]+", w["size"])[:2]] for w in works if "panel" not in w["size"] and len(re.findall(r"[\d.]+", w["size"])) >= 2}

cfg = json.load(open("raw/photos.json")); cfg.pop("_help", None)
os.makedirs("img", exist_ok=True)
SIZES = [("", None), ("-1600", 1600), ("-800", 800)]
done, manifest, saved = {}, {}, {}

def levels(im):
    lo, hi = np.percentile(im, 0.3), np.percentile(im, 99.7)
    im = np.clip((im.astype(np.float32) - lo) * 255.0 / max(hi - lo, 1), 0, 255).astype(np.uint8)
    return cv2.addWeighted(im, 1.2, cv2.GaussianBlur(im, (0, 0), 1.2), -0.2, 0)

def wall_ring(h, w, q):
    """Mask of the wall in a band just outside the canvas (skips the canvas itself)."""
    inner = np.zeros((h, w), np.uint8); cv2.fillConvexPoly(inner, q.astype(np.int32), 1)
    k = max(9, int(0.06 * min(h, w))) | 1
    outer = cv2.dilate(inner, np.ones((k, k), np.uint8))
    gap = cv2.dilate(inner, np.ones((15, 15), np.uint8))    # stay clear of the canvas edge and its shadow line
    return (outer > 0) & (gap == 0)

def white_balance(im, ring, full=False):
    px = im[ring].astype(np.float32)
    if full:                                                # neutral greys: correct fully
        m = px.mean(0); return np.clip(im.astype(np.float32) * (m.mean() / m), 0, 255).astype(np.uint8)
    L = px.mean(1); px = px[(L > np.percentile(L, 30)) & (L < np.percentile(L, 97))]   # bright, plain wall only
    m = px.mean(0); gain = m.mean() / m
    gain = 1 + 0.8 * (gain - 1)                             # 80 %: neutral, but keep a little of the room's warmth
    return np.clip(im.astype(np.float32) * gain, 0, 255).astype(np.uint8)

def flat_gain(im, ring):
    """Fit the wall's brightness as a smooth plane; return a gain map that levels it out."""
    h, w = im.shape[:2]
    ys, xs = np.nonzero(ring); L = im[ys, xs].astype(np.float32).mean(1)
    ok = (L > np.percentile(L, 20)) & (L < np.percentile(L, 98))
    xs, ys, L = xs[ok] / w, ys[ok] / h, L[ok]
    A = np.c_[np.ones_like(xs), xs, ys, xs * ys]
    coef = np.linalg.lstsq(A, L, rcond=None)[0]
    gx, gy = np.meshgrid(np.arange(w) / w, np.arange(h) / h)
    plane = coef[0] + coef[1] * gx + coef[2] * gy + coef[3] * gx * gy
    g = np.median(L) / np.maximum(plane, 1)
    return np.clip(1 + 0.7 * (g - 1), 0.8, 1.25).astype(np.float32)   # 70 %, never more than +-25 %

def save(key, im):
    base = key.replace(".jpg", "")
    out = []
    for suffix, long_side in SIZES:
        h, w = im.shape[:2]
        if long_side and max(h, w) > long_side:
            s = long_side / max(h, w); res = cv2.resize(im, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA)
        elif long_side:
            continue                       # never upscale
        else:
            res = im
        p = f"img/{base}{suffix}.jpg"
        cv2.imwrite(p, res, [cv2.IMWRITE_JPEG_QUALITY, 88 if suffix else 92, cv2.IMWRITE_JPEG_PROGRESSIVE, 1])
        out.append({"src": p, "w": res.shape[1], "h": res.shape[0]})
    return out

for key, c in cfg.items():
    if "from" in c: continue
    if c.get("inspiration"):   # the artist's source photo: no perspective or colour work, only a 4:5 crop
        im = cv2.imread(os.path.join("raw", key)); H, W = im.shape[:2]
        t, b = c.get("rows", [0, H]); im = im[t:b]; H = b - t           # drop black letterbox bars
        cx, cy, fw = c["focus"]; cw = int(fw * W); ch = min(int(cw * 1.25), H); cw = int(ch / 1.25)
        x0 = min(max(int(cx * W - cw / 2), 0), W - cw); y0 = min(max(int(cy * H - ch / 2), 0), H - ch)
        saved[key] = save(key, im[y0:y0 + ch, x0:x0 + cw])
        print(f"{key}: inspiration -> {cw}x{ch}")
        continue
    im = cv2.imread(os.path.join("raw", c.get("src", key))); h, w = im.shape[:2]
    no = key[:11]
    q = np.float32(c["corners"]) if c.get("corners") else np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    if c.get("wb") or c.get("flat"):
        ring = wall_ring(h, w, q)
        if c.get("flat"):
            im = np.clip(im.astype(np.float32) * flat_gain(im, ring)[..., None], 0, 255).astype(np.uint8)
        if c.get("wb") == "canvas":   # black-and-white artwork: its own greys are the neutral reference
            inner = np.zeros((h, w), np.uint8); cv2.fillConvexPoly(inner, q.astype(np.int32), 1)
            im = white_balance(im, inner > 0, full=True)
        elif c.get("wb"): im = white_balance(im, ring)
    tw = max(np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[2] - q[3]))
    th = max(np.linalg.norm(q[3] - q[0]), np.linalg.norm(q[2] - q[1]))
    a, b = sorted(dims.get(no, [tw, th]), reverse=True)
    target = (a / b) if tw >= th else (b / a)          # real width / height
    if abs(tw / th - 1) < 0.04 and abs(a / b - 1) < 0.04: target = 1.0
    if c.get("aspect"): target = c["aspect"]               # e.g. one 40 x 40 cm panel of a diptych
    # keep the pixel count, set the real proportions
    area = tw * th; TW = int(round((area * target) ** 0.5)); TH = int(round(TW / target))
    M = cv2.getPerspectiveTransform(q, np.float32([[0, 0], [TW, 0], [TW, TH], [0, TH]]))
    out = cv2.warpPerspective(im, M, (TW, TH), flags=cv2.INTER_LANCZOS4)
    if c.get("trim"):      # [top, bottom] as a share of the height: corners outside the photo leave empty
        t, b = c["trim"]   # triangles after the warp; cut those rows off rather than paint anything in
        out = out[int(t * TH):int(b * TH)]; TH = out.shape[0]
    m = int(c.get("inset", 0) * min(TW, TH))
    if m:
        out = cv2.resize(out[m:TH - m, m:TW - m], (TW, TH), interpolation=cv2.INTER_LANCZOS4)  # trim edge, keep proportions
    if c.get("levels"): out = levels(out)
    if c.get("neutral"):   # lit by warm room light only: pull the canvas's own average toward grey by this share
        o = out.astype(np.float32); m = o.reshape(-1, 3).mean(0)
        out = np.clip(o * (1 + c["neutral"] * (m.mean() / m - 1)), 0, 255).astype(np.uint8)
    if c.get("gamma"):     # < 1 brightens the mid-tones; blacks and whites stay put
        out = (255 * (out / 255.0) ** c["gamma"]).astype(np.uint8)
    done[key] = out
    saved[key] = save(key, out)
    print(f"{key}: {w}x{h} -> {TW}x{TH} (real {target:.3f}, photo was {tw/th:.3f})")

for key, c in cfg.items():
    if "from" not in c: continue
    if "focus" in c:   # 4:5 portrait detail around a point
        src = done[c["from"]]; H, W = src.shape[:2]; cx, cy, fw = c["focus"]
        cw = int(fw * W); ch = min(int(cw * 1.25), H); cw = int(ch / 1.25)
        x0 = min(max(int(cx * W - cw / 2), 0), W - cw); y0 = min(max(int(cy * H - ch / 2), 0), H - ch)
        crop = src[y0:y0 + ch, x0:x0 + cw]
        saved[key] = save(key, crop)
        print(f"{key}: detail of {c['from']} -> {crop.shape[1]}x{crop.shape[0]}")
        continue
    src = done[c["from"]]; H, W = src.shape[:2]; l, t, r, b = c["detail"]
    crop = src[int(t * H):int(b * H), int(l * W):int(r * W)]
    saved[key] = save(key, crop)
    print(f"{key}: detail of {c['from']} -> {crop.shape[1]}x{crop.shape[0]}")

# gallery order: each photo, then its zoomed details; other close-ups after
for key, c in cfg.items():
    if "from" in c: continue
    if c.get("inspiration"): continue
    manifest.setdefault(key[:11], []).append(saved[key])
    manifest[key[:11]] += [saved[k] for k, d in cfg.items() if d.get("from") == key and "focus" in d]
for key, c in cfg.items():   # inspiration photos close each gallery
    if c.get("inspiration"): manifest.setdefault(key[:11], []).append(saved[key])
for key, c in cfg.items():
    if "from" in c and "focus" not in c: manifest.setdefault(key[:11], []).append(saved[key])

with open("photos.js", "w") as f:
    f.write("// Generated by tools/prepare_photos.py. Each photo: [full, 1600 px, 800 px] versions.\n")
    f.write("const PHOTOS = " + json.dumps(dict(sorted(manifest.items())), indent=1) + ";\n")
# cache-busting: index.html loads photos.js?v=<hash>, so phones fetch the new list right after a deploy
import hashlib
v = hashlib.md5(open("photos.js", "rb").read()).hexdigest()[:8]
page = open("index.html", encoding="utf-8").read()
open("index.html", "w", encoding="utf-8").write(re.sub(r'src="photos\.js(\?v=\w+)?"', f'src="photos.js?v={v}"', page))
print("photos.js:", {k: len(v) for k, v in sorted(manifest.items())})
