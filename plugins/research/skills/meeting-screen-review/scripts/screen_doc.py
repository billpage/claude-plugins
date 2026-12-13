#!/usr/bin/env python3
"""Recover a scrolled shared document from a meeting recording and align it with the transcript.

Subcommands (run in this order; every output goes to --out, default ./screen_doc_out):

  contact  VIDEO            contact sheet of frames every N seconds with times: to see the
                            layout, when sharing starts and stops, and whether it is a
                            scrolled document or slides
  probe    VIDEO            per-second brightness/saturation; finds screen-sharing sessions;
                            saves one full frame per session, with a labelled pixel grid, for choosing the crop
  track    VIDEO --session N --crop X0,Y0,X1,Y1
                            SCROLLED DOCUMENT: measures scrolling, finds the settled views,
                            verifies every shift at full resolution, stitches the document, finds pages
  slides   VIDEO --session N --crop X0,Y0,X1,Y1
                            SLIDES: finds the still periods, classifies each change as a new
                            slide, a build/partial change, or a return to an earlier slide,
                            saves every state at full resolution
  align    VTT              parses the transcript and maps each cue to what was on screen
                            (page range or slide), using the track/slides outputs of every session
  timeline                  draws the "page or slide on screen / who is speaking" figure

If probe cannot find the sessions (dark or colourful slides), add them by hand with
`--session-times START-END` (seconds or m:ss) to track/slides; read them off the contact sheet.
For a grid frame at any time (to choose the crop), use `frame VIDEO --at M:SS`.

Times are recording times in seconds. If the video is a part cut from a longer recording,
pass --offset SECONDS (the part's start in the full recording) to probe and track so that
the times line up with the transcript.

Requires ffmpeg/ffprobe, numpy, opencv-python (cv2); matplotlib for `timeline`.
"""
import argparse, bisect, json, os, re, subprocess, sys
import numpy as np

# ----------------------------------------------------------------------------- helpers

def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout

def video_info(video):
    out = json.loads(sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                         "stream=width,height,r_frame_rate:format=duration", "-of", "json", video]))
    st = out["streams"][0]; num, den = st["r_frame_rate"].split("/")
    return dict(w=int(st["width"]), h=int(st["height"]), fps=float(num) / float(den),
                duration=float(out["format"]["duration"]))

def fmt(t):
    t = max(0, t); return "%d:%02d" % (t // 60, t % 60)

def load(out, name):
    with open(os.path.join(out, name)) as f: return json.load(f)

def save(out, name, obj):
    with open(os.path.join(out, name), "w") as f: json.dump(obj, f, indent=1, ensure_ascii=False)

def frame_reader(video, start, dur, vf, w, h, pix="gray"):
    """Yield frames (numpy arrays) of size w x h after filter chain vf."""
    ch = 1 if pix == "gray" else 3
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(start), "-i", video, "-t", str(dur),
                          "-vf", vf, "-f", "rawvideo", "-pix_fmt", pix, "-"],
                         stdout=subprocess.PIPE, bufsize=10**8)
    n = w * h * ch
    try:
        while True:
            b = p.stdout.read(n)
            if len(b) < n: break
            a = np.frombuffer(b, np.uint8)
            yield a.reshape(h, w) if ch == 1 else a.reshape(h, w, 3)
    finally:
        p.kill()

# ----------------------------------------------------------------------------- probe

def cmd_probe(a):
    os.makedirs(a.out, exist_ok=True)
    info = video_info(a.video)
    stats = os.path.join(a.out, "stats.txt")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-vf",
                    f"fps=1,scale=480:-2,signalstats,metadata=print:file={stats}", "-f", "null", "-"],
                   check=True)
    Y, S = [], []
    for line in open(stats):
        if "YAVG=" in line: Y.append(float(line.split("=")[1]))
        elif "SATAVG=" in line: S.append(float(line.split("=")[1]))
    Y, S = np.array(Y), np.array(S)
    share = (Y > a.luma) & (S < a.sat)
    # close short gaps, drop short sessions
    idx = np.nonzero(share)[0]
    sessions = []
    if len(idx):
        runs = np.split(idx, np.nonzero(np.diff(idx) > a.gap)[0] + 1)
        for r in runs:
            if r[-1] - r[0] + 1 >= a.min_len:
                sessions.append(dict(start=float(r[0]) + a.offset, end=float(r[-1] + 1) + a.offset))
    for i, s in enumerate(sessions):
        mid = (s["start"] + s["end"]) / 2 - a.offset
        png = os.path.join(a.out, f"session{i}_frame.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(mid), "-i", a.video, "-frames:v", "1", png], check=True)
        s["frame"] = png
        s["grid"] = grid_overlay(png)
    save(a.out, "probe.json", dict(video=a.video, offset=a.offset, info=info,
                                   thresholds=dict(luma=a.luma, sat=a.sat), sessions=sessions))
    print(f"video {info['w']}x{info['h']} @ {info['fps']:.2f} fps, {fmt(info['duration'])}")
    print("per-minute median luma / saturation:")
    for m in range(0, len(Y) // 60 + 1):
        y, s_ = Y[m * 60:(m + 1) * 60], S[m * 60:(m + 1) * 60]
        if len(y): print(f"  {m + a.offset / 60:5.0f}'  Y {np.median(y):5.0f}  S {np.median(s_):5.1f}")
    print("sharing sessions:")
    for i, s in enumerate(sessions):
        print(f"  [{i}] {fmt(s['start'])} - {fmt(s['end'])}  frame: {s['frame']}  with grid: {s['grid']}")
    if not sessions: print("  none found: look at the per-minute table and adjust --luma/--sat")

def grid_overlay(png):
    """Copy of the frame with a labelled 100-px grid, for reading off the crop coordinates."""
    import cv2
    img = cv2.imread(png); H, W = img.shape[:2]
    for x in range(0, W, 100):
        cv2.line(img, (x, 0), (x, H), (0, 0, 255) if x % 500 == 0 else (0, 160, 255), 1)
        cv2.putText(img, str(x), (x + 2, 14), cv2.FONT_HERSHEY_SIMPLEX, .4, (0, 0, 255), 1)
    for y in range(0, H, 100):
        cv2.line(img, (0, y), (W, y), (0, 0, 255) if y % 500 == 0 else (0, 160, 255), 1)
        cv2.putText(img, str(y), (2, y - 2), cv2.FONT_HERSHEY_SIMPLEX, .4, (0, 0, 255), 1)
    out = png.replace(".png", "_grid.png"); cv2.imwrite(out, img); return out

def parse_t(x):
    x = str(x).strip()
    if ":" in x:
        parts = [float(p) for p in x.split(":")]; t = 0.0
        for p in parts: t = t * 60 + p
        return t
    return float(x)

def get_session(a, pr):
    """Session from probe.json, or from --session-times (recording times), added to probe.json."""
    if getattr(a, "session_times", None):
        st, en = [parse_t(v) for v in a.session_times.split("-", 1)]
        ses = dict(start=st, end=en, manual=True)
        found = [i for i, s in enumerate(pr["sessions"]) if abs(s["start"] - st) < 1 and abs(s["end"] - en) < 1]
        if found: a.session = found[0]
        else:
            pr["sessions"].append(ses); a.session = len(pr["sessions"]) - 1
            png = os.path.join(a.out, f"session{a.session}_frame.png")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str((st + en) / 2 - pr["offset"]), "-i", a.video,
                            "-frames:v", "1", png], check=True)
            ses["frame"] = png; ses["grid"] = grid_overlay(png)
            save(a.out, "probe.json", pr)
    return pr["sessions"][a.session]

def cmd_frame(a):
    os.makedirs(a.out, exist_ok=True)
    t = parse_t(a.at); png = os.path.join(a.out, f"frame_{fmt(t).replace(':', 'm')}s.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t - a.offset), "-i", a.video, "-frames:v", "1", png], check=True)
    print(png, grid_overlay(png))

def cmd_contact(a):
    import cv2
    os.makedirs(a.out, exist_ok=True)
    info = video_info(a.video); W = 320; Hh = int(round(info["h"] * W / info["w"] / 2) * 2)
    frames = list(frame_reader(a.video, 0, info["duration"], f"fps=1/{a.every},scale={W}:{Hh}", W, Hh, pix="bgr24"))
    tiles = []
    for n, fr in enumerate(frames):
        fr = fr.copy(); t = n * a.every + a.offset
        cv2.rectangle(fr, (0, 0), (62, 16), (0, 0, 0), -1)
        cv2.putText(fr, fmt(t), (3, 12), cv2.FONT_HERSHEY_SIMPLEX, .42, (255, 255, 255), 1)
        tiles.append(fr)
    per = a.cols * a.rows; sheets = []
    for k in range(0, len(tiles), per):
        chunk = tiles[k:k + per]
        while len(chunk) % a.cols: chunk.append(np.full_like(tiles[0], 255))
        rowsimg = [np.hstack(chunk[r * a.cols:(r + 1) * a.cols]) for r in range(len(chunk) // a.cols)]
        path = os.path.join(a.out, f"contact_{k // per + 1:02d}.png"); cv2.imwrite(path, np.vstack(rowsimg)); sheets.append(path)
    print(f"{len(tiles)} frames every {a.every} s on {len(sheets)} sheet(s):"); [print(" ", p) for p in sheets]

def cmd_slides(a):
    """Still periods -> states; each change classified as new slide / partial (build, annotation) / revisit."""
    import cv2
    os.makedirs(a.out, exist_ok=True)
    pr = load(a.out, "probe.json"); info = pr["info"]; off = pr["offset"]
    ses = get_session(a, pr)
    T0 = ses["start"] + a.margin - off; T1 = ses["end"] - a.margin - off
    x0, y0, x1, y1 = [int(v) for v in a.crop.split(",")]
    w, h = x1 - x0, y1 - y0
    sw = 320; shh = max(2, int(round(h * sw / w / 2) * 2))
    fps = a.fps or info["fps"]
    tag = f"s{a.session}"; sd = os.path.join(a.out, tag); os.makedirs(os.path.join(sd, "states"), exist_ok=True)
    vf = f"fps={fps},crop={w}:{h}:{x0}:{y0},scale={sw}:{shh},gblur=sigma=1"
    # still runs: frames that differ from the first frame of the run in fewer than --quiet of the
    # pixels (at 320 px wide, blurred; a pixel counts if it changed by more than 20 grey levels).
    # Comparing with the run's first frame, not the previous one, also catches slow changes.
    runs, anchor, start, n = [], None, 0, 0
    minlen = max(2, int(round(a.dwell * fps)))
    for fr in frame_reader(a.video, T0, T1 - T0, vf, sw, shh):
        f = fr.astype(np.int16)
        if anchor is None: anchor, start = f, n
        elif np.mean(np.abs(f - anchor) > 20) >= a.quiet:
            if n - start >= minlen: runs.append([start, n - 1])
            anchor, start = f, n
        n += 1
    if anchor is not None and n - start >= minlen: runs.append([start, n - 1])
    # unsettled stretches: long periods with no still run (video, animation, live demo, scrolling)
    unsettled, prev_end = [], 0
    for r in runs + [[n, n]]:
        if (r[0] - prev_end) / fps > a.dynamic:
            unsettled.append([T0 + prev_end / fps + off, T0 + r[0] / fps + off])
        prev_end = r[1] + 1
    # one frame from the middle of each unsettled stretch, so that it can be looked at
    for u, (ua, ub) in enumerate(unsettled):
        png = os.path.join(sd, f"unsettled_{u:02d}_{fmt(ua).replace(':', 'm')}s.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str((ua + ub) / 2 - off), "-i", a.video,
                        "-frames:v", "1", "-vf", f"crop={w}:{h}:{x0}:{y0}", png], check=True)
    # full-resolution image (to disk) and a 640-px edge map (strokes) of every still run
    tmp = os.path.join(sd, "runs"); os.makedirs(tmp, exist_ok=True)
    want = {(r[0] + r[1]) // 2: k for k, r in enumerate(runs)}
    edges = {}
    vf = f"fps={fps},crop={w}:{h}:{x0}:{y0}"
    ew = 640; eh = max(2, int(round(h * ew / w)))
    for m_, fr in enumerate(frame_reader(a.video, T0, T1 - T0, vf, w, h, pix="bgr24")):
        if m_ in want:
            k = want.pop(m_); cv2.imwrite(os.path.join(tmp, f"r{k:05d}.png"), fr)
            g = cv2.resize(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY), (ew, eh), interpolation=cv2.INTER_AREA)
            edges[k] = cv2.Canny(cv2.GaussianBlur(g, (3, 3), 0), 50, 150) > 0
            if not want: break
    ker = np.ones((5, 5), np.uint8)
    dil = {k: cv2.dilate(e.astype(np.uint8), ker) > 0 for k, e in edges.items()}
    def lost(k1, k2):       # fraction of k1's strokes (edges) that are gone in k2
        e = edges[k1]; return float((e & ~dil[k2]).sum() / max(1, e.sum()))
    # merge consecutive runs with the same strokes (a moving pointer, a tooltip or a flicker split them)
    merged = []             # [first_frame, last_frame, run index used as representative]
    for k, r in enumerate(runs):
        if merged and max(lost(merged[-1][2], k), lost(k, merged[-1][2])) < a.same:
            merged[-1][1] = r[1]; continue
        merged.append([r[0], r[1], k])
    # classify transitions. A build (bullet appearing), an annotation or a pointer ADDS strokes and
    # keeps the old ones; a new slide REMOVES most of the previous strokes (a shared template -
    # title bar, footer, logo - keeps only a few).
    states, slides = [], []
    for si, r in enumerate(merged):
        kind, sid, removed, added = "new", None, 1.0, 1.0
        if states:
            kp, kc = merged[si - 1][2], r[2]
            removed, added = lost(kp, kc), lost(kc, kp)
            if removed < a.removed: kind, sid = "partial", states[-1]["slide"]
        if kind == "new":
            best = None              # a return to an earlier state?
            for st in states:
                q = st["run"]; sc = max(lost(q, r[2]), lost(r[2], q))
                if sc < a.removed and (best is None or sc < best[1]): best = (st["slide"], sc)
            if best: kind, sid = "revisit", best[0]
            else: sid = len(slides) + 1; slides.append(dict(id=sid))
        states.append(dict(i=si, run=r[2], frame=(r[0] + r[1]) // 2, t0=T0 + r[0] / fps + off, t1=T0 + (r[1] + 1) / fps + off,
                           slide=sid, kind=kind, removed_frac=round(removed, 3), added_frac=round(added, 3)))
    count = {}
    for st in states:
        count[st["slide"]] = count.get(st["slide"], 0) + 1; st["step"] = count[st["slide"]]
        st["png"] = os.path.join("states", f"slide{st['slide']:03d}_{count[st['slide']]:02d}_{st['kind']}_{fmt(st['t0']).replace(':', 'm')}s.png")
        os.replace(os.path.join(tmp, f"r{st['run']:05d}.png"), os.path.join(sd, st["png"]))
    import shutil; shutil.rmtree(tmp)
    # final image of each slide = its last non-revisit state
    for sl in slides:
        own = [st for st in states if st["slide"] == sl["id"] and st["kind"] != "revisit"]
        sl["first"] = own[0]["t0"]; sl["final_png"] = own[-1]["png"]; sl["steps"] = len(own)
        sl["seconds_on_screen"] = round(sum(st["t1"] - st["t0"] for st in states if st["slide"] == sl["id"]), 1)
        sl["visits"] = 1 + sum(1 for st in states if st["slide"] == sl["id"] and st["kind"] == "revisit")
    still_time = sum(st["t1"] - st["t0"] for st in states)
    report = dict(session=a.session, crop=[x0, y0, x1, y1], fps=fps, frames=n, still_runs=len(runs),
                  states=len(states), slides=len(slides),
                  partial_changes=sum(st["kind"] == "partial" for st in states),
                  revisits=sum(st["kind"] == "revisit" for st in states),
                  shortest_state_s=round(min((st["t1"] - st["t0"] for st in states), default=0), 1),
                  still_fraction=round(still_time / max(1e-9, (T1 - T0)), 3),
                  unsettled=[[fmt(x), fmt(y)] for x, y in unsettled],
                  thresholds=dict(quiet=a.quiet, dwell=a.dwell, same=a.same, removed=a.removed))
    save(sd, "slides.json", dict(crop=[x0, y0, x1, y1], states=states, slides=slides, unsettled=unsettled))
    save(sd, "report.json", report)
    print(json.dumps(report, indent=1))
    for st in states:
        print(f"  {fmt(st['t0'])}-{fmt(st['t1'])}  slide {st['slide']:3d}  {st['kind']:8s} strokes removed {st['removed_frac']:.2f}  added {st['added_frac']:.2f}")

# ----------------------------------------------------------------------------- track

def cmd_track(a):
    import cv2
    os.makedirs(a.out, exist_ok=True)
    pr = load(a.out, "probe.json"); info = pr["info"]; off = pr["offset"]
    ses = get_session(a, pr)
    T0 = ses["start"] + a.margin - off; T1 = ses["end"] - a.margin - off
    x0, y0, x1, y1 = [int(v) for v in a.crop.split(",")]
    w, h = x1 - x0, y1 - y0
    w2, h2 = w // 2, h // 2
    fps = a.fps or info["fps"]
    tag = f"s{a.session}"
    sd = os.path.join(a.out, tag); os.makedirs(os.path.join(sd, "views"), exist_ok=True)
    # 1. half-resolution phase correlation between consecutive frames
    vf = f"fps={fps},crop={w}:{h}:{x0}:{y0},scale={w2}:{h2}"
    win = cv2.createHanningWindow((w2, h2), cv2.CV_32F)
    rows, prev, k = [], None, 0
    for fr in frame_reader(a.video, T0, T1 - T0, vf, w2, h2):
        f = fr.astype(np.float32)
        if prev is not None:
            mad0 = float(np.mean(np.abs(f - prev)))
            if mad0 < a.quiet:
                rows.append((k, 0.0, mad0, mad0))
            else:
                (dx, dy), r = cv2.phaseCorrelate(prev, f, win)
                s = int(round(dy))
                if abs(s) < h2 - 20:
                    A, B = (prev[:h2 - s], f[s:]) if s >= 0 else (prev[-s:], f[:h2 + s])
                    res = float(np.mean(np.abs(A - B)))
                else:
                    res = 99.0
                rows.append((k, dy, mad0, res))
        prev = f; k += 1
    tr = np.array(rows)  # pair k-1 -> k
    nfr = k
    _, dy, mad0, res = tr.T
    changed = mad0 >= a.quiet
    scroll = changed & (np.abs(dy) > 0.4) & (res < 0.35 * mad0)
    brk = changed & ~scroll & (mad0 > a.break_mad)
    step = np.where(scroll, -np.round(dy) * 2, 0.0)  # full-res px, + = further down the document
    seg = np.concatenate([[0], np.cumsum(brk)])
    pos = np.concatenate([[0.0], np.zeros(len(step))])
    for s_ in np.unique(seg):
        m = np.nonzero(seg == s_)[0]
        pos[m] = np.concatenate([[0.0], np.cumsum(step[m[1:] - 1])]) if len(m) > 1 else 0.0
    # 2. settled views: >= 3 frames with no change, same segment and position
    quiet = np.concatenate([[True], ~changed])           # quiet[j]: frame j same as j-1
    settled = np.zeros(nfr, bool); settled[:-1] = quiet[:-1] & quiet[1:]
    views, j = [], 0
    while j < nfr:
        if not settled[j]: j += 1; continue
        kk = j
        while kk + 1 < nfr and settled[kk + 1] and pos[kk + 1] == pos[j] and seg[kk + 1] == seg[j]: kk += 1
        if kk - j >= 2:
            views.append(dict(frame=(j + kk) // 2, t0=T0 + j / fps + off, t1=T0 + kk / fps + off,
                              tracked=float(pos[j]), seg=int(seg[j])))
        j = kk + 1
    # 3. grab full-resolution colour views in one pass
    want = {v["frame"]: i for i, v in enumerate(views)}
    vf = f"fps={fps},crop={w}:{h}:{x0}:{y0}"
    for n, fr in enumerate(frame_reader(a.video, T0, T1 - T0, vf, w, h, pix="bgr24")):
        if n in want:
            cv2.imwrite(os.path.join(sd, "views", f"v{want.pop(n):04d}.png"), fr)
            if not want: break
    V = lambda i: cv2.imread(os.path.join(sd, "views", f"v{i:04d}.png"))
    G = lambda img: cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    def resid(A, B, d):
        return float(np.mean(np.abs(A[d:] - B[:h - d]))) if d >= 0 else float(np.mean(np.abs(A[:h + d] - B[-d:])))
    # 4. verify each consecutive shift at full resolution (search +-60 px around the tracked value)
    checks = []
    for i in range(len(views) - 1):
        va, vb = views[i], views[i + 1]
        if va["seg"] != vb["seg"]: checks.append(None); continue
        d = int(round(vb["tracked"] - va["tracked"]))
        if abs(d) > h - 150: checks.append(dict(i=i, d=d, best=None)); continue
        A, B = G(V(i)), G(V(i + 1))
        cand = {dd: resid(A, B, dd) for dd in range(d - 60, d + 61) if abs(dd) < h - 100}
        best = min(cand, key=cand.get)
        checks.append(dict(i=i, d=d, best=best, res=cand[best], r0=resid(A, B, 0)))
    # 5. stitch: the largest segment first, then place the others by matching
    H = int(abs(pos).max() * 2 + 6 * h + 10000); OFF = H // 2
    canvas = np.full((H, w, 3), 255, np.uint8); gcan = np.full((H, w), 255, np.uint8); filled = np.zeros(H, bool)
    place, notes = {}, []
    def refine(img, p, rw):
        g = G(img); best = None
        for q in range(max(0, p - rw), min(H - h, p + rw) + 1):
            m = filled[q:q + h]
            if m.sum() < 200: continue
            r = float(np.mean(np.abs(g[m] - gcan[q:q + h][m].astype(np.float32))))
            if best is None or r < best[1]: best = (q, r)
        return best
    def paste(img, p):
        new = ~filled[p:p + h]; canvas[p:p + h][new] = img[new]
        gcan[p:p + h][new] = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)[new]; filled[p:p + h] = True
    segs = {}
    for i, v in enumerate(views): segs.setdefault(v["seg"], []).append(i)
    main = max(segs, key=lambda s_: len(segs[s_]))
    for n_, i in enumerate(segs[main]):
        img = V(i)
        if n_ == 0: p = OFF
        else:
            prv = segs[main][n_ - 1]; c = checks[prv] if prv < len(checks) else None
            d = c["best"] if (c and c.get("best") is not None and prv + 1 == i) else int(round(views[i]["tracked"] - views[prv]["tracked"]))
            p = place[prv] + d
            b = refine(img, p, 60)
            if b and b[0] != p: notes.append(f"view {i}: placement refined by {b[0] - p:+d} px (residual {b[1]:.2f})")
            if b: p = b[0]
        place[i] = p; paste(img, p)
    top = int(np.nonzero(filled)[0].min()); bot = int(np.nonzero(filled)[0].max()) + 1
    strip_g = gcan[top:bot].astype(np.float32); small = cv2.resize(strip_g, None, fx=.25, fy=.25)
    unplaced = []
    for s_ in segs:
        if s_ == main: continue
        for i in segs[s_]:
            g = cv2.resize(G(V(i)), None, fx=.25, fy=.25)
            if g.shape[0] > small.shape[0]: unplaced.append(i); continue
            r = cv2.matchTemplate(small, g, cv2.TM_SQDIFF_NORMED); mn, _, loc, _ = cv2.minMaxLoc(r)
            b = refine(V(i), top + loc[1] * 4, 8)
            if b and b[1] < a.match_res: place[i] = b[0]
            else: unplaced.append(i)
    if unplaced:
        notes.append(f"{len(unplaced)} views did not match the document (overlays, dialogs or another "
                     f"document): {[(i, fmt(views[i]['t0'])) for i in unplaced]}")
    canvas = canvas[top:bot]; cv2.imwrite(os.path.join(sd, "document.png"), canvas)
    for i in place: views[i]["y"] = int(place[i] - top)
    # 6. page separators: thin uniform grey bands across the page column
    gimg = G(canvas); rm, rs = gimg.mean(1), gimg.std(1)
    sep = (rs < 3) & (rm < 250) & (rm > 150)
    ix = np.nonzero(sep)[0]; bands = []
    if len(ix):
        for b in np.split(ix, np.nonzero(np.diff(ix) > 5)[0] + 1):
            if len(b) > 3: bands.append(float(b.mean()))
    pages = None
    if len(bands) >= 2:
        dif = np.diff(bands); pitch = float(np.median(dif))
        # bands at a multiple of the pitch from the first one (allow skipped bands)
        k_ = np.round((np.array(bands) - bands[0]) / pitch)
        fit = np.polyfit(k_, bands, 1); pitch, b0 = float(fit[0]), float(fit[1])
        spread = float(np.max(np.abs(np.array(bands) - (b0 + k_ * pitch))))
        origin = b0 - np.ceil(b0 / pitch) * pitch          # top of the first (possibly partial) page
        pages = dict(pitch=pitch, origin=float(origin), n_separators=len(bands), max_deviation_px=spread,
                     first_page=a.first_page)
        pdir = os.path.join(sd, "pages"); os.makedirs(pdir, exist_ok=True)
        starts = [origin + n * pitch for n in range(int((canvas.shape[0] - origin) / pitch) + 1)]
        for n, s0 in enumerate(starts):
            s0i, s1i = max(0, int(s0)), min(canvas.shape[0], int(s0 + pitch))
            if s1i - s0i > 50:
                part = "_partial" if s1i - s0i < 0.9 * pitch else ""
                cv2.imwrite(os.path.join(pdir, f"p{a.first_page + n:02d}{part}.png"), canvas[s0i:s1i])
        pages["top_page_partial"] = bool(min(canvas.shape[0], origin + pitch) - max(0, origin) < 0.9 * pitch)
    cov = np.zeros(canvas.shape[0], bool)
    for v in views:
        if "y" in v: cov[max(0, v["y"]):v["y"] + h] = True
    v_ok = [c for c in checks if c and c.get("best") is not None]
    report = dict(session=a.session, crop=[x0, y0, x1, y1], fps=fps, frames=nfr,
                  scroll_pairs=int(scroll.sum()), segments=len(segs), views=len(views),
                  shifts_checked=len(v_ok),
                  shifts_too_long_to_check=sum(1 for c in checks if c and c.get("best") is None),
                  max_correction_px=max((abs(c["best"] - c["d"]) for c in v_ok), default=0),
                  median_residual=float(np.median([c["res"] for c in v_ok if c["d"] != 0])) if v_ok else None,
                  median_unshifted=float(np.median([c["r0"] for c in v_ok if c["d"] != 0])) if v_ok else None,
                  max_residual=max((c["res"] for c in v_ok), default=None),
                  document_px=list(canvas.shape[:2]), coverage=float(cov.mean()),
                  pages=pages, notes=notes)
    save(sd, "views.json", dict(crop=[x0, y0, x1, y1], view_h=h, views=views, pages=pages))
    save(sd, "report.json", report)
    print(json.dumps(report, indent=1))

# ----------------------------------------------------------------------------- align

VTT_RE = re.compile(r"(\d+):(\d+):([\d.]+) --> (\d+):(\d+):([\d.]+)\s*\n(.*)", re.S)

def parse_vtt(path):
    cues = []
    for block in open(path, encoding="utf-8").read().replace("\r", "").split("\n\n"):
        m = VTT_RE.search(block)
        if not m: continue
        s = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]); e = int(m[4]) * 3600 + int(m[5]) * 60 + float(m[6])
        txt = " ".join(m[7].strip().split("\n")); sp, sepr, tx = txt.partition(": ")
        if not sepr: sp, tx = "?", txt
        cues.append(dict(s=s, e=e, sp=sp.strip(), tx=tx.strip()))
    return cues

def cmd_align(a):
    cues = parse_vtt(a.vtt)
    pr = load(a.out, "probe.json")
    sess = []
    for i, s in enumerate(pr["sessions"]):
        for nm in ("views.json", "slides.json"):
            p = os.path.join(a.out, f"s{i}", nm)
            if os.path.exists(p): sess.append((s, load(os.path.join(a.out, f"s{i}"), nm)))
    def visible(t):
        for s, vj in sess:
            if not (s["start"] <= t <= s["end"]): continue
            if "states" in vj:                      # slides
                sts = vj["states"]; T = [x["t0"] for x in sts]
                j = bisect.bisect_right(T, t) - 1
                if j < 0: return dict(session=pr["sessions"].index(s), slide=None)
                x = sts[j]
                return dict(session=pr["sessions"].index(s), slide=x["slide"], step=x["step"], kind=x["kind"],
                            image=x["png"], moving=t > x["t1"])
            vs = vj["views"]; T = [v["t0"] for v in vs]
            j = bisect.bisect_right(T, t) - 1
            if j < 0 or "y" not in vs[j]: return dict(session=pr["sessions"].index(s), y=None)
            y = vs[j]["y"]; pg = vj.get("pages")
            out = dict(session=pr["sessions"].index(s), y=y, y_end=y + vj["view_h"])
            if pg:
                f = lambda yy: int(np.floor((yy - pg["origin"]) / pg["pitch"])) + pg["first_page"]
                out["pages"] = [f(y), f(y + vj["view_h"] - 1)]
            return out
        return None
    speakers = sorted({c["sp"] for c in cues})
    abbr = {sp: (a.abbrev.get(sp) if a.abbrev else None) or sp for sp in speakers}
    for c in cues: c["screen"] = visible(c["s"])
    save(a.out, "cues.json", cues)
    turns = []
    for c in cues:
        if turns and turns[-1]["sp"] == c["sp"] and c["s"] - turns[-1]["e"] < 4:
            turns[-1]["tx"] += " " + c["tx"]; turns[-1]["e"] = c["e"]
        else: turns.append(dict(s=c["s"], e=c["e"], sp=c["sp"], tx=c["tx"]))
    with open(os.path.join(a.out, "turns.txt"), "w") as f:
        for t in turns: f.write(f"[{fmt(t['s'])}] {abbr[t['sp']]}: {t['tx']}\n")
    with open(os.path.join(a.out, "aligned.txt"), "w") as f:
        last = object(); buf = []
        def flush():
            if buf: f.write(buf[0] + " " + " / ".join(buf[1:]) + "\n")
        for c in cues:
            v = c["screen"]
            if v is None: key = "-"
            elif "slide" in v:
                if v["slide"] is None: key = "?"
                else:
                    key = f"slide {v['slide']}" + (" (return)" if v["kind"] == "revisit" else
                                                  f" step {v['step']}" if v["kind"] == "partial" else "")
                    if v.get("moving"): key += ", then no still image"
            elif v.get("y") is None: key = "?"
            else: key = (f"p{v['pages'][0]}" + (f"-{v['pages'][1]}" if v["pages"][1] != v["pages"][0] else "")) if "pages" in v else f"y{v['y']}"
            if key != last: flush(); buf = [f"[{fmt(c['s'])} {key}]"]; last = key
            buf.append(f"{abbr[c['sp']]}: {c['tx']}")
        flush()
    print(f"{len(cues)} cues, {len(turns)} turns, speakers: {speakers}")
    print("wrote cues.json, turns.txt (speaker turns), aligned.txt (cues grouped by what was on screen)")

# ----------------------------------------------------------------------------- timeline

def cmd_timeline(a):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    use_pages = False
    pr = load(a.out, "probe.json"); cues = load(a.out, "cues.json")
    COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
    speakers = []
    for c in cues:
        if c["sp"] not in speakers: speakers.append(c["sp"])
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(10, 5.6), sharex=True,
                                  gridspec_kw=dict(height_ratios=[4, 1], hspace=0.08))
    end = max(c["e"] for c in cues) / 60
    ymax = 1
    use_slides = False
    for i, s in enumerate(pr["sessions"]):
        ps = os.path.join(a.out, f"s{i}", "slides.json")
        if os.path.exists(ps):
            use_slides = True
            sj = load(os.path.join(a.out, f"s{i}"), "slides.json"); sts = sj["states"]
            for ua, ub in sj.get("unsettled", []):
                ax.axvspan(ua / 60, ub / 60, color="#d9d9d9", lw=0, hatch="//", fill=False)
            for x in sts:
                c = COLORS[0] if x["kind"] != "revisit" else COLORS[1]
                ax.fill_between([x["t0"] / 60, x["t1"] / 60], x["slide"] - .4, x["slide"] + .4, color=c, lw=0)
                ymax = max(ymax, x["slide"] + 1)
            continue
        p = os.path.join(a.out, f"s{i}", "views.json")
        if not os.path.exists(p): continue
        vj = load(os.path.join(a.out, f"s{i}"), "views.json"); pg = vj.get("pages"); h = vj["view_h"]
        use_pages = use_pages or bool(pg)
        conv = (lambda y, pg=pg: (y - pg["origin"]) / pg["pitch"] + pg["first_page"]) if pg else (lambda y, h=h: y / h)
        vs = vj["views"]
        for j, v in enumerate(vs):
            if "y" not in v: continue
            t1 = vs[j + 1]["t0"] if j + 1 < len(vs) else s["end"]
            ax.fill_between([v["t0"] / 60, t1 / 60], conv(v["y"]), conv(v["y"] + h), color=COLORS[0], lw=0, alpha=.85)
            ymax = max(ymax, conv(v["y"] + h))
    last = 0
    for s in pr["sessions"]:
        if s["start"] > last + 5:
            ax.axvspan(last / 60, s["start"] / 60, color="#efefef", lw=0)
        last = s["end"]
    if end * 60 > last + 5: ax.axvspan(last / 60, end, color="#efefef", lw=0)
    if use_slides:
        ax.set_ylim(ymax - .5, .5); ax.set_ylabel("slide on screen\n(orange = return, hatched = no still image)")
        if ymax < 40: ax.set_yticks(range(1, int(ymax)))
    else:
        ax.set_ylim(int(ymax) + 1, 1 if use_pages else 0)
        if use_pages: ax.set_yticks(range(1, int(ymax) + 1))
        ax.set_ylabel("page on screen" if use_pages else "screens down the document")
    ax.grid(axis="y", color="#e6e6e6", lw=.6); ax.set_axisbelow(True)
    for row, sp in enumerate(reversed(speakers)):
        SPK = [COLORS[6], COLORS[5], COLORS[7], COLORS[3], COLORS[4], COLORS[2]]
        col = SPK[(len(speakers) - 1 - row) % len(SPK)]
        for c in cues:
            if c["sp"] == sp: ax2.broken_barh([(c["s"] / 60, (c["e"] - c["s"]) / 60)], (row - .35, .7), color=col, lw=0)
    ax2.set_yticks(range(len(speakers))); ax2.set_yticklabels(list(reversed(speakers)))
    ax2.set_xlabel("recording time (minutes)"); ax2.set_xlim(0, end)
    for x in (ax, ax2):
        for s_ in ("top", "right"): x.spines[s_].set_visible(False)
    ax.set_title(a.title, loc="left", fontsize=11)
    path = os.path.join(a.out, "timeline.png"); fig.savefig(path, dpi=160, bbox_inches="tight")
    print("wrote", path, "(grey = no screen sharing; add annotations by editing this function if wanted)")

# ----------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="screen_doc_out")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe"); p.add_argument("video")
    p.add_argument("--offset", type=float, default=0.0)
    p.add_argument("--luma", type=float, default=180, help="min mean luma of a shared document (0-255)")
    p.add_argument("--sat", type=float, default=4, help="max mean saturation of a shared document")
    p.add_argument("--gap", type=int, default=5, help="merge sharing runs separated by <= this many s")
    p.add_argument("--min-len", type=int, default=20, help="drop sessions shorter than this (s)")
    p = sub.add_parser("contact"); p.add_argument("video")
    p.add_argument("--every", type=float, default=30, help="seconds between frames")
    p.add_argument("--cols", type=int, default=6); p.add_argument("--rows", type=int, default=8)
    p.add_argument("--offset", type=float, default=0.0)
    p = sub.add_parser("frame"); p.add_argument("video"); p.add_argument("--at", required=True, help="recording time, s or m:ss")
    p.add_argument("--offset", type=float, default=0.0)
    p = sub.add_parser("slides"); p.add_argument("video")
    p.add_argument("--session", type=int, default=0)
    p.add_argument("--session-times", default=None, help="START-END recording times (s or m:ss) instead of a probed session")
    p.add_argument("--crop", required=True, help="X0,Y0,X1,Y1 of the slide area; exclude thumbnails, toolbars, the pointer area if possible")
    p.add_argument("--fps", type=float, default=None)
    p.add_argument("--margin", type=float, default=1.0)
    p.add_argument("--quiet", type=float, default=0.0005, help="fraction of changed pixels (320 px wide) below which a frame still belongs to the current still run")
    p.add_argument("--dwell", type=float, default=1.5, help="a state must be still at least this many seconds")
    p.add_argument("--same", type=float, default=0.02, help="fraction of strokes that may differ between two consecutive still runs that are merged as one state (pointer, tooltip)")
    p.add_argument("--removed", type=float, default=0.15, help="fraction of the previous state's strokes (edges) that may disappear in a build; above it the change is a new slide")
    p.add_argument("--dynamic", type=float, default=20, help="report stretches longer than this (s) with no still state")
    p = sub.add_parser("track"); p.add_argument("video")
    p.add_argument("--session", type=int, default=0)
    p.add_argument("--session-times", default=None, help="START-END recording times (s or m:ss) instead of a probed session")
    p.add_argument("--crop", required=True, help="X0,Y0,X1,Y1 of the document column, full-res pixels; "
                   "exclude toolbars, floating overlays and video thumbnails")
    p.add_argument("--fps", type=float, default=None, help="analysis frame rate (default: the video's)")
    p.add_argument("--margin", type=float, default=1.0, help="seconds trimmed at each end of the session")
    p.add_argument("--quiet", type=float, default=0.3, help="half-res mean abs diff below which a frame pair is 'no change'")
    p.add_argument("--break-mad", type=float, default=3.0, help="non-scroll change above this starts a new segment")
    p.add_argument("--match-res", type=float, default=4.0, help="max residual for placing another segment's view")
    p.add_argument("--first-page", type=int, default=1, help="printed number of the topmost page in the stitched image, even if only its bottom "
                   "was shown (then its image is *_partial.png and has no header: read the next image's number and subtract one)")
    p = sub.add_parser("align"); p.add_argument("vtt")
    p.add_argument("--abbrev", type=json.loads, default=None, help='JSON map, e.g. \'{"Dalia Cervantes":"D"}\'')
    p = sub.add_parser("timeline"); p.add_argument("--title", default="Which part of the document was on screen, and who was speaking")
    a = ap.parse_args()
    dict(contact=cmd_contact, frame=cmd_frame, probe=cmd_probe, track=cmd_track, slides=cmd_slides,
         align=cmd_align, timeline=cmd_timeline)[a.cmd](a)

if __name__ == "__main__":
    main()
