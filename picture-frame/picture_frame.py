#!/usr/bin/env python3
"""Picture Frame: a polaroid-style post flies onto your video (picture-in-picture),
a video or photo plays inside the frame's window, and the heart turns red with a pop.

Created by Sandy Smith (iamsandysmith.com) with Claude, December 2026. MIT License.

  python picture_frame.py main.mp4 out.mp4 --media clip.mp4 --start 2 --end 7
  python picture_frame.py main.mp4 out.mp4 --media photo.jpg --start 2 --end 7 --size 0.6 --y 0.62
  python picture_frame.py --save-frame my_frame.png          # export the built-in frame to edit or restyle

Options
  --media       video or image shown inside the frame (default: a still of the main video)
  --media-from  where to start inside the media video, seconds (default 0)
  --start/--end when the frame is on screen, seconds of the main video
  --size        frame width as a share of the screen width (default 0.58)
  --x/--y       where the frame's centre lands, as shares of width/height (default 0.5 / 0.75)
  --tilt        resting tilt in degrees (default -4)
  --heart-at    seconds after the frame lands before the heart turns red (default 0.8)
  --frame       your own frame PNG (default: the built-in frame, drawn in code)
  --caption     text under the icons on the built-in frame (default "Like. Comment. Share!")
  --still       comma-separated seconds: save PNG check frames instead of a video
  --save-frame  write the built-in frame to a PNG and stop

Your own frame PNG works if it has:
  - one big pure-black window (where the media goes), and
  - a dark outline heart as the leftmost icon in the row just under the window.
Needs: Python 3, numpy, opencv-python, Pillow, and ffmpeg on the PATH.
"""
import argparse, math, random, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

RED = np.float32([237, 73, 86]) / 255


def ease_out(x): x = min(1, max(0, x)); return 1 - (1 - x) ** 3
def ease_in(x): x = min(1, max(0, x)); return x ** 3
def ease_back(x):
    x = min(1, max(0, x)) - 1; s = 1.7; return x * x * ((s + 1) * x + s) + 1


# ---------------------------------------------------------------- the built-in frame
def build_frame(caption='Like. Comment. Share!'):
    """Draw an original polaroid-style post: white card, black window, tape, heart / comment / send icons."""
    W, H, S = 900, 1100, 3                      # drawn at 3x, then scaled down for smooth edges
    im = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    u = lambda v: int(v * S)
    d.rounded_rectangle([u(20), u(20), u(880), u(1080)], u(14), fill=(250, 249, 246, 255))
    wx, wy, ww = 70, 80, 760
    d.rectangle([u(wx), u(wy), u(wx + ww), u(wy + ww)], fill=(0, 0, 0, 255))
    ink, lw = (17, 17, 17, 255), u(7)
    iy = wy + ww + 62                            # icon row centre
    # heart outline (closed, so it can be filled red later)
    hx, r = 120, 34
    pts = []
    for k in range(120):
        t = k / 120 * 2 * math.pi
        x = 16 * math.sin(t) ** 3; y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((u(hx + x * r / 16), u(iy - y * r / 16 - 4)))
    d.line(pts + [pts[0]], fill=ink, width=lw, joint='curve')
    # comment bubble
    cx = 215; d.ellipse([u(cx - 32), u(iy - 32), u(cx + 32), u(iy + 30)], outline=ink, width=lw)
    d.polygon([(u(cx - 30), u(iy + 34)), (u(cx - 20), u(iy + 10)), (u(cx - 6), u(iy + 24))], fill=ink)
    # send arrow (paper plane)
    sx = 305
    plane = [(u(sx - 36), u(iy - 6)), (u(sx + 34), u(iy - 34)), (u(sx + 6), u(iy + 34)), (u(sx - 4), u(iy + 4))]
    d.line(plane + [plane[0]], fill=ink, width=lw, joint='curve'); d.line([plane[3], plane[1]], fill=ink, width=lw)
    # caption
    try: f = ImageFont.load_default(size=u(40))
    except TypeError: f = ImageFont.load_default()
    if caption: d.text((u(70), u(iy + 95)), caption, font=f, fill=(40, 40, 40, 255), anchor='lm')
    im = im.resize((W, H), Image.LANCZOS)
    # tape across the top-left corner, slightly see-through
    tape = Image.new('RGBA', (300, 78), (226, 211, 178, 205))
    td = ImageDraw.Draw(tape)
    for x in range(0, 300, 5): td.line([x, 0, x, 3], fill=(0, 0, 0, 0)); td.line([x + 2, 75, x + 2, 78], fill=(0, 0, 0, 0))
    tape = tape.rotate(28, expand=True, resample=Image.BICUBIC)
    shadow = Image.new('RGBA', tape.size, (0, 0, 0, 0)); shadow.putalpha(tape.getchannel('A').point(lambda a: a // 5))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(4)), (-6, 6))
    im.alpha_composite(tape, (-40, -2))
    return np.asarray(im)


def analyse(frame_rgba):
    """Find the black window and the heart icon in the frame artwork."""
    a = frame_rgba.astype(np.float32) / 255
    dark = (a[..., :3].max(2) < 0.12) & (a[..., 3] > 0.8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(dark.astype(np.uint8), 8)
    big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    win = (lab == big).astype(np.uint8)
    x, y, w, h = cv2.boundingRect(win)
    win = np.zeros_like(win); win[y:y + h, x:x + w] = dark[y:y + h, x:x + w]   # include black bits cut off by the tape
    window = cv2.GaussianBlur(cv2.dilate(win, np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 0.8)
    # heart: the leftmost icon in the band just under the window
    band = dark.copy(); band[:y + h + 10] = False; band[y + h + int(h * 0.16):] = False
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(band.astype(np.uint8), 8)
    comps = sorted([i for i in range(1, n2) if st2[i, cv2.CC_STAT_AREA] > 60], key=lambda i: st2[i, cv2.CC_STAT_LEFT])
    if not comps: raise SystemExit('No heart icon found under the window of the frame image.')
    hi = comps[0]; hx, hy, hw, hh = st2[hi, 0], st2[hi, 1], st2[hi, 2], st2[hi, 3]
    outline = (lab2 == hi).astype(np.uint8)
    fill = np.zeros((outline.shape[0] + 2, outline.shape[1] + 2), np.uint8)
    seed = (hx + hw // 2, hy + int(hh * 0.45))
    inside = (1 - outline).copy(); cv2.floodFill(inside, fill, seed, 2)
    heart = ((inside == 2) | (outline == 1)).astype(np.uint8)
    heart[:hy - 2] = 0; heart[hy + hh + 2:] = 0; heart[:, :hx - 2] = 0; heart[:, hx + hw + 2:] = 0
    heart = cv2.dilate(heart, np.ones((3, 3), np.uint8)).astype(np.float32)
    return window, (x, y, w, h), heart, (hx, hy, hw, hh)


class Media:
    def __init__(self, path, start, fallback):
        self.img = None; self.cap = None
        if path and path.lower().rsplit('.', 1)[-1] in ('jpg', 'jpeg', 'png', 'webp'):
            self.img = np.asarray(Image.open(path).convert('RGB'), np.float32) / 255
        elif path:
            self.cap = cv2.VideoCapture(path); self.cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000); self.last = None
        else:
            self.img = fallback

    def next(self):
        if self.img is not None: return self.img
        ok, f = self.cap.read()
        if ok: self.last = cv2.cvtColor(f, cv2.COLOR_BGR2RGB).astype(np.float32) / 255
        return self.last


def cover(img, w, h, focus_y=0.4):
    ih, iw = img.shape[:2]; s = max(w / iw, h / ih)
    r = cv2.resize(img, (max(w, int(iw * s + 0.5)), max(h, int(ih * s + 0.5))), interpolation=cv2.INTER_AREA)
    x0 = (r.shape[1] - w) // 2; y0 = int((r.shape[0] - h) * focus_y)
    return r[y0:y0 + h, x0:x0 + w]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src', nargs='?'); ap.add_argument('dst', nargs='?')
    ap.add_argument('--media'); ap.add_argument('--media-from', type=float, default=0.0)
    ap.add_argument('--start', type=float); ap.add_argument('--end', type=float)
    ap.add_argument('--size', type=float, default=0.58); ap.add_argument('--x', type=float, default=0.5); ap.add_argument('--y', type=float, default=0.75)
    ap.add_argument('--tilt', type=float, default=-4.0); ap.add_argument('--heart-at', type=float, default=0.8)
    ap.add_argument('--frame'); ap.add_argument('--caption', default='Like. Comment. Share!')
    ap.add_argument('--still'); ap.add_argument('--save-frame')
    a = ap.parse_args()

    art = np.asarray(Image.open(a.frame).convert('RGBA')) if a.frame else build_frame(a.caption)
    if a.save_frame:
        Image.fromarray(art).save(a.save_frame); print('saved', a.save_frame); return
    if not (a.src and a.dst and a.start is not None and a.end is not None):
        ap.error('give a video, an output file, --start and --end (or --save-frame FILE)')

    cap = cv2.VideoCapture(a.src); fps = cap.get(cv2.CAP_PROP_FPS) or 30
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    ok, f0 = cap.read(); cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    if ok and (f0.shape[1], f0.shape[0]) != (W, H): W, H = f0.shape[1], f0.shape[0]

    window, (wx, wy, ww, wh), heart, (hx, hy, hw, hh) = analyse(art)
    fw = int(W * a.size); k = fw / art.shape[1]; fh = int(art.shape[0] * k)
    rs = lambda m, interp=cv2.INTER_AREA: cv2.resize(m, (fw, fh), interpolation=interp)
    art_s = rs(art.astype(np.float32) / 255); win_s = np.clip(rs(window), 0, 1)[..., None]; heart_s = np.clip(rs(heart), 0, 1)
    WX, WY, WW, WH = int(wx * k), int(wy * k), int(ww * k) + 2, int(wh * k) + 2
    HX, HY, HW, HH = hx * k, hy * k, hw * k, hh * k; hcx, hcy = HX + HW / 2, HY + HH / 2
    shadow = cv2.GaussianBlur(art_s[..., 3], (0, 0), fw * 0.025) * 0.45      # soft drop shadow for the card

    fallback = cv2.cvtColor(f0, cv2.COLOR_BGR2RGB).astype(np.float32) / 255 if ok else np.zeros((H, W, 3), np.float32)
    media = Media(a.media, a.media_from, fallback)
    rnd = random.Random(4); burst = [(rnd.uniform(-1, 1), rnd.uniform(0.6, 1.2), rnd.uniform(0.35, 0.6), rnd.uniform(-25, 25)) for _ in range(6)]

    stills = [float(s) for s in a.still.split(',')] if a.still else None
    want = {int(round(t * fps)) for t in stills} if stills else None
    enc = None
    if want is None:
        enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', f'{fps}', '-i', '-',
                                '-i', a.src, '-map', '0:v', '-map', '1:a:0?', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium',
                                '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-shortest', a.dst], stdin=subprocess.PIPE)
    i = -1; dur = a.end - a.start; T_IN, T_OUT = 0.55, 0.4
    while True:
        ok, f = cap.read()
        if not ok: break
        i += 1; t = i / fps
        if want is not None and i > max(want): break
        img = cv2.cvtColor(f, cv2.COLOR_BGR2RGB).astype(np.float32) / 255
        if a.start <= t < a.end:
            lt = t - a.start
            # 1) the card: frame art with the media in the window and the heart state
            m = media.next()
            card = art_s.copy()
            if m is not None:
                fill = np.zeros((fh, fw, 3), np.float32); fill[WY:WY + WH, WX:WX + WW] = cover(m, min(WW, fw - WX), min(WH, fh - WY))[:fh - WY, :fw - WX]
                card[..., :3] = card[..., :3] * (1 - win_s) + fill * win_s
            ht = lt - T_IN - a.heart_at
            if ht >= 0:
                red = np.clip(ht / 0.08, 0, 1)
                pop = 1 + 0.38 * math.sin(min(1, ht / 0.32) * math.pi) * (1 - min(1, ht / 0.32) * 0.3)
                M = cv2.getRotationMatrix2D((hcx, hcy), 0, pop)
                hm = cv2.warpAffine(heart_s, M, (fw, fh), flags=cv2.INTER_LINEAR)[..., None] * red
                card[..., :3] = card[..., :3] * (1 - hm) + RED * hm; card[..., 3:] = np.maximum(card[..., 3:], hm)
                for bx, by, bs, br in burst:     # little hearts float up and fade
                    p = ht / 0.9
                    if 0 < p < 1:
                        s = bs * (0.6 + 0.4 * p); al = (1 - p) * min(1, p * 6)
                        M2 = cv2.getRotationMatrix2D((hcx, hcy), br, s)
                        M2[0, 2] += bx * HW * 1.2 * p; M2[1, 2] -= by * HH * 2.6 * p
                        bm = cv2.warpAffine(heart_s, M2, (fw, fh), flags=cv2.INTER_LINEAR)[..., None] * al
                        card[..., :3] = card[..., :3] * (1 - bm) + RED * bm; card[..., 3:] = np.maximum(card[..., 3:], bm)
            # 2) motion: fly in from the bottom right with an overshoot, fly out to the left
            kin = ease_back(lt / T_IN); kout = ease_in((lt - (dur - T_OUT)) / T_OUT) if lt > dur - T_OUT else 0
            cx = W * a.x + (1 - kin) * W * 0.75 - kout * W * 1.1
            cy = H * a.y + (1 - kin) * H * 0.35 - kout * H * 0.08
            ang = a.tilt + (1 - kin) * 22 + kout * 18; sc = 0.7 + 0.3 * min(1, lt / T_IN)
            sway = 0.6 * math.sin(lt * 2.1) if kout == 0 and lt > T_IN else 0
            M = cv2.getRotationMatrix2D((fw / 2, fh / 2), ang + sway, sc); M[0, 2] += cx - fw / 2; M[1, 2] += cy - fh / 2
            layer = cv2.warpAffine(card, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
            Ms = M.copy(); Ms[0, 2] += W * 0.012; Ms[1, 2] += H * 0.012
            sh = cv2.warpAffine(shadow, Ms, (W, H), flags=cv2.INTER_LINEAR)[..., None]
            img = img * (1 - sh)
            al = layer[..., 3:4]; img = img * (1 - al) + layer[..., :3] * al
        rgb = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
        if want is not None:
            if i in want:
                p = a.dst.rsplit('.', 1)[0] + f'_{t:.2f}.png'; Image.fromarray(rgb).save(p); print('saved', p)
        else:
            enc.stdin.write(rgb.tobytes())
    if enc: enc.stdin.close(); enc.wait(); print('Done:', a.dst)


if __name__ == '__main__':
    main()
