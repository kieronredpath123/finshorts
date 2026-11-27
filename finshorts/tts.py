"""Narration with word timestamps via edge-tts (free Microsoft neural voices)."""
import asyncio
import os
import re
import subprocess
import time
from pathlib import Path

import edge_tts


async def _speak(text, voice, rate, mp3_path, pitch="+0Hz", volume="+0%"):
    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, volume=volume, boundary="WordBoundary")
    words = []
    with open(mp3_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7
                words.append({"w": chunk["text"], "s": start, "e": start + chunk["duration"] / 1e7})
    return words


def _fake(text, mp3_path, gap=0.0):
    """Offline stand-in for testing the renderer: silent audio, ~2.8 words/sec."""
    toks = re.findall(r"\S+", text)
    words, t = [], 0.3
    for tok in toks:
        d = 0.18 + 0.045 * len(tok)
        words.append({"w": tok.strip("\"'"), "s": t, "e": t + d})
        t += d + (0.35 + gap if tok[-1] in ".!?" else 0.06)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                    "-t", f"{t + 0.5:.2f}", "-q:a", "9", str(mp3_path)], check=True)
    return words


def _n(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def restore_punctuation(words, text):
    """edge-tts word events drop punctuation; copy it back from the script so captions break on sentences."""
    toks = re.findall(r"\S+", text)
    ti = 0
    for w in words:
        target = _n(w["w"])
        for j in range(ti, min(ti + 4, len(toks))):
            if _n(toks[j]).startswith(target) and target:
                m = re.search(r"[.,;:!?]+[\"')]*$", toks[j])
                if m and not re.search(r"[.,;:!?]$", w["w"]):
                    w["w"] += m.group(0).rstrip("\"')")
                ti = j + 1
                break
    return words


def _try(text, voice, rate, mp3_path, attempts, **kw):
    for attempt in range(attempts):
        try:
            words = asyncio.run(_speak(text, voice, rate, mp3_path, **kw))
            if words:
                return words
        except Exception as e:
            print(f"  ! tts attempt {attempt + 1}: {e}")
        time.sleep(min(5 * (attempt + 1), 20))
    return None


def _chunked(text, voice, rate, mp3_path, per=3, gap=0.05, **kw):
    """Synthesize a few sentences at a time and stitch, shifting word timings. Used as the fallback when
    whole-script TTS fails, and by the ASMR format (one sentence per chunk with a breath of silence between)."""
    sents = re.split(r"(?<=[.!?])\s+", text.strip())
    groups = [" ".join(sents[i:i + per]) for i in range(0, len(sents), per)]
    parts, words, offset = [], [], 0.0
    tmpdir = Path(mp3_path).parent
    for i, g in enumerate(groups):
        part = tmpdir / f"{Path(mp3_path).stem}_part{i}.mp3"
        w = _try(g, voice, rate, part, 5, **kw)
        if not w:
            raise RuntimeError(f"edge-tts failed on chunk {i + 1}/{len(groups)}")
        for x in w:
            words.append({"w": x["w"], "s": x["s"] + offset, "e": x["e"] + offset})
        offset += duration(part) + gap
        parts.append(part)
    silence = None
    if gap > 0.1:
        silence = tmpdir / f"{Path(mp3_path).stem}_gap.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                        "-t", f"{gap - 0.05:.2f}", "-c:a", "libmp3lame", "-q:a", "2", str(silence)], check=True)
    lst = tmpdir / f"{Path(mp3_path).stem}_parts.txt"
    seq = []
    for i, p in enumerate(parts):
        seq.append(p)
        if silence and i < len(parts) - 1:
            seq.append(silence)
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in seq))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c:a", "libmp3lame", "-q:a", "2", str(mp3_path)], check=True)
    for p in parts + ([silence] if silence else []):
        p.unlink(missing_ok=True)
    lst.unlink(missing_ok=True)
    return words


def soften(mp3_path):
    """ASMR treatment: close-mic warmth, tamed sibilance and highs, gentle compression so quiet words still carry."""
    tmp = Path(mp3_path).with_name(Path(mp3_path).stem + "_soft.mp3")
    af = ("highpass=f=60,equalizer=f=180:t=q:w=1.0:g=3,equalizer=f=3200:t=q:w=1.2:g=-2,"
          "deesser=i=0.6,highshelf=f=7500:g=-5,"
          "acompressor=threshold=-24dB:ratio=3:attack=15:release=250:makeup=4,alimiter=limit=0.89")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3_path), "-af", af, "-c:a", "libmp3lame", "-q:a", "2",
                    str(tmp)], check=True)
    tmp.replace(mp3_path)


def synthesize(text, voice, rate, mp3_path, pitch="+0Hz", volume="+0%", gap=0.0):
    """gap > 0: add that many seconds of silence after every sentence (ASMR pacing)."""
    if os.environ.get("FINSHORTS_FAKE_TTS"):
        return _fake(text, mp3_path, gap)
    words = _try(text, voice, rate, mp3_path, 4, pitch=pitch, volume=volume)
    if not words:
        print("  ! whole-script TTS kept failing, falling back to sentence chunks")
        words = _chunked(text, voice, rate, mp3_path, pitch=pitch, volume=volume)
    words = restore_punctuation(words, text)
    if gap > 0:
        words = add_pauses(words, mp3_path, gap)
    return words


def add_pauses(words, mp3_path, gap):
    """Insert `gap` seconds of silence at every sentence end (ASMR pacing), from one TTS take so there are
    no extra TTS calls to fail, and shift the word timings to match."""
    import numpy as np
    sr = 24000
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp3_path), "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"],
                         capture_output=True, check=True).stdout
    pcm = np.frombuffer(raw, np.int16)
    cuts = []
    for i in range(len(words) - 1):
        if re.search(r"[.!?]$", words[i]["w"]):
            cuts.append((i, (words[i]["e"] + words[i + 1]["s"]) / 2))
    pieces, prev, shift, out = [], 0, 0.0, []
    sil = np.zeros(int(gap * sr), np.int16)
    ci = 0
    for i, w in enumerate(words):
        out.append({**w, "s": w["s"] + shift, "e": w["e"] + shift})
        if ci < len(cuts) and cuts[ci][0] == i:
            at = int(cuts[ci][1] * sr)
            pieces += [pcm[prev:at], sil]
            prev, shift, ci = at, shift + gap, ci + 1
    pieces.append(pcm[prev:])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ac", "1", "-ar", str(sr), "-i", "-",
                    "-c:a", "libmp3lame", "-q:a", "2", str(mp3_path)], input=np.concatenate(pieces).tobytes(), check=True)
    return out


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def tighten(words, mp3_path, sentence_gap=0.16, comma_gap=0.08, word_gap=0.05):
    """Fast pace (Kieron 2026-11-27, "faster pace"): cut the dead air edge-tts leaves between sentences and words,
    so the delivery runs on like a real creator's edit. Only silence is removed: a gap is shortened only where the
    audio in it is actually quiet, and a little air is kept on both sides so no word is clipped."""
    import numpy as np
    sr = 24000
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp3_path), "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"],
                         capture_output=True, check=True).stdout
    pcm = np.frombuffer(raw, np.int16)
    keep_after, keep_before = 0.06, 0.03   # air kept after a word ends / before the next starts
    cuts = []   # (start_sample, end_sample) to remove
    for i in range(len(words) - 1):
        gs, ge = words[i]["e"], words[i + 1]["s"]
        w = words[i]["w"]
        want = sentence_gap if re.search(r"[.!?]$", w) else comma_gap if re.search(r"[,;:]$", w) else word_gap
        gap = ge - gs
        if gap <= want + 0.04:
            continue
        a = int((gs + keep_after) * sr)
        b = int((ge - keep_before) * sr)
        remove = gap - want
        b = min(b, a + int(remove * sr))
        if b - a < int(0.03 * sr) or b > pcm.size:
            continue
        seg = pcm[a:b].astype(np.float32)
        if seg.size and np.sqrt(np.mean(seg ** 2)) > 600:   # not silence (word tail/breath): leave it alone
            continue
        cuts.append((a, b))
    if not cuts:
        return words
    pieces, prev = [], 0
    for a, b in cuts:
        pieces.append(pcm[prev:a])
        prev = b
    pieces.append(pcm[prev:])
    out, ci, shift = [], 0, 0.0
    for w in words:
        while ci < len(cuts) and cuts[ci][1] <= int(w["s"] * sr) + 1:
            shift += (cuts[ci][1] - cuts[ci][0]) / sr
            ci += 1
        out.append({**w, "s": max(0.0, w["s"] - shift), "e": max(0.0, w["e"] - shift)})
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ac", "1", "-ar", str(sr), "-i", "-",
                    "-c:a", "libmp3lame", "-q:a", "2", str(mp3_path)], input=np.concatenate(pieces).tobytes(), check=True)
    print(f"  fast pace: cut {sum(b - a for a, b in cuts) / sr:.1f}s of dead air from {len(cuts)} pauses")
    return out
