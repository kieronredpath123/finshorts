"""Narration with word timestamps via edge-tts (free Microsoft neural voices)."""
import asyncio
import os
import re
import subprocess

import edge_tts


async def _speak(text, voice, rate, mp3_path):
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words = []
    with open(mp3_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7
                words.append({"w": chunk["text"], "s": start, "e": start + chunk["duration"] / 1e7})
    return words


def _fake(text, mp3_path):
    """Offline stand-in for testing the renderer: silent audio, ~2.8 words/sec."""
    toks = re.findall(r"\S+", text)
    words, t = [], 0.3
    for tok in toks:
        d = 0.18 + 0.045 * len(tok)
        words.append({"w": tok.strip(".,!?;:\"'"), "s": t, "e": t + d})
        t += d + (0.35 if tok[-1] in ".!?" else 0.06)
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


def synthesize(text, voice, rate, mp3_path):
    if os.environ.get("FINSHORTS_FAKE_TTS"):
        return _fake(text, mp3_path)
    for attempt in range(3):
        try:
            words = asyncio.run(_speak(text, voice, rate, mp3_path))
            if words:
                return restore_punctuation(words, text)
        except Exception as e:
            print(f"  ! tts attempt {attempt + 1}: {e}")
    raise RuntimeError("edge-tts failed three times")


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())
