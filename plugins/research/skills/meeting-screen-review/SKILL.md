---
name: meeting-screen-review
description: Review a recorded meeting (Zoom or similar) from its video and transcript: recover the scrolled document or the slides shown on the shared screen, align them with who said what, check the math, and write the review as GitHub markdown and PDF. Use when the user has a meeting or seminar recording (MP4) and/or its transcript (.vtt) and wants a summary or review of what was said and shown, wants still images of a shared document or slides, or asks which page or slide was on screen when something was said (e.g. the Oziewicz seminar, WPMW meetings). Covers shrinking and splitting the video, choosing the crop, verifying the scroll tracking, slide builds and returns, transcript alignment, review conventions and limits.
---

# Meeting review from recording + transcript + shared screen

Use this when the user has a meeting recording (MP4) and its transcript (VTT) and wants a
summary or detailed review that covers both what was said and what was shown. Typical
cases: a seminar where someone scrolls through a paper (Zbigniew Oziewicz Seminar on
Fundamental Problems in Physics; WPMW project meetings), or a talk given with slides.

`scripts/screen_doc.py` has two modes for the shared screen:

- **Scrolled document** (`track`). Don't look for "changes" in the video, measure how far
  the page moved. Scene-change scores fail here: slow scrolling gives tiny frame
  differences, and in a combined layout the largest changes are speaker cuts. The script
  tracks the vertical shift between frames (phase correlation), checks every shift at full
  resolution, stitches the settled views into one image of the document and cuts it into
  pages.
- **Slides** (`slides`). A slide stays still while it is discussed. The script finds the
  still periods and classifies each change by its **strokes** (edges): a build (bullet
  appearing), an annotation or a pointer adds strokes and keeps the old ones; a new slide
  removes most of them (a shared template keeps only a few); a return to an earlier slide
  matches that slide's strokes. Stretches with no still image (embedded video, live demo,
  scrolling) are reported, with a frame from each.

In both modes the transcript is then aligned: each cue is placed next to the page range or
slide (and build step) on screen when it was spoken.

**Setup.** Paths below are relative to this skill's base directory (`scripts/screen_doc.py`
is `<skill dir>/scripts/screen_doc.py`). The script needs ffmpeg/ffprobe, NumPy, OpenCV and,
for the figure, matplotlib. Check and install in one go:

```bash
which ffmpeg ffprobe; python3 -c "import numpy, cv2, matplotlib" 2>/dev/null || \
  pip install --break-system-packages numpy opencv-python-headless matplotlib
```

**After changing the script,** run `python3 scripts/selftest_slides.py` (about a minute):
it builds the synthetic slide recording described below, runs `probe` and `slides` on it
and compares every state with the known answer. Scroll mode has no synthetic test; rerun it
on a real recording and compare with an earlier `report.json`.

Tests: scroll mode on the 9 December 2026 seminar (66 min, a 15-page arXiv paper): 256
settled views, 237 of 248 shifts verified to within 6 px, 96.5 % of the document recovered,
page breaks at a constant pitch to within 2.4 px; a 4-minute part with `--offset` gave the
same page assignments. Slides mode on a synthetic recording with known answers (9 slides,
a three-step build, an annotation, a moving pointer, a 2-second slide, a return to an earlier
slide, an embedded moving picture, speaker thumbnails, compression): all 12 still states
found with the right boundaries and labels, and the 25-second embedded video reported as a
stretch with no still image.

## Steps

Set up a task list: these steps take 10–20 minutes of tool time.

### 1. Get the files

- **Transcript:** the Zoom `.vtt` (cloud recordings: "Audio transcript"). Its times are
  recording times, the same as the video's. If the Zoom connector is available,
  `get_recording_resource` with `types=transcript` gives the same content.
- **Video:** the user downloads it from the Zoom portal. If the recording was made with
  "Record active speaker, gallery view and shared screen separately", the **shared-screen**
  file is best (no speaker thumbnails in the frame), but the combined file works too.
- **For slides, ask for the deck.** If the presenter's PDF or PPTX can be had, it is the
  best source for the content; the recording then supplies only the timing (which slide
  when, and what was said over it). The extracted slide images are still needed to match
  the deck pages to the times.
- **Shrink the video before transfer.** The desktop bridge stages at most ~400 MB per file.
  Five frames per second is enough for both modes:
  ```bash
  ffmpeg -i meeting.mp4 -vf fps=5 -c:v libx264 -crf 20 -preset veryfast -an meeting_5fps.mp4
  ```
  If it is still over 400 MB, cut it into parts **while re-encoding** (`-ss START` before
  `-i`, `-t LENGTH`, same encoder options) so each part starts exactly at START; never with
  `-c copy`, which snaps to a keyframe and makes the offset wrong. Process each part with
  `--offset START`.
- **Access:** on the user's computer, call `device_request_folder_access` for the folder
  (usually `~/Downloads`), then `device_stage_files` for the two files. They appear under
  `/mnt/user-data/uploads/<folder>/`.
- If the user says to use **only these files**, do not fetch the shared document from the
  web even if you recognise it. You may name it (the file name is often in the viewer's
  title bar).

### 2. Look at the recording, find the sharing sessions, choose mode and crop

```bash
python3 scripts/screen_doc.py --out OUT contact VIDEO --every 30
python3 scripts/screen_doc.py --out OUT probe VIDEO [--offset S]
```

The **contact sheet** (`OUT/contact_NN.png`, one frame every 30 s with its time) shows the
layout, when sharing starts and stops, and whether the presenter **scrolls a document** or
**shows slides**. Mixed meetings are common (slides, then a paper): treat each session in
its own mode.

`probe` prints a per-minute table of median brightness (Y) and saturation (S) and the
sessions it found: a light document gives Y ≈ 200 and S ≈ 1.5, cameras give Y ≈ 100 and
S ≈ 5–20. Dark or colourful slides defeat this test. Then read the session times off the
contact sheet and pass them to `track`/`slides` as `--session-times M:SS-M:SS`, and get a
grid frame with `screen_doc.py --out OUT frame VIDEO --at M:SS`.

Open `OUT/session0_frame_grid.png` (labelled 100-px grid) and choose the **crop**: the
document or slide area only. Exclude the Zoom toolbar and "you are sharing" banner that
float over the top, speaker thumbnails, the desktop dock, scrollbars and side buttons, and
the presenter's own notes panel if the presenter view is shared. Test meeting (1920×1080,
PDF viewer, Zoom toolbar overlaid at the top): `330,160,1580,1070`.

### 3a. Scrolled document: track, verify and stitch

```bash
python3 scripts/screen_doc.py --out OUT track VIDEO --session 0 --crop X0,Y0,X1,Y1 [--first-page N]
```

About 3 minutes for 53 minutes at 5 fps on two cores. Read `OUT/s0/report.json` before using
anything:

| Field | Healthy | If not |
|---|---|---|
| `max_residual` (after alignment, grey levels) | ≲ 3 | the crop includes something that changes: a thumbnail, a cursor-heavy area, an overlay; tighten it |
| `max_correction_px` | ≲ 10 | tracking errors: lower `--quiet`, or check the views around the reported shift |
| `median_unshifted` vs `median_residual` | e.g. 22 vs 1 | if close, the crop has too little text to align |
| `pages.max_deviation_px` | ≲ 3 | a spurious "separator" (a horizontal rule); read the pages anyway, numbering may be off |
| `coverage` | > 0.9 | low coverage means fast scrolling past parts: say so in the review |
| `notes`: views that did not match | a few at the start/end | look at them: share dialogs, notifications, or a **different document** (then it needs its own crop/run) |

`shifts_too_long_to_check` are scrolls longer than a screen; their placement is confirmed
indirectly by the constant page pitch.

**Page numbers.** Look at the images in `OUT/s0/pages/`. If sharing began mid-document,
the first image may be `pNN_partial.png`, a sliver of a page with no header. Read the
printed number on the first full page image and rerun with `--first-page` set so that this
image gets that number (the partial page above it gets one less). The stitched document is
`OUT/s0/document.png`.

### 3b. Slides: find the states

```bash
python3 scripts/screen_doc.py --out OUT slides VIDEO --session 0 --crop X0,Y0,X1,Y1
```

It prints one line per state, for example `1:20-1:26  slide 3  partial  strokes removed 0.00
added 0.11`, and saves every state as
`OUT/s0/states/slideNNN_KK_<new|partial|revisit>_<time>.png`. A slide's final form is its
last `new`/`partial` image. Check the result against the contact sheet:

| Symptom | Fix |
|---|---|
| a slide shown briefly is missing | lower `--dwell` (default 1.5 s) |
| a build step is missing (merged into the previous state) | lower `--same` (default 0.02, the fraction of strokes that may differ inside one state) |
| new slides labelled `partial` (heavy shared template, sparse text) | lower `--removed` (default 0.15) |
| builds labelled `new` (a build that also moves or recolours old text) | raise `--removed`; or treat them as new slides in the review |
| many tiny states from a moving pointer, laser dot or blinking cursor | raise `--quiet` (default 0.0005 of the pixels) or `--same` |
| `unsettled` stretches | look at `OUT/s0/unsettled_*.png`: embedded video, live demo, animation, or a scrolled document inside the slide session (run `track` on that stretch with `--session-times`) |

Read **every state image**. For a deck with builds, the final image of each slide is
usually enough, but the step images show what was on screen when each remark was made.

Repeat 3a or 3b for every session.

### 4. Align the transcript

```bash
python3 scripts/screen_doc.py --out OUT align VTT --abbrev '{"Full Name":"X", ...}'
python3 scripts/screen_doc.py --out OUT timeline --title "..."
```

- `turns.txt`: the transcript merged into speaker turns with `[mm:ss]`. **Read all of it.**
- `aligned.txt`: cues grouped by what was on screen: `p6-7` (bottom of page 6, top of page
  7), `slide 3 step 2`, `slide 4 (return)`, `..., then no still image` (an unsettled
  stretch), `-` (no sharing). Use it to place long monologues; a single speaker turn can
  span many minutes and several pages or slides.
- `cues.json`: per-cue `screen` field (session, `y` and page range, or slide, step and image).
- `timeline.png`: page or slide on screen vs time, and who was speaking. Returns to earlier
  slides are orange; stretches with no still image are hatched. Add annotations (who
  raised what) by hand if they help.

### 5. Read the document or slides

Read every page image (`OUT/sN/pages/`) or state image (`OUT/sN/states/`). Note page,
section, equation or slide numbers and what each says, then use `aligned.txt` to give each
part of the talk its pages or slides. If the deck itself is available, match each state to
its page and quote from the deck.

### 6. Check the mathematics

If the material has formulas that were discussed, check them, especially where the meeting
disputed or questioned something. Write a small, self-contained script that prints one line
per check, deliver it with the review, and mark checked statements *[verified]*. Use the
project's tools (Sage, Maple, FriCAS, Lean skills) when they fit. A useful trick for
algebraic papers is a faithful matrix representation: for complex Clifford algebras,
$`\mathbb C_{2n}\cong M_{2^n}(\mathbb C)`$ with the Witt basis as Jordan–Wigner fermion
operators, Hermitian conjugation as the matrix adjoint and $`[x]_0 = \mathrm{tr}\,x/2^n`$.

Also check the meeting's own claims, e.g. a participant's answer to a question. When the
answer was on screen at the time, say so: it is one of the most useful things the
alignment shows.

### 7. Write the review

Use `references/review-template.md`. Conventions:

- **Recording times** throughout (`mm:ss`); the transcript and the video share them.
- **Translate** quotations if the meeting was not in English; keep them short. Fix the
  transcript's garbled technical terms silently but say once that you did (examples seen:
  *esfera de Bell* → Bloch sphere, *base de weit* → Witt basis, *Gilbert* → Hilbert,
  *kiubit/cubet* → qubit, *dehechor* → Deutsch). Mark anything you could not resolve.
- **Keep "what was said" apart from your own notes.** The section-by-section (or
  slide-by-slide) part reports the material and the discussion. Corrections, checks and
  background go in a separate "Reviewer's notes (not raised in the meeting)" section.
  Contradict participants plainly when they are wrong, with the reason.
- **Leave out personal matters:** health, family, why someone was absent, and personal
  small talk. A one-line mention of non-personal context (e.g. a strike delaying the
  semester) is enough.
- **Background:** in the Oziewicz project, relate the content to `billpage/oziewicz`
  (clone it read-only) where it genuinely connects: supplements, glossary, bibliography.
  In WPMW, likewise `billpage/wpmw`. Cite file and section.
- **Action items and next date** at the end, as a table.
- Include `timeline.png` as Figure 1, and a short "How this review was made" section with
  the numbers from `report.json`. Do not include images of the shared document or slides
  themselves unless they are the user's own; restate short formulas instead.

### 8. Render and deliver

Write the review as GitHub markdown and render it with the **github-md-to-pdf** skill (load
it first; it may need `texlive-plain-generic texlive-latex-extra`). Replace characters the
PDF font lacks (e.g. `ℤ₂` → $`\mathbb Z_2`$). Rasterize the PDF pages and look at them.
Deliver the `.pdf`, `.md`, `timeline.png` and the check script with `SendUserFile`. Adding
the review to a repository is a separate step, done only if the user asks (use the
project's patch or branch workflow).

## Limits and what to do instead

- **Scroll mode** assumes vertical scrolling in a fixed window. A zoom change, a switch to
  another window or document, or horizontal panning starts a new segment. Segments that
  match the main one are placed automatically; others are reported in `notes` and need
  their own run and crop.
- **Slides mode** sees only what is drawn. It cannot tell which slide a laser pointer
  pointed at within a slide, and an embedded video gives no still image (reported as
  unsettled). Slides that differ only in a small detail (one number changed) are labelled
  `partial`; that is usually what a reader wants.
- **Presenter view** (notes and the next slide visible) needs a crop around the current
  slide only.
- **Whiteboards and handwriting** behave as one slide with many builds; the final state of
  each "slide" is the board before it was cleared.
- **Avoid scene-change detection with a minimum time between slides**: presenters often
  change slides within seconds, and a minimum gap keeps the first, least complete frame of
  each burst of builds.
- The Zoom connector cannot capture frames; it can only start and stop cloud recording and
  fetch transcripts, summaries and playback links.
