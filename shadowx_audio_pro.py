#!/usr/bin/env python3
"""ShadowX Audio Pro — bande-son pro 100 % locale, 0 €, aucun sample tiers.

Musique originale synthétisée en numpy (accords lounge/premium, basse douce,
arpège pincé, percussions feutrées) : aucune boucle, aucun sample, aucune
mélodie tierce — composition générée par ce code, donc libre de droits pour
ShadowX (à déclarer « synthèse originale ShadowX » au manifeste).
Mixage ffmpeg : ducking sidechain sous la voix, EQ présence + de-esser léger
+ compression douce + réverbe très légère, SFX synthétisés synchronisés aux
coupes/CTA, loudnorm 2 passes -14 LUFS / TP -1,5 dBTP.

Limite honnête voix : Edge TTS (shadowx_voice) = service Microsoft non
officiel ; l'usage commercial reste bloqué au manifeste droits (commercial
inconnu) tant qu'aucune voix licenciée ne le remplace. Ce module n'y change
rien : il optimise débit/ponctuation et réutilise les timings mot-à-mot.

Aucun module existant n'est modifié. Branchement v3 : voir AUDIO-PRO.md.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 48000
ROOT = Path(__file__).parent

# ------------------------------------------------------------ ambiances ---
# Accords en MIDI : (basse, [notes d'accord]). Progressions originales
# lounge/premium (7e/9e), 1 accord par mesure 4/4.
AMBIANCES = {
    "boutique-luxe": {           # Fmaj9 – Em7 – Dm9 – Cmaj9, feutré doré
        "bpm": 98, "swing": 0.04, "brightness": 0.55, "perc": 0.5,
        "arp_density": 0.85, "pad_gain": 0.16, "bass_gain": 0.30,
        "chords": [(41, [53, 57, 60, 64, 67]), (40, [52, 55, 59, 62]),
                   (38, [50, 53, 57, 60, 64]), (36, [48, 52, 55, 59, 62])],
        "desc": "Boutique luxe : lounge premium, arpège doré, basse ronde.",
    },
    "cafe": {                    # Am9 – D9 – Gmaj9 – Cmaj9, bossa douce
        "bpm": 92, "swing": 0.10, "brightness": 0.45, "perc": 0.8,
        "arp_density": 0.7, "pad_gain": 0.13, "bass_gain": 0.32,
        "chords": [(33, [57, 60, 64, 67, 71]), (38, [54, 57, 60, 64]),
                   (43, [55, 59, 62, 66, 69]), (36, [60, 64, 67, 71, 74])],
        "desc": "Café : bossa feutrée, shaker, arpège espacé.",
    },
    "salon": {                   # Cmaj9 – Am9 – Fmaj9 – G9, spa/salon beauté
        "bpm": 90, "swing": 0.0, "brightness": 0.65, "perc": 0.25,
        "arp_density": 0.6, "pad_gain": 0.20, "bass_gain": 0.24,
        "chords": [(36, [60, 64, 67, 71, 74]), (33, [57, 60, 64, 67, 71]),
                   (41, [53, 57, 60, 64, 67]), (43, [55, 59, 62, 65, 69])],
        "desc": "Salon beauté/spa : nappes larges, arpège cristallin lent.",
    },
    "dessin-anime": {            # C – G – Am – F, majeur sautillant enfant
        "bpm": 116, "swing": 0.06, "brightness": 0.9, "perc": 0.65,
        "arp_density": 1.0, "pad_gain": 0.07, "bass_gain": 0.26,
        "chords": [(36, [60, 64, 67, 72]), (43, [59, 62, 67, 71]),
                   (33, [57, 60, 64, 69]), (41, [53, 57, 60, 65])],
        "desc": "Dessin animé : majeur lumineux, arpège sautillant, "
                "percussion légère (pas d'ambiance café/bossa).",
    },    # --- 9 styles (25 déc. 2026) : 1 ambiance originale par style ---
    "clip-musical": {            # Am – F – C – G, pop entraînante
        "bpm": 124, "swing": 0.0, "brightness": 0.9, "perc": 0.9,
        "arp_density": 1.0, "pad_gain": 0.10, "bass_gain": 0.34,
        "chords": [(33, [57, 60, 64, 69]), (29, [53, 57, 60, 65]),
                   (36, [60, 64, 67, 72]), (31, [55, 59, 62, 67])],
        "desc": "Clip musical : pop 124 BPM, refrain dès 10 s.",
    },
    "pub-produit": {             # C – G – Am – F, punchy commercial
        "bpm": 112, "swing": 0.02, "brightness": 0.85, "perc": 0.8,
        "arp_density": 0.9, "pad_gain": 0.08, "bass_gain": 0.32,
        "chords": [(36, [60, 64, 67, 72]), (31, [55, 59, 62, 67]),
                   (33, [57, 60, 64, 69]), (29, [53, 57, 60, 65])],
        "desc": "Pub produit : punchy, produit dès 1 s, CTA net.",
    },
    "histoire-courte": {         # Dm9 – Bbmaj7 – F – C, narratif doux
        "bpm": 84, "swing": 0.05, "brightness": 0.5, "perc": 0.3,
        "arp_density": 0.6, "pad_gain": 0.20, "bass_gain": 0.24,
        "chords": [(38, [50, 53, 57, 60, 64]), (34, [58, 62, 65, 69]),
                   (29, [53, 57, 60, 65]), (36, [60, 64, 67, 71])],
        "desc": "Histoire courte : narratif, dialogues devant.",
    },
    "humour-manga": {            # C – A7 – Dm – G7, cartoon rapide
        "bpm": 132, "swing": 0.08, "brightness": 0.95, "perc": 0.85,
        "arp_density": 1.0, "pad_gain": 0.05, "bass_gain": 0.28,
        "chords": [(36, [60, 64, 67, 72]), (33, [57, 61, 64, 67]),
                   (38, [50, 53, 57, 62]), (31, [55, 59, 62, 65])],
        "desc": "Humour manga : rapide, chute synchronisée SFX.",
    },
    "tutoriel": {                # F – C – Dm – Bb, clair et régulier
        "bpm": 96, "swing": 0.0, "brightness": 0.65, "perc": 0.45,
        "arp_density": 0.7, "pad_gain": 0.12, "bass_gain": 0.26,
        "chords": [(29, [53, 57, 60, 65]), (36, [60, 64, 67, 72]),
                   (38, [50, 53, 57, 62]), (34, [58, 62, 65, 70])],
        "desc": "Tutoriel : régulier, voix devant, étapes lisibles.",
    },
    "vlog": {                    # G – D – Em – C, acoustique voyage
        "bpm": 100, "swing": 0.04, "brightness": 0.7, "perc": 0.55,
        "arp_density": 0.8, "pad_gain": 0.12, "bass_gain": 0.28,
        "chords": [(31, [55, 59, 62, 67]), (38, [50, 54, 57, 62]),
                   (40, [52, 55, 59, 64]), (36, [60, 64, 67, 72])],
        "desc": "Vlog : acoustique, face caméra, chapitres.",
    },
    "sketch-darija": {           # Dm – Bb – F – A7, comédie domestique
        "bpm": 104, "swing": 0.07, "brightness": 0.8, "perc": 0.75,
        "arp_density": 0.85, "pad_gain": 0.08, "bass_gain": 0.30,
        "chords": [(38, [50, 53, 57, 62]), (34, [58, 62, 65, 69]),
                   (29, [53, 57, 60, 65]), (33, [57, 61, 64, 67])],
        "desc": "Sketch darija : comédie légère originale, voix devant, chute nette.",
    },
    "melodrame-3d": {            # Am – F – Dm – E, telenovela mélancolique
        "bpm": 76, "swing": 0.0, "brightness": 0.45, "perc": 0.25,
        "arp_density": 0.55, "pad_gain": 0.22, "bass_gain": 0.26,
        "chords": [(33, [57, 60, 64, 69]), (29, [53, 57, 60, 65]),
                   (38, [50, 53, 57, 62]), (40, [52, 56, 59, 64])],
        "desc": "Mélodrame 3D : nappes mélancoliques originales, cliffhanger.",
    },
    "action": {                  # Em – C – D – B, tension percussive
        "bpm": 140, "swing": 0.0, "brightness": 0.85, "perc": 1.0,
        "arp_density": 1.0, "pad_gain": 0.06, "bass_gain": 0.40,
        "chords": [(40, [52, 55, 59, 64]), (36, [48, 52, 55, 60]),
                   (38, [50, 54, 57, 62]), (35, [47, 51, 54, 59])],
        "desc": "Action : 140 BPM percussif original, impacts synchronisés.",
    },
    # --- 10 styles ajoutés 25 déc. 2026 (équipe 4 agents) ---
    "horreur": {                 # Dm – Bb – Gm – A, tension feutrée
        "bpm": 64, "swing": 0.0, "brightness": 0.30, "perc": 0.20,
        "arp_density": 0.45, "pad_gain": 0.24, "bass_gain": 0.30,
        "chords": [(38, [50, 53, 57, 62]), (34, [46, 50, 53, 58]),
                   (31, [43, 46, 50, 55]), (33, [45, 49, 52, 57])],
        "desc": "Horreur : nappes sombres originales, sursaut sans gore.",
    },
    "romance": {                 # Fmaj9 – Am7 – Dm9 – Cmaj9, tendre
        "bpm": 80, "swing": 0.05, "brightness": 0.60, "perc": 0.35,
        "arp_density": 0.75, "pad_gain": 0.18, "bass_gain": 0.26,
        "chords": [(41, [53, 57, 60, 64, 67]), (33, [57, 60, 64, 67]),
                   (38, [50, 53, 57, 60, 64]), (36, [48, 52, 55, 59, 62])],
        "desc": "Romance : piano feutré original, dialogues devant.",
    },
    "sport": {                   # Em – G – D – A, drive stade
        "bpm": 140, "swing": 0.0, "brightness": 0.90, "perc": 1.0,
        "arp_density": 1.0, "pad_gain": 0.06, "bass_gain": 0.38,
        "chords": [(40, [52, 55, 59, 64]), (43, [55, 59, 62, 67]),
                   (38, [50, 54, 57, 62]), (33, [57, 61, 64, 69])],
        "desc": "Sport : 140 BPM original, exploit synchronisé.",
    },
    "voyage": {                  # C – Em – F – G, horizon lumineux
        "bpm": 104, "swing": 0.04, "brightness": 0.80, "perc": 0.60,
        "arp_density": 0.85, "pad_gain": 0.12, "bass_gain": 0.28,
        "chords": [(36, [60, 64, 67, 72]), (40, [52, 55, 59, 64]),
                   (41, [53, 57, 60, 65]), (43, [55, 59, 62, 67])],
        "desc": "Voyage : arpège horizon original, lieux nommés.",
    },
    "cuisine": {                 # G – C – Am – D, marché chaleureux
        "bpm": 102, "swing": 0.08, "brightness": 0.85, "perc": 0.70,
        "arp_density": 0.85, "pad_gain": 0.08, "bass_gain": 0.30,
        "chords": [(43, [55, 59, 62, 67]), (36, [60, 64, 67, 72]),
                   (33, [57, 60, 64, 69]), (38, [50, 54, 57, 62])],
        "desc": "Cuisine : groove marché original, étapes lisibles.",
    },
    "education": {               # C – Am – F – G, clair et posé
        "bpm": 88, "swing": 0.0, "brightness": 0.70, "perc": 0.40,
        "arp_density": 0.70, "pad_gain": 0.14, "bass_gain": 0.24,
        "chords": [(36, [60, 64, 67, 72]), (33, [57, 60, 64, 69]),
                   (41, [53, 57, 60, 65]), (43, [55, 59, 62, 67])],
        "desc": "Éducation : posé, question et correction devant.",
    },
    "news": {                    # Am – Em – F – E, plateau neutre
        "bpm": 112, "swing": 0.0, "brightness": 0.65, "perc": 0.65,
        "arp_density": 0.80, "pad_gain": 0.08, "bass_gain": 0.30,
        "chords": [(33, [57, 60, 64, 69]), (40, [52, 55, 59, 64]),
                   (41, [53, 57, 60, 65]), (40, [52, 56, 59, 64])],
        "desc": "News : plateau neutre original, faits sourcés devant.",
    },
    "gaming": {                  # Am – C – G – Em, chiptune original
        "bpm": 140, "swing": 0.0, "brightness": 0.95, "perc": 0.90,
        "arp_density": 1.0, "pad_gain": 0.05, "bass_gain": 0.36,
        "chords": [(33, [57, 60, 64, 69, 72]), (36, [60, 64, 67, 72]),
                   (43, [55, 59, 62, 67]), (40, [52, 55, 59, 64])],
        "desc": "Gaming : chiptune original, aucun son de jeu existant.",
    },
    "animaux": {                 # G – Em – C – D, prairie douce
        "bpm": 100, "swing": 0.06, "brightness": 0.85, "perc": 0.55,
        "arp_density": 0.85, "pad_gain": 0.10, "bass_gain": 0.26,
        "chords": [(43, [55, 59, 62, 67]), (40, [52, 55, 59, 64]),
                   (36, [60, 64, 67, 72]), (38, [50, 54, 57, 62])],
        "desc": "Animaux : prairie douce originale, bien-être d'abord.",
    },
    "ninja": {                   # Dm – Bb – F – A, tension shonen
        "bpm": 140, "swing": 0.0, "brightness": 0.85, "perc": 1.0,
        "arp_density": 1.0, "pad_gain": 0.06, "bass_gain": 0.38,
        "chords": [(38, [50, 53, 57, 62]), (34, [46, 50, 53, 58]),
                   (41, [53, 57, 60, 65]), (33, [57, 61, 64, 69])],
        "desc": "Ninja : tension percussive originale, duel synchronisé.",
    },
    "animation-ninja": {         # Em – C – G – D, opening shonen original
        "bpm": 148, "swing": 0.0, "brightness": 0.92, "perc": 1.0,
        "arp_density": 1.0, "pad_gain": 0.05, "bass_gain": 0.38,
        "chords": [(40, [52, 55, 59, 64]), (36, [48, 52, 55, 60]),
                   (43, [55, 59, 62, 67]), (38, [50, 54, 57, 62])],
        "desc": "Animation ninja : opening 148 BPM original, duel sakuga synchronisé.",
    },
    "qardouch": {                # Dm – Bb – F – A7, ping-pong comique
        "bpm": 104, "swing": 0.08, "brightness": 0.82, "perc": 0.78,
        "arp_density": 0.88, "pad_gain": 0.08, "bass_gain": 0.30,
        "chords": [(38, [50, 53, 57, 62]), (34, [58, 62, 65, 69]),
                   (29, [53, 57, 60, 65]), (33, [57, 61, 64, 67])],
        "desc": "قردوش : comédie darija originale, voix devant, chute boucle.",
    },
    "motivation": {              # Am – F – C – G, crescendo aube
        "bpm": 116, "swing": 0.0, "brightness": 0.85, "perc": 0.80,
        "arp_density": 0.95, "pad_gain": 0.10, "bass_gain": 0.34,
        "chords": [(33, [57, 60, 64, 69]), (41, [53, 57, 60, 65]),
                   (36, [60, 64, 67, 72]), (43, [55, 59, 62, 67])],
        "desc": "Motivation : crescendo original, action concrète.",
    },
}
# Motif d'arpège (indices dans l'accord, 8 croches/mesure, -1 = silence).
_ARP = [0, 2, 4, 3, 1, 3, 4, 2]


def _freq(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def _env(n: int, attack: float, release: float, sr: int = SR) -> np.ndarray:
    e = np.ones(n)
    a, r = int(attack * sr), int(release * sr)
    if a > 0:
        e[:a] = np.linspace(0, 1, a) ** 1.5
    if r > 0:
        e[-r:] *= np.linspace(1, 0, r) ** 1.5
    return e


def _onepole(x: np.ndarray, cutoff: float, sr: int = SR) -> np.ndarray:
    """Passe-bas 1 pôle (vectorisé par blocs via lfilter maison simple)."""
    a = 1 - math.exp(-2 * math.pi * cutoff / sr)
    y = np.empty_like(x)
    acc = 0.0
    # boucle python sur blocs décimés serait lente : on utilise la forme
    # fermée par FFT pour un passe-bas doux équivalent (phase nulle).
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / sr)
    spec *= 1.0 / (1.0 + (f / cutoff) ** 2)
    return np.fft.irfft(spec, len(x))


def _tone(midi, dur, gain, kind="pluck", sr=SR):
    n = max(1, int(dur * sr))
    t = np.arange(n) / sr
    f = _freq(midi)
    if kind == "pad":      # triangle doux = harmoniques impaires décroissantes
        y = sum(np.sin(2 * np.pi * f * k * t) / k ** 2 for k in (1, 3, 5))
        y *= _env(n, 0.35, 0.45, sr)
    elif kind == "bass":   # ronde : fondamentale + octave feutrée
        y = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t)
        y *= np.exp(-t * 2.2) * _env(n, 0.008, 0.05, sr)
    else:                  # pluck : pincé, décroissance exponentielle
        y = (np.sin(2 * np.pi * f * t) + 0.45 * np.sin(4 * np.pi * f * t)
             + 0.18 * np.sin(6 * np.pi * f * t))
        y *= np.exp(-t * 5.5) * _env(n, 0.004, 0.03, sr)
    return (gain * y).astype(np.float64)


def _add(buf: np.ndarray, sig: np.ndarray, start_s: float, pan: float = 0.0):
    """Ajoute sig (mono) en stéréo, pan -1..1, en bouclant (wrap) : c'est ce
    qui rend la boucle sans clic — les queues qui dépassent reviennent au
    début, exactement comme à la lecture en boucle."""
    n = len(buf)
    i0 = int(round(start_s * SR)) % n
    gl = math.cos((pan + 1) * math.pi / 4)
    gr = math.sin((pan + 1) * math.pi / 4)
    idx = (i0 + np.arange(len(sig))) % n
    buf[idx, 0] += sig * gl
    buf[idx, 1] += sig * gr


def render_music(ambiance: str = "boutique-luxe", bars: int = 4,
                 seed: int = 7, bpm_override: float | None = None) -> tuple[np.ndarray, dict]:
    """Musique originale bouclable sans clic. Retourne (stéréo float64, meta).
    Déterministe à seed fixe (cache-able par hash des paramètres)."""
    if ambiance not in AMBIANCES:
        raise ValueError(f"ambiance inconnue: {ambiance} ({sorted(AMBIANCES)})")
    a = dict(AMBIANCES[ambiance])
    if bpm_override:
        a["bpm"] = bpm_override
    beat = 60.0 / a["bpm"]
    bar = 4 * beat
    total = bars * bar
    buf = np.zeros((int(round(total * SR)), 2))
    rng = np.random.default_rng(seed)
    chords = a["chords"]
    for b in range(bars):
        bass_midi, notes = chords[b % len(chords)]
        t0 = b * bar
        # Nappe : accord entier, légèrement désaccordé L/R via pan alterné.
        for j, m in enumerate(notes):
            _add(buf, _tone(m, bar + 0.4, a["pad_gain"] / len(notes), "pad"),
                 t0, pan=-0.35 + 0.7 * j / max(1, len(notes) - 1))
        # Basse douce : temps 1, syncope 2.5, quinte temps 4 (lounge).
        for bt, dm, g in [(0, 0, 1.0), (1.5, 12, 0.45), (2, 0, 0.8),
                          (3, 7, 0.6), (3.5, 12, 0.35)]:
            _add(buf, _tone(bass_midi + dm, beat * 0.95, a["bass_gain"] * g,
                            "bass"), t0 + bt * beat)
        # Arpège pincé en croches swingées, densité par ambiance.
        for e in range(8):
            if rng.random() > a["arp_density"]:
                continue
            idx = _ARP[e] % len(notes)
            m = notes[idx] + (12 if e in (2, 6) else 0)
            swing = a["swing"] * beat if e % 2 else 0.0
            _add(buf, _tone(m, beat * 0.9, 0.11, "pluck"),
                 t0 + e * beat / 2 + swing, pan=-0.4 if e % 2 else 0.4)
        # Percussions feutrées : kick doux 1/3, shaker croches, hat contretemps.
        for bt in (0, 2):
            n = int(0.16 * SR); t = np.arange(n) / SR
            kick = np.sin(2 * np.pi * (95 - 45 * t / 0.16) * t) * np.exp(-t * 22)
            _add(buf, 0.20 * a["perc"] * kick, t0 + bt * beat)
        for e in range(8):
            n = int(0.05 * SR)
            noise = rng.standard_normal(n) * _env(n, 0.01, 0.04)
            hp = np.diff(noise, prepend=0)          # passe-haut grossier
            g = (0.028 if e % 2 else 0.014) * a["perc"]
            _add(buf, g * hp, t0 + e * beat / 2 + (a["swing"] * beat if e % 2 else 0),
                 pan=0.25 if e % 2 else -0.25)
    # Écho pincé (croche pointée, feedback faible) + douceur haut du spectre.
    delay = int(0.75 * beat * SR)
    echo = np.roll(buf, delay, axis=0) * 0.16 + np.roll(buf, 2 * delay, axis=0) * 0.06
    buf = buf + echo
    cut = 2600 + 4200 * a["brightness"]
    buf[:, 0] = _onepole(buf[:, 0], cut)
    buf[:, 1] = _onepole(buf[:, 1], cut)
    peak = np.max(np.abs(buf)) or 1.0
    buf *= 0.72 / peak                     # crête -2,9 dBFS, tête pour le mix
    meta = {"ambiance": ambiance, "bpm": a["bpm"], "bars": bars,
            "duration_s": round(total, 4), "beat_s": round(beat, 4),
            "seed": seed, "source": "synthèse originale ShadowX (numpy)",
            "license": "propre ShadowX, libre de droits", "commercial": True}
    return buf, meta


def write_wav(path, buf: np.ndarray, sr: int = SR) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(buf, -1, 1)
    pcm = (pcm * 32767).astype("<i2")
    if pcm.ndim == 1:
        pcm = pcm[:, None]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(pcm.shape[1]); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return path


def music_wav(path, ambiance="boutique-luxe", duration_s=30.0, seed=7, bpm_override=None):
    """Boucle propre étendue à duration_s (mesures entières, fondu de sortie
    0,7 s pour une fin de vidéo, pas de clic)."""
    a = AMBIANCES[ambiance]
    bar = 240.0 / (bpm_override or a["bpm"])
    bars = max(1, math.ceil(duration_s / bar))
    buf, meta = render_music(ambiance, bars=bars, seed=seed, bpm_override=bpm_override)
    n = int(round(duration_s * SR))
    if len(buf) < n:
        buf = np.tile(buf, (math.ceil(n / len(buf)), 1))
    buf = buf[:n].copy()
    fade = int(0.7 * SR)
    buf[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.5
    meta.update({"duration_s": duration_s, "bars_rendered": bars})
    return write_wav(path, buf), meta


# ------------------------------------------------------------------- SFX ---
def synth_sfx(name: str, seed: int = 3) -> np.ndarray:
    """SFX 100 % synthétisés (stéréo). whoosh/pop/chime/sting/tick/sparkle."""
    rng = np.random.default_rng(seed)
    if name == "whoosh":                    # bruit filtré qui monte/descend
        n = int(0.45 * SR); t = np.arange(n) / SR
        noise = rng.standard_normal(n)
        # passe-bas à coupure balayée, par segments FFT
        y = np.zeros(n); seg = n // 12
        for i in range(12):
            cut = 500 + 3800 * math.sin(math.pi * (i + 0.5) / 12)
            s = noise[i * seg:(i + 1) * seg]
            spec = np.fft.rfft(s); f = np.fft.rfftfreq(len(s), 1 / SR)
            y[i * seg:(i + 1) * seg] = np.fft.irfft(
                spec / (1 + (f / cut) ** 2), len(s))
        y *= np.sin(math.pi * t / 0.45) ** 1.5
        mono = 0.5 * y / (np.max(np.abs(y)) or 1)
    elif name == "pop":                     # badge prix : pitch drop rond
        n = int(0.16 * SR); t = np.arange(n) / SR
        f = 820 * np.exp(-t * 9) + 260
        ph = 2 * np.pi * np.cumsum(f) / SR
        mono = 0.55 * np.sin(ph) * np.exp(-t * 16) * _env(n, 0.003, 0.02)
    elif name in ("chime", "sting", "sparkle"):
        notes = {"chime": [88, 93], "sting": [77, 81, 84, 89],
                 "sparkle": [93, 96, 100]}[name]   # sting = accord F majeur
        dur = 1.4 if name == "sting" else 0.9
        mono = np.zeros(int(dur * SR))
        for i, m in enumerate(notes):
            bell = _tone(m, dur, 0.20, "pluck")
            bell = bell * np.exp(-np.arange(len(bell)) / SR * 1.8)
            off = int(i * 0.09 * SR)
            mono[off:off + len(bell)] += bell[:len(mono) - off]
        mono *= 0.8 / (np.max(np.abs(mono)) or 1)
    elif name == "tick":
        n = int(0.05 * SR); t = np.arange(n) / SR
        mono = 0.3 * np.sin(2 * np.pi * 1900 * t) * np.exp(-t * 90)
    else:
        raise ValueError(f"sfx inconnu: {name}")
    return np.column_stack([mono, mono])


# SFX du catalogue existant (MIT) utilisables en alternative, par rôle.
SFX_CATALOG_MAP = {"transition": "whoosh_low", "prix": "pop",
                   "cta": "ding", "fin": "sparkle", "hook": "riser"}


def plan_sfx(scenes: list[dict], total_s: float) -> list[dict]:
    """Événements SFX synchronisés : hook dès 0 s, whoosh doux avant chaque
    coupe, pop sur le prix, chime CTA, sting marque en fin. Gains sobres."""
    events = [{"t": 0.0, "sfx": "sting", "gain_db": -13, "role": "hook"}]
    for i, s in enumerate(scenes):
        start, role = float(s.get("start", 0)), s.get("role", "")
        if i > 0:
            events.append({"t": max(0.0, start - 0.22), "sfx": "whoosh",
                           "gain_db": -19, "role": "transition"})
        if role == "prix":
            events.append({"t": start + 0.05, "sfx": "pop",
                           "gain_db": -10, "role": "prix"})
        if role in ("fin", "cta"):
            events.append({"t": start + 0.05, "sfx": "chime",
                           "gain_db": -12, "role": "cta"})
    events.append({"t": max(0.0, total_s - 1.45), "sfx": "sting",
                   "gain_db": -11, "role": "fin"})
    return sorted(events, key=lambda e: e["t"])


# ----------------------------------------------------------------- rythme --
def beat_times(bpm: float, duration_s: float, offset: float = 0.0) -> list[float]:
    beat = 60.0 / bpm
    return [round(offset + i * beat, 4)
            for i in range(int((duration_s - offset) / beat) + 1)]


def snap_cuts(cuts: list[float], bpm: float, tol: float = 0.16, subdiv: int = 1) -> list[dict]:
    """Cale les coupes sur le beat le plus proche (tolérance), sinon garde
    la coupe et le signale — jamais de déplacement sauvage."""
    beat = 60.0 / bpm / subdiv
    out = []
    for c in cuts:
        snapped = round(c / beat) * beat
        ok = abs(snapped - c) <= tol
        out.append({"cut": c, "snapped": round(snapped, 4) if ok else c,
                    "delta_s": round((snapped - c) if ok else 0.0, 4),
                    "on_beat": ok})
    return out


def fit_bpm(cuts: list[float], lo: float = 90.0, hi: float = 105.0,
            subdiv: int = 2) -> dict:
    """Tempo (90-105) qui aligne au mieux des coupes EXISTANTES sur la grille
    (croches par défaut) : on adapte la musique au montage, pas l'inverse,
    quand la vidéo est déjà rendue. Pour un montage neuf, préférer
    snap_cuts() sur les durées de scènes avant rendu."""
    best = None
    bpm = lo
    while bpm <= hi + 1e-9:
        grid = 60.0 / bpm / subdiv
        errs = [abs(c - round(c / grid) * grid) for c in cuts]
        score = (sum(errs) / len(errs), max(errs))
        if best is None or score < best[0]:
            best = (score, round(bpm, 1), [round(e, 3) for e in errs])
        bpm += 0.1
    return {"bpm": best[1], "subdiv": subdiv, "max_err_s": round(best[0][1], 3),
            "mean_err_s": round(best[0][0], 3), "errs_s": best[2]}


def max_silence_gap(path, thresh_db: float = -50.0) -> float:
    """Plus long silence (s) sous thresh_db, mesuré en numpy après décodage."""
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000",
         "-f", "s16le", "-"])
    x = np.abs(np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768)
    win = 160                                # fenêtres de 10 ms
    n = len(x) // win
    if n == 0:
        return 0.0
    rms = np.sqrt((x[:n * win].reshape(n, win) ** 2).mean(axis=1))
    quiet = rms < 10 ** (thresh_db / 20)
    best = cur = 0
    for q in quiet:
        cur = cur + 1 if q else 0
        best = max(best, cur)
    return round(best * win / 16000, 3)


# ------------------------------------------------------------------ voix ---
# Réglages Edge optimisés par rôle/langue : débit vif mais intelligible,
# hook plus énergique, prix/CTA plus posés (chiffres et URL compris).
EDGE_PRESETS = {
    "fr": {"base": {"rate": "+12%", "pitch": "+2Hz"},
           "hook": {"rate": "+18%", "pitch": "+4Hz"},
           "prix": {"rate": "+4%", "pitch": "0Hz"},
           "cta": {"rate": "+8%", "pitch": "+2Hz"}},
    "ar": {"base": {"rate": "+8%", "pitch": "+2Hz"},
           "hook": {"rate": "+14%", "pitch": "+4Hz"},
           "prix": {"rate": "+2%", "pitch": "0Hz"},
           "cta": {"rate": "+6%", "pitch": "+2Hz"}},
    "en": {"base": {"rate": "+10%", "pitch": "+2Hz"},
           "hook": {"rate": "+16%", "pitch": "+4Hz"},
           "prix": {"rate": "+4%", "pitch": "0Hz"},
           "cta": {"rate": "+8%", "pitch": "+2Hz"}},
}


def prepare_voice_text(text: str, lang: str = "fr") -> str:
    """Ponctuation = intonation Edge : tirets -> virgules (pause courte),
    montants parlés, point final garanti, espaces normalisés."""
    t = " ".join(str(text).split())
    t = t.replace(" — ", ", ").replace(" – ", ", ").replace("...", ".")
    if lang == "fr":
        t = re.sub(r"\bDH\b", "dirhams", t)
        t = re.sub(r"(\d)\s*h\b", r"\1 heures", t)
        t = t.replace("QR code", "QR code")
    if t and t[-1] not in ".!?…":
        t += "."
    return t


def offset_words(words: list[dict], offset_s: float) -> list[dict]:
    """Timings mot-à-mot (shadowx_voice) recalés sur la timeline globale."""
    return [{"text": w["text"], "start": round(w["start"] + offset_s, 3),
             "end": round(w["end"] + offset_s, 3)} for w in words]


def global_word_subtitles(segments: list[tuple[list[dict], float]]):
    """segments: [(words, offset)] -> (SRT, ASS) mot-à-mot globaux, via les
    formateurs existants de shadowx_voice (aucune duplication)."""
    from shadowx_voice import words_to_ass, words_to_srt
    words = [w for ws, off in segments for w in offset_words(ws, off)]
    words.sort(key=lambda w: w["start"])
    return words_to_srt(words), words_to_ass(words)


# ---------------------------------------------------------------- mixage ---
VOICE_CHAIN = ("aresample=48000,highpass=f=75,"
               "equalizer=f=3200:width_type=o:width=1.2:g=2.2,"   # présence
               "equalizer=f=180:width_type=o:width=1:g=-1.5,"     # boue
               "deesser=i=0.35:m=0.5:f=0.5,"                      # sifflantes
               "acompressor=threshold=-19dB:ratio=3:attack=6:release=140:makeup=2dB,"
               "aecho=0.85:0.22:42:0.10")                         # réverbe légère


def measure_loudness(path) -> dict:
    """loudnorm print_format=json (stderr, sans -v error : leçon AGENTS)."""
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-af",
         "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        raise RuntimeError(f"loudnorm illisible pour {path}: {r.stderr[-400:]}")
    d = json.loads(m.group(0))
    return {"I": float(d["input_i"]), "TP": float(d["input_tp"]),
            "LRA": float(d["input_lra"]), "thresh": float(d["input_thresh"]),
            "offset": float(d["target_offset"])}


def build_soundtrack(voice_segments, scenes, duration_s, out_wav,
                     ambiance="boutique-luxe", seed=7,
                     music_gain_db=-9.0, sfx_events=None, bpm_override=None) -> dict:
    """Bande-son complète : musique originale duckée sous la voix traitée,
    SFX synchronisés, loudnorm 2 passes -14 LUFS / TP -1,5.
    voice_segments: [(chemin_mp3_ou_wav, start_s)]."""
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    events = sfx_events if sfx_events is not None else plan_sfx(scenes, duration_s)
    with tempfile.TemporaryDirectory(prefix="sx-audio-") as td:
        td = Path(td)
        music, meta = music_wav(td / "musique.wav", ambiance, duration_s, seed, bpm_override)
        inputs = ["-i", str(music)]
        for p, _ in voice_segments:
            inputs += ["-i", str(p)]
        sfx_files = {}
        for ev in events:
            if ev["sfx"] not in sfx_files:
                sfx_files[ev["sfx"]] = write_wav(
                    td / f"sfx-{ev['sfx']}.wav", synth_sfx(ev["sfx"]))
            inputs += ["-i", str(sfx_files[ev["sfx"]])]
        filt, vlabels = [], []
        for i, (_, start) in enumerate(voice_segments):
            d = int(round(start * 1000))
            filt.append(f"[{1 + i}:a]{VOICE_CHAIN},adelay={d}|{d}[vv{i}]")
            vlabels.append(f"[vv{i}]")
        if vlabels:
            filt.append("".join(vlabels) +
                        f"amix=inputs={len(vlabels)}:duration=longest:"
                        f"normalize=0[voix]")
        else:
            filt.append("anullsrc=r=48000:cl=stereo[voix]")
        # Ducking : musique baissée ~-7 dB sous la voix (sidechain).
        filt.append(f"[0:a]volume={music_gain_db}dB,aresample=48000[mus]")
        filt.append("[voix]asplit=2[voix_mix][voix_sc]")
        filt.append("[mus][voix_sc]sidechaincompress=threshold=0.02:ratio=6:"
                    "attack=15:release=350:makeup=1[aduck]")
        labels = ["[aduck]", "[voix_mix]"]
        base = 1 + len(voice_segments)
        for j, ev in enumerate(events):
            d = int(round(ev["t"] * 1000))
            filt.append(f"[{base + j}:a]aresample=48000,"
                        f"volume={ev['gain_db']}dB,adelay={d}|{d}[sfx{j}]")
            labels.append(f"[sfx{j}]")
        filt.append("".join(labels) +
                    f"amix=inputs={len(labels)}:duration=longest:normalize=0,"
                    f"apad=whole_dur={duration_s},atrim=0:{duration_s}[premix]")
        premix = td / "premix.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs,
                        "-filter_complex", ";".join(filt), "-map", "[premix]",
                        "-ar", "48000", "-ac", "2", str(premix)], check=True)
        # Loudnorm 2 passes : mesure puis application linéaire si possible.
        m = measure_loudness(premix)
        ln = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['I']}:"
              f"measured_TP={m['TP']}:measured_LRA={m['LRA']}:"
              f"measured_thresh={m['thresh']}:offset={m['offset']}:linear=true")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(premix),
                        "-af", ln + ",aresample=48000", "-ar", "48000",
                        "-ac", "2", str(out_wav)], check=True)
    final = measure_loudness(out_wav)
    return {"out": str(out_wav), "music": meta, "sfx_events": events,
            "premix_loudness": m, "loudness": final,
            "max_silence_s": max_silence_gap(out_wav),
            "ducking": "sidechaincompress threshold=0.02 ratio=6 attack=15ms release=350ms",
            "voice_chain": VOICE_CHAIN}


def probe_durations(path) -> dict:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height,duration", "-of", "json", str(path)])
    d = json.loads(out)
    res = {}
    for s in d["streams"]:
        res[s["codec_type"]] = float(s["duration"])
        if s["codec_type"] == "video":
            res["width"], res["height"] = s["width"], s["height"]
    if "video" in res and "audio" in res:
        res["ecart_av_s"] = round(abs(res["video"] - res["audio"]), 4)
    return res


def render_demo(video_in, storyboard, voice_files, out_mp4,
                ambiance="boutique-luxe", voice_offset=0.3, fit_tempo=True) -> dict:
    """Remplace la bande-son d'une vidéo existante (image copiée telle
    quelle, aucun ré-encodage vidéo) par la bande-son pro."""
    scenes = storyboard["scenes"]
    total = float(storyboard["duration_s"])
    segments = [(p, float(s["start"]) + voice_offset)
                for p, s in zip(voice_files, scenes)]
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    wav = out_mp4.with_suffix(".wav")
    fit = fit_bpm([s["start"] for s in scenes[1:]]) if fit_tempo else None
    report = build_soundtrack(segments, scenes, total, wav, ambiance,
                              bpm_override=fit["bpm"] if fit else None)
    report["tempo_fit"] = fit
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video_in),
                    "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-t", str(total),
                    "-movflags", "+faststart", str(out_mp4)], check=True)
    report.update({"video_in": str(video_in), "out_mp4": str(out_mp4),
                   "probe": probe_durations(out_mp4),
                   "loudness_mp4": measure_loudness(out_mp4),
                   "max_silence_mp4_s": max_silence_gap(out_mp4),
                   "cuts_on_beat": snap_cuts(
                       [s["start"] for s in scenes[1:]],
                       fit["bpm"] if fit else AMBIANCES[ambiance]["bpm"],
                       subdiv=2)})
    return report


def cache_key_audio(ambiance, duration_s, seed=7) -> str:
    """Clé de cache musique (même esprit que shadowx_pro.cache_key)."""
    raw = json.dumps({"ambiance": ambiance, "dur": duration_s, "seed": seed,
                      "v": 1}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="ShadowX Audio Pro (0 €, local)")
    p.add_argument("--ambiance", default="boutique-luxe", choices=sorted(AMBIANCES))
    p.add_argument("--music", help="écrire une boucle musique WAV")
    p.add_argument("--duration", type=float, default=30.0)
    p.add_argument("--demo-boutique", action="store_true",
                   help="démo sur la vidéo boutique v2 existante")
    a = p.parse_args()
    if a.music:
        path, meta = music_wav(a.music, a.ambiance, a.duration)
        print(json.dumps({"out": str(path), **meta}, ensure_ascii=False, indent=1))
    if a.demo_boutique:
        src_dir = ROOT / "exports" / "metier-boutique-v2"
        sb = json.loads((src_dir / "storyboard-v2.json").read_text())
        voices = []
        for i in range(1, 9):       # un mp3 par scène (le plus récent)
            cands = sorted(src_dir.glob(f"voix-v2-{i}-*.mp3"),
                           key=lambda p: p.stat().st_mtime)
            voices.append(cands[-1])
        out = ROOT / "exports" / "audio-demo" / "audio-boutique-demo-9x16.mp4"
        rep = render_demo(src_dir / "metier-boutique_ecommerce-fr-9x16-v2.mp4",
                          sb, voices, out, a.ambiance)
        (out.parent / "rapport-audio-demo.json").write_text(
            json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: rep[k] for k in
                          ("out_mp4", "probe", "loudness_mp4",
                           "max_silence_mp4_s", "cuts_on_beat")},
                         ensure_ascii=False, indent=1))
