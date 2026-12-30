"""Original sound design, generated from scratch for every video (no licences, nothing reused).

A quiet music bed (its own tempo, key and chord loop per video, so no two videos share a track) and small
sound effects on the edits: a soft pop on callouts, a short burst of typing on headline cards (no whooshes: Kieron,
25 Nov). background() adds sound that fits the story under the whole video (finshorts/ambience.py). Silent narration over stock photos is the clearest
"automated slideshow" tell, and sound on the cuts is what keeps the eye on the screen.

Everything is plain numpy; the renderer mixes the two tracks under the voice and ducks the music
whenever the narrator is speaking."""
import random
import subprocess

import numpy as np

SR = 32000

# minor-key loops that sit under speech without pulling focus (semitones above the root, one chord per bar)
PROGRESSIONS = [
    [(0, 3, 7), (8, 12, 15), (3, 7, 10), (10, 14, 17)],    # i  VI III VII
    [(0, 3, 7), (5, 8, 12), (8, 12, 15), (7, 11, 14)],     # i  iv VI  V
    [(0, 3, 7), (10, 14, 17), (8, 12, 15), (10, 14, 17)],  # i  VII VI VII
    [(0, 3, 7, 10), (5, 8, 12, 15), (3, 7, 10, 14), (8, 12, 15, 19)],  # i7 iv7 III7 VI7
]


def _hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _env(n, a, r):
    """Attack/release envelope, n samples, a and r in samples."""
    e = np.ones(n, np.float32)
    a, r = max(1, min(a, n)), max(1, min(r, n))
    e[:a] = np.linspace(0, 1, a)
    e[-r:] *= np.linspace(1, 0, r)
    return e


def _lowpass(x, cutoff):
    """One-pole low-pass via FFT (cheap, zero phase); fine for beds and noise sweeps."""
    f = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), 1 / SR)
    f *= 1 / np.sqrt(1 + (freqs / cutoff) ** 4)
    return np.fft.irfft(f, len(x)).astype(np.float32)


def _highpass(x, cutoff):
    f = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), 1 / SR)
    f *= 1 / np.sqrt(1 + (cutoff / np.maximum(freqs, 1)) ** 4)
    return np.fft.irfft(f, len(x)).astype(np.float32)


def _add(track, at, clip, gain=1.0):
    a = int(at * SR)
    if a >= len(track) or a < 0:
        return
    b = min(len(track), a + len(clip))
    track[a:b] += gain * clip[:b - a]


def music_bed(seed, dur):
    """A ~92-108 bpm minor groove: soft kick, shaker, sub bass and a warm pad. Returns float32 mono."""
    rnd = random.Random(seed)
    bpm = rnd.choice([92, 96, 100, 104, 108])
    root = rnd.choice([45, 46, 47, 48, 49, 50, 52])           # A2..E3
    prog = rnd.choice(PROGRESSIONS)
    beat = 60.0 / bpm
    n = int((dur + 1.0) * SR)
    pad = np.zeros(n, np.float32)
    bass = np.zeros(n, np.float32)
    drums = np.zeros(n, np.float32)
    pluck = np.zeros(n, np.float32)
    steps = [rnd.choice([0, 1, 2, 1, None]) for _ in range(8)]     # this video's own plucked figure, an octave up
    steps[0] = 0
    t_bar = beat * 4
    nbars = int(dur / t_bar) + 2
    bar_n = int(t_bar * SR)
    tt = np.arange(bar_n) / SR
    for b in range(nbars):
        chord = prog[b % len(prog)]
        start = b * t_bar
        # pad: three detuned saw-ish partials per note, slow swell, low-passed later
        p = np.zeros(bar_n, np.float32)
        for semi in chord:
            f = _hz(root + 12 + semi)
            for det in (-0.12, 0.0, 0.12):
                ff = f * 2 ** (det / 12)
                for h in (1, 2, 3):
                    p += np.sin(2 * np.pi * ff * h * tt + rnd.random() * 6.28) / (h * 1.6)
        p *= _env(bar_n, int(0.35 * SR), int(0.35 * SR)) / (len(chord) * 4)
        _add(pad, start, p)
        # plucked notes in the range phone speakers can play (everything else here is mostly below it)
        for k, st in enumerate(steps):
            if st is None:
                continue
            ln = int(beat * 0.9 * SR)
            x = np.arange(ln) / SR
            f = _hz(root + 24 + chord[st])
            tone = (np.sin(2 * np.pi * f * x) + 0.4 * np.sin(4 * np.pi * f * x) + 0.15 * np.sin(6 * np.pi * f * x))
            _add(pluck, start + k * beat / 2, (tone * np.exp(-x * 7) * _env(ln, 60, 400)).astype(np.float32), 0.4)
        # bass: root on beats 1 and 3 (and an off-beat pickup every other bar)
        hits = [0, 2] + ([3.5] if b % 2 else [])
        for k in hits:
            ln = int(beat * (0.9 if k != 3.5 else 0.45) * SR)
            x = np.arange(ln) / SR
            f = _hz(root - 12 + chord[0] + (7 if k == 3.5 else 0))
            tone = np.tanh(2.2 * np.sin(2 * np.pi * f * x)) * _env(ln, 80, int(0.12 * SR))
            _add(bass, start + k * beat, tone * 0.5)
        # drums: soft kick on 1 and 3, shaker on the eighths, a rim on 2 and 4
        for k in range(4):
            if k in (0, 2):
                ln = int(0.32 * SR)
                x = np.arange(ln) / SR
                kick = np.sin(2 * np.pi * (48 + 90 * np.exp(-x * 30)) * x) * np.exp(-x * 9)
                _add(drums, start + k * beat, kick.astype(np.float32) * 0.9)
            else:
                ln = int(0.09 * SR)
                rim = np.random.default_rng(b * 8 + k).standard_normal(ln).astype(np.float32)
                rim = _highpass(rim, 1800) * np.exp(-np.arange(ln) / SR * 45)
                _add(drums, start + k * beat, rim * 0.18)
        for k in range(8):
            ln = int(0.05 * SR)
            sh = np.random.default_rng(b * 100 + k).standard_normal(ln).astype(np.float32)
            sh = _highpass(sh, 6000) * np.exp(-np.arange(ln) / SR * 70)
            _add(drums, start + k * beat / 2, sh * (0.09 if k % 2 else 0.05))
    pad = _lowpass(pad, 1400)
    mix = 0.7 * pad + 0.4 * bass + 0.4 * drums + 0.5 * pluck
    # fade in over the hook so frame one is the voice, fade out at the end
    fade = np.ones(n, np.float32)
    fi, fo = int(0.8 * SR), int(1.2 * SR)
    fade[:fi] = np.linspace(0.3, 1, fi)
    end = int(dur * SR)
    fade[max(0, end - fo):end] *= np.linspace(1, 0, min(fo, end))
    fade[end:] = 0
    mix *= fade
    peak = float(np.abs(mix).max()) or 1.0
    return (mix / peak * 0.9).astype(np.float32)[:int(dur * SR)]


def whoosh(length=0.42, seed=0, up=True):
    n = int(length * SR)
    noise = np.random.default_rng(seed).standard_normal(n).astype(np.float32)
    # sweep: blend a dark and a bright copy so the noise "moves" past the ear
    dark, bright = _lowpass(noise, 500), _highpass(noise, 2500)
    m = np.linspace(0, 1, n) if up else np.linspace(1, 0, n)
    x = dark * (1 - m) + bright * m * 0.6
    shape = np.sin(np.linspace(0, np.pi, n)) ** 2
    return (x * shape * 0.5).astype(np.float32)


def pop(seed=0):
    n = int(0.12 * SR)
    x = np.arange(n) / SR
    f = 700 + 500 * np.exp(-x * 40) + random.Random(seed).uniform(-60, 60)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x * 38) * 0.55).astype(np.float32)


def hit():
    n = int(0.6 * SR)
    x = np.arange(n) / SR
    boom = np.sin(2 * np.pi * (42 + 70 * np.exp(-x * 18)) * x) * np.exp(-x * 5.5)
    click = np.random.default_rng(7).standard_normal(n) * np.exp(-x * 120) * 0.25
    return (np.tanh(1.8 * (boom + click)) * 0.8).astype(np.float32)


def blip(seed=0):
    """Tiny two-note coin blip for the split-screen game (quiet, so it ticks along under the voice)."""
    n1, n2 = int(0.045 * SR), int(0.08 * SR)
    f1 = 1320 + random.Random(seed).choice([0, 0, 160, -120])
    x1, x2 = np.arange(n1) / SR, np.arange(n2) / SR
    # soft sine "tink" (Kieron 2026-11-25: subtle noise when it collects a coin), not a square-wave beep
    a = np.sin(2 * np.pi * f1 * x1) * 0.5 * np.exp(-x1 * 40)
    b = np.sin(2 * np.pi * f1 * 1.5 * x2) * 0.4 * np.exp(-x2 * 45)
    return _lowpass(np.concatenate([a, b]).astype(np.float32), 3500)


def chime():
    """Bright rising arpeggio for the moment the game hits its goal (the last word)."""
    out = np.zeros(int(1.1 * SR), np.float32)
    for i, semi in enumerate((0, 4, 7, 12)):
        n = int(0.7 * SR)
        x = np.arange(n) / SR
        f = _hz(84 + semi)
        tone = (np.sin(2 * np.pi * f * x) + 0.3 * np.sin(4 * np.pi * f * x)) * np.exp(-x * 5)
        _add(out, i * 0.07, tone.astype(np.float32) * 0.35)
    return out


def sfx_track(dur, cuts=(), cards=(), callouts=(), punches=(), game_events=(), goal=None, seed=0):
    """Cuts get a whoosh only in the fast opening (every cut would be noise); cards whoosh in,
    callouts pop, punch words land on a low hit. Times in seconds."""
    n = int(dur * SR)
    tr = np.zeros(n + SR, np.float32)
    # no whooshes on cuts or cards (Kieron 2026-11-25: "whoosh, whoosh... that's kind of annoying")
    for i, c in enumerate(callouts):
        _add(tr, c, pop(seed + i), 0.35)
    for c in punches:
        _add(tr, c, hit(), 0.75)
    last = -1.0
    for i, c in enumerate(sorted(game_events)):
        if c - last >= 0.3:   # the snake's late coins come several a second; a blip on each would be a buzz
            _add(tr, c, blip(seed + i), 0.1)
            last = c
    if goal is not None:
        _add(tr, goal, chime(), 0.45)
    return tr[:n]


def write_wav(x, path):
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ac", "1", "-ar", str(SR), "-i", "-", str(path)],
                   input=pcm.tobytes(), check=True)


def build(vid, dur, out_dir, **events):
    """Write <vid>_music.wav and <vid>_sfx.wav; returns their paths."""
    mpath, spath = out_dir / f"{vid}_music.wav", out_dir / f"{vid}_sfx.wav"
    write_wav(music_bed(vid, dur), mpath)
    write_wav(sfx_track(dur, seed=sum(map(ord, vid)), **events), spath)
    return mpath, spath


# How loud the background sits against the voice, measured only in the range a phone speaker plays (Kieron 30 Dec 2026:
# he couldn't hear any). Before this the bed was mostly bass and about 26 dB under the voice there, so it vanished.
BED_UNDER_VOICE = -15.0     # dB while he talks, music and scene sound together
BED_IN_GAPS = 5.0           # dB louder in the pauses


def read_audio(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def _levels(x, step):
    k = len(x) // step
    return np.sqrt(np.mean(x[:k * step].reshape(k, step) ** 2, axis=1) + 1e-12)


def background(vid, voice, dur, scenes, level=0.0):
    """Music plus scene sound for the whole video, already set against this voice's loudness and dipped under speech.
    level: dB up or down from the normal setting. Nothing here is ever silent before the last half second."""
    from .ambience import phone_band, track
    n = int(dur * SR)
    voice = np.pad(voice, (0, max(0, n - len(voice))))[:n]
    step = SR // 50
    lv = _levels(phone_band(voice), step)
    talking = lv > lv.max() * 0.08
    speech = float(np.sqrt(np.mean(lv[talking] ** 2)))
    music = np.pad(music_bed(vid, dur), (0, n))[:n]
    music = music / (float(np.sqrt(np.mean(phone_band(music) ** 2))) or 1.0)
    amb = track(vid, scenes, dur)
    bed = music * 0.7 + amb * 0.7                              # equal parts, together about 1.0
    # dip while the voice is talking: quick to duck, slower to come back
    want = np.where(talking, 0.0, BED_IN_GAPS)
    cur, curve = 0.0, np.empty(len(want), np.float32)
    for i, w in enumerate(want):
        cur += (w - cur) * (0.6 if w < cur else 0.12)
        curve[i] = cur
    db = np.interp(np.arange(n), np.arange(len(curve)) * step + step / 2, curve)
    bed = bed * speech * 10 ** ((BED_UNDER_VOICE + level + db) / 20)
    end = min(n, int(0.5 * SR))
    bed[-end:] *= np.linspace(1, 0.15, end)
    return bed.astype(np.float32)


def build_scored(vid, dur, out_dir, voice_path, scenes, cards=(), level=0.0, **events):
    """build(), with the background set against the real voice and following the story's scenes."""
    from .ambience import typing
    mpath, spath = out_dir / f"{vid}_music.wav", out_dir / f"{vid}_sfx.wav"
    write_wav(background(vid, read_audio(voice_path), dur, scenes, level), mpath)
    seed = sum(map(ord, vid))
    fx = sfx_track(dur, seed=seed, **events)
    for i, c in enumerate(cards):
        _add(fx, c + 0.1, typing(seed + i), 0.16)
    write_wav(fx, spath)
    return mpath, spath
