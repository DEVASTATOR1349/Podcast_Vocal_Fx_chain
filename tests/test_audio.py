import numpy as np

from app.audio import _compress, _peaking_eq, analyze


def test_analysis_reports_expected_rms():
    audio = np.full(48000, 0.1)
    report = analyze(audio, 48000)
    assert report["rms_dbfs"] == -20.0
    assert report["duration_seconds"] == 1.0


def test_eq_preserves_shape_and_finite_values():
    audio = np.random.default_rng(42).normal(0, 0.05, 48000)
    result = _peaking_eq(audio, 48000, 3000, 2, 0.8)
    assert result.shape == audio.shape
    assert np.isfinite(result).all()


def test_compressor_limits_gain_reduction():
    t = np.arange(48000) / 48000
    audio = 0.8 * np.sin(2 * np.pi * 220 * t)
    result, report = _compress(audio, 48000, 3, 4, 6)
    assert result.shape == audio.shape
    assert report["max_gain_reduction_db"] <= 6.01

