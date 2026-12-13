#!/usr/bin/env python3
"""Self-test of screen_doc.py's slides mode on a synthetic recording with known answers.

    python3 selftest_slides.py [--keep DIR]

Builds a 218-s Zoom-like recording at 5 fps (40 s of camera, then 9 slides with a
three-step build, a pen annotation, a pointer moving over a figure, a 2-s slide, a return
to an earlier slide, 25 s of an embedded moving picture, a floating toolbar, speaker
thumbnails and h264 compression, then 20 s of camera), runs `probe` and `slides`, and
checks the sharing session, every still state (start and end within 1 s, slide number,
new/partial/revisit) and the unsettled stretch. Prints PASS or the differences; exit
status 1 on failure. Needs ffmpeg, numpy, opencv.
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1920, 1080, 5
SX, SY, SW, SH = 100, 180, 1280, 720
CROP = "105,185,1375,895"
font = cv2.FONT_HERSHEY_SIMPLEX

def base(title):
    s = np.full((SH, SW, 3), 255, np.uint8)
    cv2.rectangle(s, (0, 0), (SW, 90), (120, 60, 20), -1)
    cv2.putText(s, title, (30, 60), font, 1.4, (255, 255, 255), 3, cv2.LINE_AA)
    cv2.putText(s, "Seminar 2027", (SW - 260, SH - 20), font, .8, (120, 120, 120), 2, cv2.LINE_AA)
    return s

def text(s, lines, y0=160):
    for i, l in enumerate(lines): cv2.putText(s, l, (60, y0 + i * 60), font, 1.1, (30, 30, 30), 2, cv2.LINE_AA)
    return s

def make_video(path):
    rng = np.random.default_rng(1)
    S = {1: text(base("Quantum computing in Clifford algebras"), ["D. Presenter", "9 January 2027"], 300),
         2: text(base("Outline"), ["1. Witt basis", "2. Spinor spaces", "3. Gates"])}
    b = [text(base("Witt basis"), ["f_j = (e_j - i e_j+n)/2"])]
    b.append(text(b[-1].copy(), ["", "f_j^2 = 0"])); b.append(text(b[-1].copy(), ["", "", "f_j f_k^+ + f_k^+ f_j = delta_jk"]))
    S[3] = b
    S[4] = text(base("Spinor spaces"), ["S = C_2n I", "I = f_1 f_1^+ ... f_n f_n^+"])
    s5 = base("Bloch sphere"); cv2.circle(s5, (640, 420), 220, (40, 40, 40), 3); cv2.line(s5, (640, 200), (640, 640), (40, 40, 40), 2); S[5] = s5
    S[6] = text(base("Backup slide"), ["(flipped through quickly)"])
    s7 = text(base("CNOT"), ["CNOT = I_1 - K_1 X_2"]); s7b = s7.copy(); cv2.ellipse(s7b, (330, 160), (260, 40), 0, 0, 360, (0, 0, 220), 4)
    S[7] = [s7, s7b]
    S[8] = text(base("A simulation"), ["(embedded video below)"])
    S[9] = text(base("Thank you"), ["Questions?"], 300)
    seq = [("cam", 40, None, None, None),
           ("slide", 12, S[1], 1, "new"), ("slide", 20, S[2], 2, "new"),
           ("slide", 8, S[3][0], 3, "new"), ("slide", 6, S[3][1], 3, "partial"), ("slide", 10, S[3][2], 3, "partial"),
           ("slide", 15, S[4], 4, "new"), ("cursor", 25, S[5], 5, "new"), ("slide", 2, S[6], 6, "new"),
           ("slide", 8, S[7][0], 7, "new"), ("slide", 7, S[7][1], 7, "partial"),
           ("slide", 10, S[4], 4, "revisit"), ("video", 25, S[8], 8, "unsettled"), ("slide", 10, S[9], 9, "new"),
           ("cam", 20, None, None, None)]
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-crf", "28", "-preset", "veryfast", "-pix_fmt", "yuv420p", path],
                         stdin=subprocess.PIPE)
    t, truth = 0.0, []
    cam = rng.integers(40, 140, (H // 8, W // 8, 3)).astype(np.uint8)
    for kind, dur, img, sid, tk in seq:
        if sid: truth.append(dict(t0=t, t1=t + dur, slide=sid, kind=tk))
        for k in range(int(dur * FPS)):
            if kind == "cam":
                f = cv2.resize(cam, (W, H)).astype(np.int16) + rng.integers(-20, 20, (H, W, 3), dtype=np.int16)
                f = np.clip(f, 0, 255).astype(np.uint8)
            else:
                f = np.full((H, W, 3), 235, np.uint8)
                cv2.rectangle(f, (400, 60), (1500, 120), (40, 40, 40), -1)
                sl = img.copy()
                if kind == "cursor" and 8 * FPS <= k < 13 * FPS:
                    cv2.circle(sl, (300 + 60 * (k - 8 * FPS), 400), 10, (0, 0, 0), -1)
                if kind == "video":
                    patch = np.full((300, 500, 3), 230, np.uint8)
                    cv2.circle(patch, (int(250 + 200 * np.sin(k / 3)), int(150 + 100 * np.cos(k / 4))), 60, (30, 90, 200), -1)
                    cv2.rectangle(patch, (0, (k * 12) % 300), (500, (k * 12) % 300 + 30), (60, 60, 60), -1)
                    sl[250:550, 390:890] = patch
                f[SY:SY + SH, SX:SX + SW] = sl
                th = np.clip(rng.normal(120, 40, (200, 300, 3)), 0, 255).astype(np.uint8)
                f[150:350, 1580:1880] = th; f[380:580, 1580:1880] = th[::-1]
            p.stdin.write(f.tobytes())
        t += dur
    p.stdin.close(); p.wait()
    return truth

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--keep", default=None, help="keep the video and outputs in this folder")
    a = ap.parse_args()
    d = a.keep or tempfile.mkdtemp(prefix="selftest_slides_"); os.makedirs(d, exist_ok=True)
    video = os.path.join(d, "synthetic.mp4"); out = os.path.join(d, "out")
    truth = make_video(video)
    sd = os.path.join(HERE, "screen_doc.py")
    subprocess.run([sys.executable, sd, "--out", out, "probe", video], check=True, capture_output=True)
    subprocess.run([sys.executable, sd, "--out", out, "slides", video, "--crop", CROP], check=True, capture_output=True)
    pr = json.load(open(os.path.join(out, "probe.json")))
    sj = json.load(open(os.path.join(out, "s0", "slides.json")))
    errs = []
    ses = pr["sessions"]
    if len(ses) != 1 or abs(ses[0]["start"] - 40) > 1 or abs(ses[0]["end"] - 198) > 1:
        errs.append(f"sharing session: expected 40-198 s, got {[(s['start'], s['end']) for s in ses]}")
    want = [x for x in truth if x["kind"] != "unsettled"]
    got = sj["states"]
    # slide numbers in the output count only slides with a still image, so map the truth's ids
    ids = {}; nxt = 1
    for x in want:
        if x["kind"] == "new": ids[x["slide"]] = nxt; nxt += 1
    if len(got) != len(want):
        errs.append(f"{len(got)} states found, {len(want)} expected")
    for x, g in zip(want, got):
        tag = f"truth {x['t0']:.0f}-{x['t1']:.0f}s slide {x['slide']} {x['kind']}"
        if abs(g["t0"] - x["t0"]) > 1.2 or abs(g["t1"] - x["t1"]) > 1.2:
            errs.append(f"{tag}: times {g['t0']:.1f}-{g['t1']:.1f}")
        if g["kind"] != x["kind"]: errs.append(f"{tag}: kind {g['kind']}")
        if g["slide"] != ids.get(x["slide"]): errs.append(f"{tag}: slide {g['slide']}, expected {ids.get(x['slide'])}")
    un = sj.get("unsettled", [])
    if len(un) != 1 or abs(un[0][0] - 163) > 1.5 or abs(un[0][1] - 188) > 1.5:
        errs.append(f"unsettled: expected one stretch 163-188 s, got {un}")
    if errs:
        print("FAIL"); [print(" ", e) for e in errs]; print("outputs in", d); sys.exit(1)
    print(f"PASS: 1 session, {len(got)} states ({sum(g['kind'] == 'partial' for g in got)} builds, "
          f"{sum(g['kind'] == 'revisit' for g in got)} return), 1 unsettled stretch" + (f"; outputs in {d}" if a.keep else ""))

if __name__ == "__main__":
    main()
