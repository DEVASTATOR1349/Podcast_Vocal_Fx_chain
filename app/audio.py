from __future__ import annotations

import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

from .presets import ENVIRONMENTS, PRESETS


def _db(value: float) -> float:
    return 20.0 * math.log10(max(value, 1e-12))


def analyze(audio: np.ndarray, sr: int) -> dict:
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    rms = float(np.sqrt(np.mean(audio * audio))) if audio.size else 0.0
    crest = _db(peak / max(rms, 1e-12))
    clipped = int(np.count_nonzero(np.abs(audio) >= 0.999))
    return {
        "duration_seconds": round(len(audio) / sr, 2),
        "sample_rate": sr,
        "peak_dbfs": round(_db(peak), 2),
        "rms_dbfs": round(_db(rms), 2),
        "crest_factor_db": round(crest, 2),
        "clipped_samples": clipped,
    }


def decode(path: Path, target_sr: int = 48000) -> tuple[np.ndarray, int]:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        decoded = Path(tmp.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(target_sr), "-c:a", "pcm_f32le", str(decoded)],
            check=True,
            capture_output=True,
        )
        audio, sr = sf.read(decoded, dtype="float32", always_2d=False)
        return np.asarray(audio, dtype=np.float64), sr
    finally:
        decoded.unlink(missing_ok=True)


def _sos_filter(audio: np.ndarray, sr: int, kind: str, frequency: float, q: float = 0.707) -> np.ndarray:
    if frequency >= sr * 0.48:
        return audio
    if kind == "highpass":
        sos = signal.butter(2, frequency, btype="highpass", fs=sr, output="sos")
        return signal.sosfilt(sos, audio)
    raise ValueError(kind)


def _peaking_eq(audio: np.ndarray, sr: int, frequency: float, gain_db: float, q: float) -> np.ndarray:
    if frequency >= sr * 0.48 or abs(gain_db) < 0.01:
        return audio
    a = 10 ** (gain_db / 40)
    w0 = 2 * np.pi * frequency / sr
    alpha = np.sin(w0) / (2 * q)
    b = np.array([1 + alpha * a, -2 * np.cos(w0), 1 - alpha * a])
    den = np.array([1 + alpha / a, -2 * np.cos(w0), 1 - alpha / a])
    return signal.lfilter(b / den[0], den / den[0], audio)


def _spectral_cleanup(audio: np.ndarray, sr: int, environment: str, strength: float) -> np.ndarray:
    """Conservative spectral attenuation; replaceable by SGMSE/WPE later."""
    nperseg = 2048
    noverlap = 1536
    _, _, spectrum = signal.stft(audio, fs=sr, nperseg=nperseg, noverlap=noverlap)
    magnitude = np.abs(spectrum)
    phase = np.exp(1j * np.angle(spectrum))
    noise = np.percentile(magnitude, 18 if environment == "outdoor" else 12, axis=1, keepdims=True)
    floor = 10 ** (-(4 + 10 * strength) / 20)
    mask = np.clip((magnitude - noise * (0.8 + strength)) / (magnitude + 1e-10), floor, 1.0)
    mask = signal.medfilt2d(mask, kernel_size=(3, 5))
    cleaned = magnitude * mask * phase
    _, result = signal.istft(cleaned, fs=sr, nperseg=nperseg, noverlap=noverlap)
    return result[: len(audio)]


def _deesser(audio: np.ndarray, sr: int, low_hz: float, high_hz: float, max_reduction_db: float) -> np.ndarray:
    high_hz = min(high_hz, sr * 0.47)
    sos = signal.butter(2, [low_hz, high_hz], btype="bandpass", fs=sr, output="sos")
    band = signal.sosfilt(sos, audio)
    envelope = signal.lfilter([0.02], [1, -0.98], np.abs(band))
    threshold = np.percentile(envelope, 82)
    activity = np.clip((envelope - threshold) / (threshold + 1e-9), 0, 1)
    reduction = 1 - activity * (1 - 10 ** (-max_reduction_db / 20))
    return audio - band * (1 - reduction)


def _compress(audio: np.ndarray, sr: int, ratio: float, target_gr_db: float, max_gr_db: float) -> tuple[np.ndarray, dict]:
    power = signal.lfilter([0.002], [1, -0.998], audio * audio)
    level_db = 10 * np.log10(np.maximum(power, 1e-12))
    active = level_db[level_db > np.percentile(level_db, 35)]
    reference = float(np.percentile(active, 72)) if active.size else -24.0
    threshold = reference - target_gr_db / max(1 - 1 / ratio, 0.01)
    desired = np.minimum(0.0, -(np.maximum(level_db - threshold, 0.0) * (1 - 1 / ratio)))
    desired = np.maximum(desired, -max_gr_db)
    attack = math.exp(-1 / (0.010 * sr))
    release_fast = math.exp(-1 / (0.080 * sr))
    release_slow = math.exp(-1 / (1.2 * sr))
    smoothed = np.zeros_like(desired)
    for i in range(1, len(desired)):
        if desired[i] < smoothed[i - 1]:
            coef = attack
        else:
            depth = min(abs(smoothed[i - 1]) / max(max_gr_db, 1), 1)
            coef = release_fast * (1 - depth) + release_slow * depth
        smoothed[i] = coef * smoothed[i - 1] + (1 - coef) * desired[i]
    gain = 10 ** (smoothed / 20)
    result = audio * gain
    return result, {
        "ratio": ratio,
        "threshold_dbfs": round(threshold, 2),
        "max_gain_reduction_db": round(float(-np.min(smoothed)), 2),
        "average_gain_reduction_db": round(float(-np.mean(smoothed)), 2),
    }


def process(input_path: Path, output_path: Path, report_path: Path, preset_name: str, environment: str, strength: float) -> dict:
    preset = PRESETS[preset_name]
    env = ENVIRONMENTS[environment]
    strength = float(np.clip(strength, 0, 1))
    audio, sr = decode(input_path)
    before = analyze(audio, sr)

    if environment == "outdoor":
        audio = _sos_filter(audio, sr, "highpass", max(95, preset["highpass_hz"]))
    else:
        audio = _sos_filter(audio, sr, "highpass", preset["highpass_hz"])
    cleanup_strength = env["dereverb_strength"] * strength
    cleaned = _spectral_cleanup(audio, sr, environment, cleanup_strength)
    audio = audio * (1 - cleanup_strength) + cleaned * cleanup_strength

    for frequency, gain_db, q in preset["eq"]:
        audio = _peaking_eq(audio, sr, frequency, gain_db * strength, q)
    if "deesser" in preset:
        audio = _deesser(audio, sr, **preset["deesser"])
    audio, compressor_report = _compress(audio, sr, **preset["compressor"])

    rms = np.sqrt(np.mean(audio * audio))
    target_rms = 10 ** (-20 / 20)
    audio *= min(target_rms / max(rms, 1e-9), 4.0)
    peak = np.max(np.abs(audio))
    peak_limit = 10 ** (-3 / 20)
    if peak > peak_limit:
        audio *= peak_limit / peak

    sf.write(output_path, audio.astype(np.float32), sr, subtype="PCM_24")
    report = {
        "preset": preset_name,
        "preset_label": preset["label"],
        "recording_environment": environment,
        "processing_strength": strength,
        "dereverb_backend": "conservative_spectral_v1",
        "dereverb_note": "Безопасный CPU baseline; это не нейросетевой SGMSE backend.",
        "input": before,
        "output": analyze(audio, sr),
        "compressor": compressor_report,
        "warnings": (["Во входе обнаружен clipping."] if before["clipped_samples"] else []),
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report

