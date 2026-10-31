#!/usr/bin/env python3
"""
pptx_voiceover.py - add click-to-play voice-over to a PPTX from its speaker notes
=================================================================================

For every slide that has speaker notes:
  1. clean the notes so a TTS engine can speak them (Greek letters, math signs),
  2. synthesise one MP3 per slide,
  3. embed the MP3 in a copy of the deck behind a small round play icon with a
     text label.  Nothing auto-plays: in Slide Show mode, click the icon (or the
     label) to play, click again to pause.

TTS backends (--tts):
  edge    Microsoft Edge neural voices via the `edge-tts` package.
          Best quality, free, no API key, needs internet access.   (default)
  flite   CMU Flite + ffmpeg.  Offline but robotic.
  silent  Silent MP3s whose length matches the text.  For testing the plumbing
          (layout, embedding, click targets) without any speech engine.

Requirements:
  pip install python-pptx lxml            # always
  pip install edge-tts                    # --tts edge
  apt install flite ffmpeg                # --tts flite   (brew install on macOS)
  ffmpeg                                  # --tts silent

Examples:
  python pptx_voiceover.py deck.pptx
  python pptx_voiceover.py deck.pptx -o deck_with_audio.pptx --voice en-GB-RyanNeural --rate "+8%"
  python pptx_voiceover.py deck.pptx --reuse-audio          # re-embed edited MP3s
  python pptx_voiceover.py deck.pptx --pronunciations my_terms.json
"""

import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from lxml import etree

# --------------------------------------------------------------------------
# OOXML constants
# --------------------------------------------------------------------------
NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "p14": "http://schemas.microsoft.com/office/powerpoint/2010/main",
}
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
AUDIO_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/audio"
MEDIA_REL = "http://schemas.microsoft.com/office/2007/relationships/media"

EMU_PER_INCH = 914400


def inches(x):
    return int(x * EMU_PER_INCH)


# --------------------------------------------------------------------------
# Text clean-up for speech
# --------------------------------------------------------------------------
# Generic replacements applied after the user's own pronunciations.  Order
# matters: longer / more specific strings first.
BUILTIN_REPLACEMENTS = [
    ("√", " square root of "),
    ("∞", " infinity "),
    ("∇²", " del squared "),
    ("∇", " del "),
    ("∂", " partial "),
    ("→", " goes to "),
    ("⇒", " implies "),
    ("≈", " approximately "),
    ("≠", " is not equal to "),
    ("≤", " is less than or equal to "),
    ("≥", " is greater than or equal to "),
    ("±", " plus or minus "),
    ("×", " times "),
    ("·", " dot "),
    ("²", " squared"),
    ("³", " cubed"),
    ("—", ", "),
    ("–", ", "),
    ("‘", "'"),
    ("’", "'"),
    ("“", '"'),
    ("”", '"'),
    ("…", "..."),
    ("&", " and "),
    ("~", " approximately "),
]

SUBSCRIPTS = {"₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4",
              "₅": "5", "₆": "6", "₇": "7", "₈": "8", "₉": "9",
              "ₓ": "x"}


def greek_to_words(text):
    """Turn every Greek letter into its English name (psi, rho, sigma ...)."""
    out = []
    for ch in text:
        if "Ͱ" <= ch <= "Ͽ" and ch.isalpha():
            name = unicodedata.name(ch, "")
            m = re.match(r"GREEK (?:SMALL|CAPITAL) LETTER ([A-Z]+)", name)
            if m:
                word = m.group(1).lower()
                if "CAPITAL" in name:
                    word = "capital " + word
                out.append(f" {word} ")
                continue
        out.append(ch)
    return "".join(out)


def load_pronunciations(path):
    """JSON object {"written form": "spoken form"}; keys are applied longest first."""
    if not path:
        return []
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return sorted(data.items(), key=lambda kv: len(kv[0]), reverse=True)


def clean_for_tts(text, pronunciations=(), ascii_only=False):
    for written, spoken in pronunciations:
        text = text.replace(written, spoken)
    for old, new in BUILTIN_REPLACEMENTS:
        text = text.replace(old, new)
    text = greek_to_words(text)
    for old, new in SUBSCRIPTS.items():
        text = text.replace(old, " " + new)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))  # drop hats/accents
    if ascii_only:
        text = re.sub(r"[^\x20-\x7E\n]", " ", text)
    return re.sub(r"[ \t]+", " ", text).strip()


# --------------------------------------------------------------------------
# Step 1: speaker notes + slide geometry
# --------------------------------------------------------------------------
def slide_files_in_order(pptx_path):
    """Zip member names of the slide XML files, in presentation order.

    Do not assume the Nth slide lives in slideN.xml: after slides are reordered
    in PowerPoint it does not.  (Also do not take the names from python-pptx:
    its `prs.slides` renames parts in memory to match the order, so they stop
    matching the files inside the zip.)  So read the real mapping ourselves:
    presentation.xml lists slide rIds in order; its .rels maps rId -> file.
    """
    with zipfile.ZipFile(pptx_path) as z:
        pres = etree.fromstring(z.read("ppt/presentation.xml"))
        rels = etree.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
    target = {r.get("Id"): r.get("Target") for r in rels}
    files = []
    for sld in pres.iterfind(f".//{{{NS['p']}}}sldId"):
        t = target[sld.get(f"{{{NS['r']}}}id")]
        files.append(t.lstrip("/") if t.startswith("/") else "ppt/" + t)
    return files


def read_deck(pptx_path):
    """Return (notes, slide_files, (width_emu, height_emu)), all in presentation order."""
    from pptx import Presentation

    prs = Presentation(pptx_path)
    notes = []
    for slide in prs.slides:
        text = ""
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            text = slide.notes_slide.notes_text_frame.text.strip()
        notes.append(text)
    files = slide_files_in_order(pptx_path)
    assert len(files) == len(notes), "slide count mismatch"
    return notes, files, (int(prs.slide_width), int(prs.slide_height))


# --------------------------------------------------------------------------
# Step 2: speech synthesis
# --------------------------------------------------------------------------
async def _edge_save(text, out_mp3, voice, rate):
    import edge_tts
    await edge_tts.Communicate(text, voice=voice, rate=rate).save(out_mp3)


def synth_edge(text, out_mp3, voice, rate, **_):
    try:
        asyncio.run(_edge_save(text, out_mp3, voice, rate))
    except Exception as exc:  # network, bad voice name, certificate problems ...
        print(f"\n      edge-tts error: {exc}")
        return False
    return os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 0


def synth_flite(text, out_mp3, voice, **_):
    wav = out_mp3[:-4] + ".wav"
    r = subprocess.run(["flite", "-voice", voice, "-o", wav, "-t", text],
                       capture_output=True, timeout=300)
    if r.returncode != 0:
        print("\n      flite error:", r.stderr.decode(errors="replace")[:200])
        return False
    r = subprocess.run(["ffmpeg", "-y", "-i", wav, "-ar", "22050", "-ac", "1",
                        "-b:a", "64k", out_mp3], capture_output=True, timeout=300)
    if os.path.exists(wav):
        os.remove(wav)
    return r.returncode == 0 and os.path.exists(out_mp3)


def synth_silent(text, out_mp3, **_):
    seconds = max(1.0, len(text.split()) / 2.5)  # ~150 words per minute
    r = subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i",
                        "anullsrc=r=22050:cl=mono", "-t", f"{seconds:.2f}",
                        "-b:a", "32k", out_mp3], capture_output=True, timeout=120)
    return r.returncode == 0 and os.path.exists(out_mp3)


BACKENDS = {"edge": synth_edge, "flite": synth_flite, "silent": synth_silent}
DEFAULT_VOICE = {"edge": "en-US-GuyNeural", "flite": "rms", "silent": ""}


# --------------------------------------------------------------------------
# Step 3: embed the MP3s
# --------------------------------------------------------------------------
def _pic_xml(shape_id, name, audio_rid, media_rid, x, y, size):
    # action="ppaction://media" is what makes the shape a play/pause toggle in
    # Slide Show mode; without it the audio never starts.
    return f"""<p:pic xmlns:p="{NS['p']}" xmlns:a="{NS['a']}" xmlns:r="{NS['r']}">
  <p:nvPicPr>
    <p:cNvPr id="{shape_id}" name="{name}">
      <a:hlinkClick r:id="" action="ppaction://media"/>
    </p:cNvPr>
    <p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>
    <p:nvPr>
      <a:audioFile r:link="{audio_rid}"/>
      <p:extLst>
        <p:ext uri="{{DAA4B4D4-6D71-4841-9C94-3DE7FCFB9230}}">
          <p14:media xmlns:p14="{NS['p14']}" r:embed="{media_rid}"/>
        </p:ext>
      </p:extLst>
    </p:nvPr>
  </p:nvPicPr>
  <p:blipFill><a:blip/><a:stretch><a:fillRect/></a:stretch></p:blipFill>
  <p:spPr>
    <a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{size}" cy="{size}"/></a:xfrm>
    <a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom>
    <a:solidFill><a:srgbClr val="06B6D4"><a:alpha val="85000"/></a:srgbClr></a:solidFill>
    <a:ln w="12700"><a:solidFill><a:srgbClr val="FFFFFF"><a:alpha val="60000"/></a:srgbClr></a:solidFill></a:ln>
  </p:spPr>
</p:pic>"""


def _label_xml(shape_id, name, text, x, y, w, h, color):
    return f"""<p:sp xmlns:p="{NS['p']}" xmlns:a="{NS['a']}" xmlns:r="{NS['r']}">
  <p:nvSpPr>
    <p:cNvPr id="{shape_id}" name="{name}">
      <a:hlinkClick r:id="" action="ppaction://media"/>
    </p:cNvPr>
    <p:cNvSpPr txBox="1"/>
    <p:nvPr/>
  </p:nvSpPr>
  <p:spPr>
    <a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>
    <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
    <a:noFill/>
  </p:spPr>
  <p:txBody>
    <a:bodyPr wrap="none" lIns="0" tIns="0" rIns="0" bIns="0" anchor="ctr"/>
    <a:lstStyle/>
    <a:p>
      <a:pPr algn="r"/>
      <a:r>
        <a:rPr lang="en-US" sz="1000" dirty="0">
          <a:solidFill><a:srgbClr val="{color}"/></a:solidFill>
        </a:rPr>
        <a:t>{escape(text)}</a:t>
      </a:r>
    </a:p>
  </p:txBody>
</p:sp>"""


def embed_audio(pptx_path, audio_files, slide_parts, slide_size, output_path,
                label="▶ Narration", label_color="94A3B8"):
    """Write a copy of the deck with audio_files[i] attached to slide i."""
    slide_w, slide_h = slide_size
    icon = inches(0.4)
    margin = inches(0.25)
    ix, iy = slide_w - margin - icon, slide_h - margin - icon

    work = Path(tempfile.mkdtemp(prefix="pptx_voiceover_"))
    try:
        with zipfile.ZipFile(pptx_path) as zin:
            zin.extractall(work)

        (work / "ppt" / "media").mkdir(parents=True, exist_ok=True)

        # register .mp3
        ct_path = work / "[Content_Types].xml"
        ct_tree = etree.parse(str(ct_path))
        ct_root = ct_tree.getroot()
        if not any(e.get("Extension", "").lower() == "mp3"
                   for e in ct_root.findall(f"{{{CT_NS}}}Default")):
            d = etree.SubElement(ct_root, f"{{{CT_NS}}}Default")
            d.set("Extension", "mp3")
            d.set("ContentType", "audio/mpeg")
            ct_root.insert(0, d)  # Defaults conventionally precede Overrides
        ct_tree.write(str(ct_path), xml_declaration=True, encoding="UTF-8", standalone=True)

        for idx, audio in enumerate(audio_files):
            if not audio:
                continue
            num = idx + 1
            slide_xml = work / slide_parts[idx]           # e.g. ppt/slides/slide7.xml
            rels_file = slide_xml.parent / "_rels" / (slide_xml.name + ".rels")
            rels_file.parent.mkdir(exist_ok=True)

            media_name = f"voiceover_{num:02d}.mp3"
            shutil.copyfile(audio, work / "ppt" / "media" / media_name)

            # relationships: the audio link and the p14 media embed both point at the file
            if rels_file.exists():
                rels_tree = etree.parse(str(rels_file))
                rels_root = rels_tree.getroot()
            else:
                rels_root = etree.Element(f"{{{REL_NS}}}Relationships", nsmap={None: REL_NS})
                rels_tree = etree.ElementTree(rels_root)
            used = [int(m.group(1)) for el in rels_root
                    if (m := re.fullmatch(r"rId(\d+)", el.get("Id", "")))]
            nxt = max(used, default=0) + 1
            audio_rid, media_rid = f"rId{nxt}", f"rId{nxt + 1}"
            for rid, rtype in ((audio_rid, AUDIO_REL), (media_rid, MEDIA_REL)):
                rel = etree.SubElement(rels_root, f"{{{REL_NS}}}Relationship")
                rel.set("Id", rid)
                rel.set("Type", rtype)
                rel.set("Target", f"../media/{media_name}")
            rels_tree.write(str(rels_file), xml_declaration=True, encoding="UTF-8", standalone=True)

            # shapes
            tree = etree.parse(str(slide_xml))
            sp_tree = tree.getroot().find(f".//{{{NS['p']}}}spTree")
            if sp_tree is None:
                print(f"  slide {num}: no shape tree, skipped")
                continue
            ids = [int(e.get("id")) for e in tree.getroot().iter(f"{{{NS['p']}}}cNvPr")
                   if (e.get("id") or "").isdigit()]
            sid = max(ids, default=1) + 1

            sp_tree.append(etree.fromstring(
                _pic_xml(sid, f"Voice-over {num}", audio_rid, media_rid, ix, iy, icon)))
            if label:
                lw, lh = inches(1.3), inches(0.3)
                sp_tree.append(etree.fromstring(
                    _label_xml(sid + 1, f"Voice-over label {num}", label,
                               ix - lw - inches(0.05), iy + (icon - lh) // 2, lw, lh,
                               label_color)))
            tree.write(str(slide_xml), xml_declaration=True, encoding="UTF-8", standalone=True)
            print(f"  slide {num:2d}: embedded")

        # repack with [Content_Types].xml first, as Office expects
        files = [p for p in work.rglob("*") if p.is_file()]
        files.sort(key=lambda p: (p.relative_to(work).as_posix() != "[Content_Types].xml",
                                  p.relative_to(work).as_posix()))
        with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zout:
            for p in files:
                zout.write(p, p.relative_to(work).as_posix())
    finally:
        shutil.rmtree(work, ignore_errors=True)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Add TTS voice-over to a PPTX from its speaker notes")
    ap.add_argument("input", help="input .pptx")
    ap.add_argument("-o", "--output", help="output .pptx (default: <input>_narrated.pptx)")
    ap.add_argument("--tts", choices=sorted(BACKENDS), default="edge")
    ap.add_argument("--voice", help="voice name (edge: en-US-GuyNeural, flite: rms)")
    ap.add_argument("--rate", default="+0%", help="edge-tts speaking rate, e.g. '+8%%' or '-5%%'")
    ap.add_argument("--label", default="▶ Narration", help="text beside the play icon ('' for none)")
    ap.add_argument("--label-color", default="94A3B8",
                    help="label colour as RRGGBB (use a dark colour on light slides)")
    ap.add_argument("--audio-dir", help="where the per-slide MP3s go (default: <output>_audio/)")
    ap.add_argument("--reuse-audio", action="store_true",
                    help="use existing slide_NN.mp3 files in --audio-dir instead of synthesising; "
                         "lets you swap in re-recorded slides")
    ap.add_argument("--pronunciations", help="JSON file {written: spoken} applied before synthesis")
    args = ap.parse_args()

    src = Path(args.input)
    if not src.is_file():
        sys.exit(f"error: {src} not found")
    out = Path(args.output) if args.output else src.with_name(src.stem + "_narrated.pptx")
    audio_dir = Path(args.audio_dir) if args.audio_dir else out.with_name(out.stem + "_audio")
    audio_dir.mkdir(parents=True, exist_ok=True)
    voice = args.voice or DEFAULT_VOICE[args.tts]

    # fail early on missing tools rather than after slide 1
    if not args.reuse_audio:
        if args.tts == "edge":
            try:
                import edge_tts  # noqa: F401
            except ImportError:
                sys.exit("error: edge-tts is not installed  ->  pip install edge-tts")
        needed = {"flite": ["flite", "ffmpeg"], "silent": ["ffmpeg"]}.get(args.tts, [])
        missing = [t for t in needed if shutil.which(t) is None]
        if missing:
            sys.exit(f"error: missing tool(s): {', '.join(missing)}  "
                     "(apt install flite ffmpeg / brew install flite ffmpeg)")

    print(f"input  : {src}\noutput : {out}\naudio  : {audio_dir}\n"
          f"tts    : {args.tts} {voice}".rstrip(), flush=True)

    notes, parts, size = read_deck(str(src))
    print(f"\n[1] {len(notes)} slides, {sum(bool(n) for n in notes)} with speaker notes", flush=True)

    pron = load_pronunciations(args.pronunciations)
    synth = BACKENDS[args.tts]
    print("\n[2] audio" + (" (reusing existing files)" if args.reuse_audio else ""), flush=True)
    audio = []
    for i, note in enumerate(notes, start=1):
        mp3 = audio_dir / f"slide_{i:02d}.mp3"
        if args.reuse_audio:
            ok = mp3.exists() and mp3.stat().st_size > 0
            print(f"    slide {i:2d}: {'found' if ok else 'no mp3'}", flush=True)
        elif not note:
            print(f"    slide {i:2d}: no notes", flush=True)
            ok = False
        else:
            print(f"    slide {i:2d}: synthesising ... ", end="", flush=True)
            text = clean_for_tts(note, pron, ascii_only=(args.tts == "flite"))
            ok = synth(text, str(mp3), voice=voice, rate=args.rate)
            print(f"ok ({mp3.stat().st_size // 1024} KB)" if ok else "FAILED", flush=True)
        audio.append(str(mp3) if ok else None)

    n = sum(a is not None for a in audio)
    if n == 0:
        sys.exit("\nnothing to embed (no notes, or every synthesis failed)")
    print(f"\n[3] embedding {n} clip(s)", flush=True)
    embed_audio(str(src), audio, parts, size, str(out),
                label=args.label, label_color=args.label_color)
    print(f"\ndone: {out}  ({n} slides narrated)")


if __name__ == "__main__":
    main()
