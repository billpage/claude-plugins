---
name: "pptx-voiceover"
description: "Narrate a slide deck from its speaker notes with text-to-speech: a self-contained web page (slides, audio player, transcript) by default, optionally a PowerPoint with click-to-play audio."
---

# Deck voice-over

`voiceover` reads a deck's speaker notes, makes one MP3 per slide, and writes:

- **by default, one HTML page** with the MP3s embedded: the slide, an audio
  player (play/pause, scrub bar, back/forward 10 s, speed), the transcript (the
  notes as written, symbols intact) beside the slide behind a draggable divider,
  continuous play, and a Save button. It plays online and also offline when
  downloaded, in any browser on any system;
- **with `--pptx`, a PowerPoint** copy with a small round play icon and a
  "▶ Narration" label in the bottom-right corner of each narrated slide. In
  Slide Show the viewer clicks the icon or the label to play and again to pause.
  Nothing auto-plays, because auto-play surprises presenters and fights with
  their own talking;
- `audio/slide_NN.mp3` (NN = slide position) and `<name>_spoken.txt`, the exact
  text sent to the voice. Every clip made is also kept in `audio/clips/` under a
  hash of its text and settings, so inserting or moving a slide remakes only
  that slide.

Prefer the web page when the deck is going to someone else: LibreOffice cannot
pause or rewind embedded audio in Slide Show and plays it unreliably, Keynote
ignores it, and PowerPoint for the web is the only PowerPoint on Linux.

`voiceover.py` replaced an older PowerPoint-only script, `pptx_voiceover.py`,
which this skill no longer ships; the PowerPoint output is the same code.

## Get the script

It is the `voiceover` command of the package
[billpage/narrate](https://github.com/billpage/narrate) (MIT). Install a tag,
never `main`, into a virtual environment:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install "narrate[pptx] @ git+https://github.com/billpage/narrate@v0.5.0"
voiceover --help
```

`[pptx]` adds python-pptx and lxml (only for `.pptx` in or out); `narrate[piper]`
adds the offline Piper voice. If the install fails, ask the user to attach
`src/narrate/voiceover.py` from a clone of narrate and run it with
`python3 voiceover.py`. Do not rewrite it from memory. `voiceover --help` is the
authoritative list of options, and its epilog explains retries, resuming and
click repairs; this skill covers the options the workflow uses and can lag
behind the script. `INTERFACE.md` in narrate says exactly what a slides page
must contain.

In a repository with a `narration.toml` at its root, use the package's
`narrate` command instead of calling `voiceover` directly:
`narrate render SLIDES.html [voiceover options]` applies the project's voice
settings and merges pronunciations from three layers (narrate's common terms <
the project's terms < the talk's `pronunciations.json`), and
`narrate publish PAGE` pushes a checked page to the output branch and, where
the project has a hash gate, writes the page's SHA-256 line for a pull request
(`narrate --help`). A talk written as `slides.html` with TeX formulas and
`notes/slide_NN.md` is built into its slides page with `narrate build-deck`
(MathJax from the project's `node_modules`; see narrate's `INTERFACE.md`). Until wpmw switches to the package, wpmw's
`src/narration/narrate.sh` and `publish_narrated.sh` still run its own frozen
copy of `voiceover.py`.

## Sources

- **A `.pptx`**: notes from each slide's own notes text (not the slide master or
  notes master); slide pictures rendered with LibreOffice (`soffice`) and
  `pdftoppm` (poppler-utils).
- **A slides page** of the form the WPMW deck pages use. The rules are in
  [`INTERFACE.md`](https://github.com/billpage/narrate/blob/v0.5.0/INTERFACE.md)
  in narrate; in short: a `<head>` (copied into the narrated page);
  `<div id="stage">` holding one element per slide whose class list contains
  `slide` (`<section class="slide">` or `<section class="slide title">`); a
  `<div id="notes">` after the stage; and a script with `const NOTES = [...];`
  followed by a line break, one string per slide. The script stops with an
  error when any of these is missing. The page's own slides are reused, so text
  stays sharp. A page that is already narrated is refused; give it the plain
  slides page.

Confirm the deck has speaker notes first. Slides without notes get no audio; if
none have notes there is nothing to narrate, so offer to write notes.

## Choose the voice by where the code runs

| `--tts` | Quality | Needs | Use when |
|---|---|---|---|
| `edge` (default) | natural neural voice | edge-tts (installed with narrate), internet to Microsoft's speech service, no API key | the user's own machine |
| `piper` | offline neural, steadier than `edge`, a little less natural | `narrate[piper]` (piper-tts); a voice of about 60 MB is downloaded on first use (may be blocked in the sandbox) | Edge stalls or refuses; use it for a whole deck, since its voice differs from Edge's |
| `flite` | robotic, offline | `flite`, `ffmpeg` | no internet and a robotic voice is acceptable |
| `silent` | none | `ffmpeg` | checking layout, embedding and click targets |

Claude's sandbox normally cannot reach the edge-tts service (outbound traffic is
restricted; certificate errors from the proxy are a sign of this). Do not work
around that: build and test here with `--tts silent` (or `flite`), then give the
user the exact command to run locally with `edge`. On Linux Mint, Debian or
Ubuntu a plain `pip install` fails with "externally-managed-environment" (PEP
668), so use a virtual environment:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install "narrate[pptx] @ git+https://github.com/billpage/narrate@v0.5.0"
```

## Workflow

1. **Preview the spoken text** (seconds, no audio):
   `voiceover deck.html --pronunciations terms.json --preview`.
   It prints the word count and minutes (about 150 words a minute) and flags
   characters the voice will stumble on (`NOT SPOKEN WELL` in `<name>_spoken.txt`).
   Long notes are fine for an expert audience; tell the user the running time.
2. **Render**: `PYTHONUNBUFFERED=1 voiceover deck.html --pronunciations terms.json --reencode 32`.
   In the sandbox run with a timeout and unbuffered output so failures are
   visible, and read the per-slide status lines. `--reencode 32` (ffmpeg, mono)
   keeps an hour of speech near 20 MB of page, under common email limits; `24`
   is smaller still.
3. **Listen and fix**: add pronunciations and render again. A slide whose text,
   voice and rate are unchanged keeps its clip (`audio/slide_NN.txt` records what
   it was made from), so a re-run after a failure or a pronunciation fix
   synthesises only the affected slides. After changes to the slides only,
   `--reuse-audio` rebuilds without synthesising. `--resynth 14` (or `5,14`; with
   no number, every slide) makes the listed slides again even if unchanged.
4. **Optional PowerPoint**: `--pptx exported.pptx` (with a page source; same
   slide count) or `--pptx` alone with a `.pptx` source.
5. **Check** the result: open the page in a browser (in the sandbox, headless
   Chromium/Playwright) and step through a few slides; for the PowerPoint,
   render it with LibreOffice and look for the icon and label (LibreOffice draws
   its own speaker glyph and may not play the audio, which is expected). Deliver
   the page, and the `.pptx` if made.

Options: `--tts {edge,flite,piper,silent}`, `-d/--outdir` (default
`./<name>_narration/`), `--name`, `--reencode KBPS`, `--voice`
(edge: `en-US-AndrewNeural` default, `en-US-GuyNeural`,
`en-US-ChristopherNeural`, `en-US-JennyNeural`, `en-GB-RyanNeural`;
`edge-tts --list-voices`), `--rate "+8%"` or `"-5%"` (edge only), `--link`
(page refers to `audio/slide_NN.mp3` instead of embedding), `--no-html`,
`--label "Listen"` or `--label ""` (PowerPoint label), `--label-color`
(dark such as `1F2937` on light slides; the default grey suits dark ones).

## When Edge misbehaves, and clicks

The Edge voice is asked for at most about 1200 characters at a time (`--max-chars`).

- **Stalls and refusals.** A request that stalls is abandoned after `--timeout`
  seconds (default 60) and retried three times, 5, 20 and 60 s apart. If even the
  first slide fails, Edge is refusing this machine and the run stops after two
  slides. Exit status 3 means some slides have no audio; re-running keeps the
  finished ones. `--pause SECONDS` is the wait between requests (script default 1;
  a longer pause, such as 5, can avoid refusals at the cost of speed; WPMW's
  `narrate.sh` uses 30). `--tts piper` is the fallback.
- **Clicks.** Pieces are appended to make a slide's clip, and
  `audio/slide_NN_joins.txt` (and the log) lists where they meet, so a click can
  be checked against the joins. If clicks fall on joins, `--resynth N --max-chars 0`
  sends slide N as one request, or `--join fade` decodes the pieces, fades 10 ms
  at each join and encodes once (needs ffmpeg). If they fall elsewhere,
  `--reuse-audio --declick` runs ffmpeg's `adeclick` on the page's copy of each
  clip. Low thumps before words: `--reuse-audio --highpass 80` (60 if the voice
  sounds thin, 100 if thumps remain). The clips in `audio/` are never modified by
  `--declick` or `--highpass`. These effects are as measured in WPMW's
  `src/narration/README.md`; they cannot be checked in the sandbox, which has no
  Edge voice.

## What the script does to the text, and pronunciations

TTS engines mangle symbols, so notes are cleaned first: the user's
pronunciations, then common math signs (√, ∂, ∇, ≈, ±, ×, superscript 2 and 3),
then every Greek letter becomes its English name, combining accents such as hats
are dropped, and typographic quotes and dashes are normalised.

`--pronunciations terms.json` is a JSON object `{"written": "spoken"}`, applied
longest key first. Keys are matched as plain text, anywhere, also inside words.
So:

- notation: map whole tokens, e.g. `"ħ/2": "h-bar over 2"`, `"pᵢ": "p i"`
  (otherwise Unicode normalisation turns `pᵢ` into "pi"),
  `"10⁻⁹": "ten to the minus nine"`, `"−": " minus "` (U+2212 is not built
  in), file paths to plain names, acronyms to spaced letters;
- **words pronounced by context** (wind, live, read, record): never map the bare
  word; copy a short phrase from the notes as the key and respell only the
  offending word, e.g. `"clock winds at": "clock wynds at"`,
  `"the live sea reading": "the lyve sea reading"`. edge-tts does not accept
  phonetic SSML, so respelling is the only lever. To choose among candidate
  spellings by ear, make a page of players with
  `narrate test-pronunciation words.json --slides deck.html`
  (`{"word": ["spelling", ...]}`, `"_reference_voice": "pl-PL-MarekNeural"`
  or a per-word `reference_voice` for a voice of the name's own language): each
  spelling alone and in sentences from the notes, the word as written by the
  reference voice, and "Copy JSON" for the chosen ones;
- run `--preview` after each change and check that nothing is flagged.

Keep fixes in the pronunciation file, not in the notes, so the notes stay
correct for a human presenter and for the transcript. A physics example to copy
and edit (not to load unchanged for other subjects):

```json
{
  "√ρ": "square root rho",
  "ψ̂": "psi hat",
  "φ̂": "phi hat",
  "ψ₀": "psi zero",
  "|ψ|²": "mod psi squared",
  "σ±": "sigma plus minus",
  "σ₊": "sigma plus",
  "σ₋": "sigma minus",
  "ℏ": "h-bar",
  "∂ₓ": "partial x",
  "∂_x": "partial x",
  "∂_t": "partial t",
  "10⁻¹⁴": "ten to the minus fourteen"
}
```

## Publishing a page online

The page is one static file, so any static host serves it. When a repository
keeps rendered binaries off its main branch, put the page on a separate branch
and deploy Pages with an Actions workflow that combines both (GitHub Pages
"Deploy from a branch" serves one branch only, and raw.githubusercontent.com
shows HTML as plain source). GitHub refuses files over 100 MB and warns over
50 MB.

## Known limits (tell the user when relevant)

- PowerPoint output: best in desktop PowerPoint; PowerPoint for the web shows
  media controls; LibreOffice embeds but plays unreliably; Keynote ignores it.
  The embedded structure has been tested (reopened with python-pptx, rendered
  with LibreOffice, slide-to-audio mapping checked on a reordered deck), but
  Claude cannot run PowerPoint: if click-to-play misbehaves, ask which version
  and whether the icon or the label was clicked in Slide Show, rather than
  guessing.
- One clip per slide; no auto-advancing video (the page's continuous play is
  the substitute). No sentence highlighting.
- The PowerPoint icon sits bottom-right (0.25 in margin, relative to slide size)
  and will cover any content placed there.