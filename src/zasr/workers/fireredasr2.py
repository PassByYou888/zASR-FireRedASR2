# -*- coding: utf-8 -*-
"""FireRedASR2-AED adapter (PyTorch AED backend, offline local weights).

The worker owns one loaded ``fireredasr2s.fireredasr2.FireRedAsr2`` (AED)
instance and serves ``transcribe`` commands one at a time. Everything runs
offline from the local model directory: ``model.pth.tar``, ``cmvn.ark``,
``dict.txt`` and ``train_bpe1000.model`` are read from ``spec["model_dir"]``.

Audio is decoded locally with ``soundfile`` (with a torchaudio fallback) and
resampled to 16 kHz mono with ``scipy.signal.resample_poly``. The upstream
``FireRedAsr2`` loader accepts an in-memory ``(sample_rate, samples)`` tuple,
so no temporary WAV file is needed and any format supported by libsndfile
works.

Upstream code: https://github.com/FireRedTeam/FireRedASR2S
Model family:  FireRedASR2-AED (Chinese Mandarin + 20+ dialects/accents,
English and code-switching).

This release exposes the FireRedASR2-AED recognition module only. The
upstream FireRedASR2S system also ships FireRedVAD, FireRedLID and
FireRedPunc modules, but those weights are not part of this standalone
single-backend project.
"""

from __future__ import annotations

import math
import os
import sys
import time
import wave

_state = {}

DEFAULT_LANGS = ["auto", "zh", "en"]
# FireRedASR2-AED has no runtime language-prompt switch; these labels are
# accepted for zASR API compatibility and returned as a script hint.
LANG_ALIASES = {
    "zh": "zh",
    "cn": "zh",
    "chinese": "zh",
    "mandarin": "zh",
    "en": "en",
    "english": "en",
    "auto": "auto",
    "detect": "auto",
    "auto-detect": "auto",
}


def _audio_meta(path: str):
    """Return (duration_s, sample_rate, channels) using local decoders."""
    try:
        import soundfile as sf  # noqa: WPS433

        info = sf.info(path)
        return float(info.duration), int(info.samplerate), int(info.channels or 1)
    except Exception:  # noqa: BLE001
        pass
    try:
        with wave.open(path, "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate() or 1
            return frames / float(rate), int(rate), int(wf.getnchannels())
    except Exception:  # noqa: BLE001
        pass
    return 0.0, 0, 0


def _decode_audio(path: str):
    """Decode an audio file to a contiguous 16 kHz mono float32 numpy array."""
    import numpy as np  # noqa: WPS433

    last_error = None
    data = None
    sr = 0
    try:
        import soundfile as sf  # noqa: WPS433

        data, sr = sf.read(path, dtype="float32", always_2d=False)
    except Exception as exc:  # noqa: BLE001
        last_error = exc

    if data is None:
        try:
            import torchaudio  # noqa: WPS433

            waveform, sr = torchaudio.load(path)
            if waveform.ndim == 2:
                waveform = waveform.mean(dim=0)
            data = waveform.detach().cpu().numpy().astype(np.float32)
        except Exception as exc:  # noqa: BLE001
            last_error = exc

    if data is None:
        raise RuntimeError("cannot decode audio file %s: %s" % (path, last_error))

    data = np.asarray(data, dtype=np.float32)
    if data.ndim > 1:
        data = data.mean(axis=1)
    sr = int(sr or 0)
    if sr <= 0:
        raise RuntimeError("audio sample rate is unknown: %s" % path)

    target_sr = 16000
    if sr != target_sr:
        from scipy.signal import resample_poly  # noqa: WPS433

        g = math.gcd(target_sr, sr)
        data = resample_poly(data, target_sr // g, sr // g).astype(np.float32)
    # The upstream Kaldi fbank front end expects PCM16-scale amplitudes
    # (kaldiio.load_mat returns int16); libsndfile returns [-1, 1] floats.
    scaled = np.clip(np.round(data.astype(np.float64) * 32768.0), -32768, 32767).astype(np.int16)
    return np.ascontiguousarray(scaled), sr


def _vendor_path() -> str:
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    return os.path.join(root, "vendor")


def _resolve_device(requested: str):
    import torch  # noqa: WPS433

    requested = (requested or "auto").strip().lower()
    cuda_count = int(torch.cuda.device_count()) if torch.cuda.is_available() else 0
    if requested == "auto":
        return ("cuda" if cuda_count > 0 else "cpu"), cuda_count
    if requested.startswith("cuda") and cuda_count <= 0:
        raise RuntimeError(
            "CUDA device requested but torch.cuda.device_count() is 0; "
            "check the PyTorch CUDA installation or use ASR_DEVICE=cpu"
        )
    if requested.startswith("cuda"):
        return "cuda", cuda_count
    if requested == "cpu":
        return "cpu", cuda_count
    raise ValueError("unsupported ASR_DEVICE %r (use auto, cpu or cuda)" % requested)


def _resolve_dtype(spec):
    name = (os.environ.get("ASR_DTYPE") or spec.get("dtype") or "auto").strip().lower()
    if name in ("", "auto", "float32", "fp32"):
        return "float32", False
    if name in ("float16", "fp16", "half"):
        return "float16", True
    if name in ("bfloat16", "bf16"):
        raise ValueError("FireRedASR2-AED supports float32 or float16 only; bfloat16 is not supported")
    raise ValueError("unsupported ASR_DTYPE %r (use float32 or float16)" % name)


def init(spec, cfg):
    model_dir = spec.get("model_dir") or ""
    if not model_dir or not os.path.isdir(model_dir):
        raise FileNotFoundError("FireRedASR2-AED model directory not found: %s" % model_dir)

    vendor = _vendor_path()
    if vendor not in sys.path:
        sys.path.insert(0, vendor)

    import torch  # noqa: WPS433
    import fireredasr2s as _fr  # noqa: WPS433
    from fireredasr2s.fireredasr2 import FireRedAsr2, FireRedAsr2Config  # noqa: WPS433

    requested = os.environ.get("ASR_DEVICE") or spec.get("device") or "auto"
    device, cuda_count = _resolve_device(requested)
    dtype_name, use_half = _resolve_dtype(spec)
    use_gpu = device.startswith("cuda")

    beam_size = int(os.environ.get("ASR_BEAM_SIZE") or spec.get("beam_size") or 3)
    nbest = int(os.environ.get("ASR_NBEST") or spec.get("nbest") or 1)
    decode_max_len = int(os.environ.get("ASR_DECODE_MAX_LEN") or spec.get("decode_max_len") or 0)
    softmax_smoothing = float(os.environ.get("ASR_SOFTMAX_SMOOTHING") or spec.get("softmax_smoothing") or 1.25)
    length_penalty = float(os.environ.get("ASR_LENGTH_PENALTY") or spec.get("aed_length_penalty") or 0.6)
    eos_penalty = float(os.environ.get("ASR_EOS_PENALTY") or spec.get("eos_penalty") or 1.0)

    fr_cfg = FireRedAsr2Config(
        use_gpu=use_gpu,
        use_half=use_half,
        beam_size=beam_size,
        nbest=nbest,
        decode_max_len=decode_max_len,
        softmax_smoothing=softmax_smoothing,
        aed_length_penalty=length_penalty,
        eos_penalty=eos_penalty,
        return_timestamp=False,
    )
    t0 = time.time()
    model = FireRedAsr2.from_pretrained("aed", model_dir, fr_cfg)
    load_s = round(time.time() - t0, 3)

    try:
        runtime_python = sys.version.split()[0]
    except Exception:  # noqa: BLE001
        runtime_python = "unknown"

    cuda_name = ""
    if use_gpu and torch.cuda.is_available():
        try:
            cuda_name = torch.cuda.get_device_name(0)
        except Exception:  # noqa: BLE001
            cuda_name = ""

    languages = spec.get("languages") or list(DEFAULT_LANGS)
    if not isinstance(languages, list) or not languages:
        languages = list(DEFAULT_LANGS)
    for required in ("auto", "zh", "en"):
        if required not in languages:
            languages.insert(0, required)

    _state.update(
        {
            "model": model,
            "model_dir": os.path.abspath(model_dir),
            "device": device,
            "compute_type": dtype_name,
            "model_id": "fireredasr2-aed",
            "languages": list(languages),
            "beam_size": beam_size,
            "nbest": nbest,
            "max_decode_len": decode_max_len,
        }
    )
    return {
        "model_id": "fireredasr2-aed",
        "backend": "fireredasr2s.FireRedAsr2 (PyTorch AED)",
        "upstream_model": "FireRedTeam/FireRedASR2-AED",
        "runtime": "fireredasr2s %s / torch %s" % (
            getattr(_fr, "__version__", "unknown"),
            getattr(torch, "__version__", "unknown"),
        ),
        "runtime_python": runtime_python,
        "device": device,
        "compute_type": dtype_name,
        "cuda_device": cuda_name,
        "cuda_device_count": cuda_count,
        "languages": list(languages),
        "beam_size": beam_size,
        "features": ["mandarin", "chinese-dialects", "english", "code-switching", "aed"],
        "load_s": load_s,
        "notes": "Offline local AED weights only. FireRedVAD, FireRedLID and FireRedPunc are not included in this release.",
    }


def info():
    return {
        "model_id": _state.get("model_id", "fireredasr2-aed"),
        "device": _state.get("device", "unknown"),
        "compute_type": _state.get("compute_type", "unknown"),
        "languages": list(_state.get("languages") or []),
    }


def _language_hint(text: str, requested: str) -> str:
    cjk = 0
    latin = 0
    for ch in str(text or ""):
        code = ord(ch)
        if 0x4E00 <= code <= 0x9FFF or 0x3400 <= code <= 0x4DBF:
            cjk += 1
        elif "a" <= ch.lower() <= "z":
            latin += 1
    if cjk and latin:
        return "zh,en"
    if cjk:
        return "zh"
    if latin:
        return "en"
    return "" if requested == "auto" else requested


def transcribe(q):
    model = _state.get("model")
    if model is None:
        raise RuntimeError("FireRedASR2-AED model is not initialised")
    audio_path = os.path.abspath(str(q.get("audio_path") or ""))
    if not os.path.isfile(audio_path):
        raise FileNotFoundError("audio file not found: %s" % audio_path)

    language = str(q.get("language") or "auto").strip().lower()
    language = LANG_ALIASES.get(language, language)
    allowed = _state.get("languages") or list(DEFAULT_LANGS)
    if allowed and language not in allowed:
        raise ValueError("language %r is not supported (choose from: %s)" % (language, ", ".join(allowed)))
    use_itn = bool(q.get("use_itn", True))

    duration_s, src_sr, channels = _audio_meta(audio_path)
    t0 = time.perf_counter()
    audio_16k, decoded_sr = _decode_audio(audio_path)
    if duration_s <= 0.0:
        duration_s = len(audio_16k) / 16000.0
    # The upstream FireRedAsr2.transcribe() accepts in-memory (sr, samples)
    # tuples as well as wav paths. 16 kHz mono float32 is what the fbank
    # front end expects, so pass the already decoded array directly.
    results = model.transcribe(["utt"], [(16000, audio_16k)])
    elapsed_s = time.perf_counter() - t0
    first = results[0] if results else None
    raw = str((first or {}).get("text") or "").strip()
    conf = float((first or {}).get("confidence") or 0.0)
    detected = _language_hint(raw, language)
    rtf = elapsed_s / duration_s if duration_s > 0 else 0.0
    segments = [{"start": 0.0, "end": round(duration_s, 3), "text": raw}] if raw else []
    return {
        "text": raw,
        "raw_text": raw,
        "language": detected,
        "requested_language": language,
        "language_probability": 0.0,
        "confidence": round(conf, 4),
        "emotion": "",
        "event": "",
        "itn": use_itn,
        "tags": [],
        "segments": segments,
        "duration_s": round(duration_s, 3),
        "sample_rate": int(src_sr or decoded_sr or 16000),
        "channels": int(channels or 1),
        "elapsed_s": round(elapsed_s, 3),
        "rtf": round(rtf, 4),
        "device": _state.get("device", "unknown"),
        "compute_type": _state.get("compute_type", "unknown"),
        "audio_path": audio_path,
        "audio_bytes": os.path.getsize(audio_path),
    }