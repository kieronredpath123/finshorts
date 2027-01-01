"""A real recording on a video instead of the AI voice. NOT IN USE: Kieron decided on 30 Dec 2026 not to record.

`python run.py voice <recording> <script.json>` cleans the recording, finds where each script word is spoken, cuts
stumbles and retakes, and writes voice/<id>.mp3 + voice/<id>.json. Commit both with the script and the renderer uses
them instead of the AI voice. Needs `pip install -r requirements-voice.txt`; the renderer itself doesn't.
"""
import json
import re
import shutil
import subprocess
from difflib import SequenceMatcher
from pathlib import Path

from .config import ROOT

VOICE = ROOT / "voice"
SR = 24000
MIN_MATCH = 0.8     # share of script words that must be heard before we trust the recording
# rumble out, light noise reduction, gentle compression, then the loudness the AI voice has
CLEAN = "highpass=f=75,afftdn=nf=-28,acompressor=threshold=-20dB:ratio=2.5:attack=10:release=200,loudnorm=I=-16:TP=-1.5:LRA=9"


def _n(w):
    return re.sub(r"[^a-z0-9]", "", w.lower().replace("’", "'"))


def align(script, heard):
    """heard: [{"w","s","e"}] from the recording. Returns (words, keep, share): the script's words with timings, the
    audio spans to keep (anything said between two matched words that isn't in the script is a stumble or a retake),
    and the share of script words that were heard."""
    toks = [t for t in re.findall(r"\S+", script) if _n(t)]
    a, b = [_n(t) for t in toks], [_n(h["w"]) for h in heard]
    # matched back to front, so when a line was read twice the last take wins
    blocks = SequenceMatcher(None, a[::-1], b[::-1], autojunk=False).get_matching_blocks()
    at = {len(a) - 1 - m.a - k: len(b) - 1 - m.b - k for m in blocks for k in range(m.size)}
    if not at:
        return [], [], 0.0
    words, cuts, i = [None] * len(toks), [], 0
    for i, j in sorted(at.items()):
        words[i] = {"w": toks[i], "s": heard[j]["s"], "e": heard[j]["e"]}
    known = sorted(at)
    for p, q in zip(known, known[1:]):
        missing, extra = q - p - 1, at[q] - at[p] - 1
        s, e = words[p]["e"], words[q]["s"]
        if missing:
            # numbers and names the recogniser spells differently: share the time between their neighbours
            size = [len(a[k]) + 1 for k in range(p + 1, q)]
            t = s
            for k, z in zip(range(p + 1, q), size):
                d = (e - s) * z / sum(size)
                words[k] = {"w": toks[k], "s": t, "e": t + d}
                t += d
        elif extra >= 1:
            cuts.append((s + 0.06, e - 0.04))
    for k in range(known[0]):               # words before the first / after the last one heard
        words[k] = {"w": toks[k], "s": max(0.0, words[known[0]]["s"] - 0.3 * (known[0] - k)),
                    "e": max(0.0, words[known[0]]["s"] - 0.3 * (known[0] - k - 1))}
    for k in range(known[-1] + 1, len(toks)):
        s = words[k - 1]["e"]
        words[k] = {"w": toks[k], "s": s, "e": s + 0.3}
    keep, t = [], max(0.0, words[0]["s"] - 0.05)
    for s, e in cuts:
        if e - s > 0.05:
            keep.append((t, s))
            t = e
    keep.append((t, words[-1]["e"] + 0.3))
    return words, keep, len(at) / len(toks)


def shift(words, keep):
    """Word timings after everything outside `keep` has been cut."""
    out = []
    for w in words:
        gone = keep[0][0] + sum(max(0.0, s2 - e1) for (_, e1), (s2, _) in zip(keep, keep[1:]) if s2 <= w["s"] + 0.05)
        out.append({"w": w["w"], "s": round(max(0.0, w["s"] - gone), 3), "e": round(max(0.0, w["e"] - gone), 3)})
    return out


def prepare(recording, script_path, model="small.en"):
    import numpy as np
    from faster_whisper import WhisperModel
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    sc = json.loads(Path(script_path).read_text())
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(recording), "-af", CLEAN, "-f", "s16le", "-ac", "1",
                          "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    pcm = np.frombuffer(raw, np.int16)
    audio = pcm.astype(np.float32) / 32768
    audio = np.interp(np.arange(0, len(audio), SR / 16000), np.arange(len(audio)), audio).astype(np.float32)
    # one stretch of speech at a time: given the whole recording, the recogniser quietly skips a line said twice,
    # and the stumble would stay in the video
    stt, heard = WhisperModel(model, device="cpu", compute_type="int8"), []
    for c in get_speech_timestamps(audio, VadOptions(min_silence_duration_ms=350, speech_pad_ms=120)):
        segs, _ = stt.transcribe(audio[c["start"]:c["end"]], word_timestamps=True, condition_on_previous_text=False)
        heard += [{"w": w.word.strip(), "s": w.start + c["start"] / 16000, "e": w.end + c["start"] / 16000}
                  for s in segs for w in s.words]
    print("HEARD:", " ".join(h["w"] for h in heard))
    words, keep, share = align(sc["script"], heard)
    print(f"matched {share:.0%} of the script's words, cut {max(0, len(keep) - 1)} stumble(s)")
    if share < MIN_MATCH:
        raise RuntimeError("the recording doesn't match the script. If the wording was changed on purpose, update "
                           "`script` to what was said and run this again")
    for w in words:
        if w["e"] - w["s"] > 1.6:
            print(f"  ! \"{w['w']}\" seems to last {w['e'] - w['s']:.1f}s at {w['s']:.1f}s: likely an uncut stumble, check it")
    VOICE.mkdir(exist_ok=True)
    cut = np.concatenate([pcm[int(s * SR):int(e * SR)] for s, e in keep])
    mp3 = VOICE / f"{sc['id']}.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ac", "1", "-ar", str(SR), "-i", "-",
                    "-map_metadata", "-1", "-c:a", "libmp3lame", "-q:a", "2", str(mp3)], input=cut.tobytes(), check=True)
    (VOICE / f"{sc['id']}.json").write_text(json.dumps({"script": sc["script"], "words": shift(words, keep)}))
    print(f"wrote {mp3.relative_to(ROOT)} ({len(cut) / SR:.1f}s) and its timings")


def has(vid):
    return (VOICE / f"{vid}.mp3").exists() and (VOICE / f"{vid}.json").exists()


def load(sc, out):
    """The prepared recording and its word timings, or an error if the script changed since it was prepared."""
    d = json.loads((VOICE / f"{sc['id']}.json").read_text())
    if d["script"] != sc["script"]:
        raise RuntimeError(f"{sc['id']}: the script changed after the recording was prepared; run `run.py voice` again")
    shutil.copy(VOICE / f"{sc['id']}.mp3", out)
    return d["words"]
