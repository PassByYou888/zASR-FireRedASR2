# Models

zASR-FireRedASR2 contains exactly one speech-recognition backend: FireRedASR2-AED, served by the `fireredasr2-aed` model id through the vendored `fireredasr2s` AED inference code under `vendor/fireredasr2s/`.

## Upstream and download sources

- **Upstream project:** FireRedASR2S, Alibaba FireRed team, https://github.com/FireRedTeam/FireRedASR2S
- **Upstream model:** `FireRedTeam/FireRedASR2-AED`, https://huggingface.co/FireRedTeam/FireRedASR2-AED
- **Default download mirror:** https://www.modelscope.cn/models/PassByYou888/FireRedASR2-AED
- **Inference runtime:** vendored `fireredasr2s` AED code on PyTorch. The repository was tested with torch 2.10.0+cu126 and transformers 5.1.0 in the worker environment.
- **Included capability:** FireRedASR2-AED speech recognition for Mandarin, 20+ Chinese dialects and accents, English, and Chinese-English code-switching. This release includes the recognition module only.
- **Not included:** FireRedVAD (voice activity detection), FireRedLID (language identification), and FireRedPunc (punctuation restoration). Those upstream modules are not bundled, downloaded, or called by this project.
- **Model license:** Apache-2.0. A copy is in `LICENSES/FireRedASR2-AED-Apache-2.0.txt`.
- **Runtime license:** Apache-2.0. A copy is in `LICENSES/FireRedASR2S-Apache-2.0.txt`.

## Required runtime files

The worker checks every required file before loading the model. All files must live in one directory, by default `<data-root>/models/FireRedASR2-AED/`.

- `cmvn.ark`: 1,311 bytes. Cepstral mean and variance normalization statistics.
- `dict.txt`: 79,172 bytes. Token dictionary.
- `model.pth.tar`: 4,731,558,506 bytes. Main AED weight checkpoint.
- `train_bpe1000.model`: 251,707 bytes. SentencePiece BPE model.

Total required runtime size: **4,731,890,696 bytes**. Weights are never committed to Git.

The ModelScope repository also carries optional files such as `configuration.json`, `README.md`, and `.gitattributes`. These are not required for inference; `scripts/download_models.py` treats `configuration.json` and `README.md` as optional files.

## Recommended directory layout

```text
<data-root>/
  envs/
    fireredasr2-asr/                  worker virtual environment
  models/
    FireRedASR2-AED/                  the 4 required runtime files
  out/                                service scratch output
```

`ASR_LAB_ROOT` points at `<data-root>`. The model directory can be overridden with `--target` in the downloader or with `model_dir` in `config/service.json`.

## Download and verify

```powershell
$env:ASR_LAB_ROOT = "<path-to-data-root>"
python scripts\download_models.py --check
python scripts\download_models.py
python scripts\download_models.py --source huggingface
python scripts\download_models.py --target "<model-dir>" --check
```

Downloader behavior:

- Default source is ModelScope `PassByYou888/FireRedASR2-AED`, revision `master`.
- `--source huggingface` uses `FireRedTeam/FireRedASR2-AED`, revision `main`, over HTTPS.
- `--repo` and `--revision` override the repository id and branch/tag.
- `--target` selects another local model directory.
- `--check` verifies local files only and does not download.
- `--force` removes an existing target directory before downloading.
- Complete files are skipped; partial files resume through a `.part` file.
- Verification checks presence and minimum sizes for the checkpoint, normalization statistics, dictionary, and tokenizer model. It does not verify a cryptographic hash.
- Expected `--check` result: `"ok": true`, all 4 files marked `"ok": true`, and `"total_bytes": 4731890696`.

## How the worker loads the model

`src/zasr/workers/fireredasr2.py` inserts `vendor/` into `sys.path`, imports `FireRedAsr2` and `FireRedAsr2Config` from `fireredasr2s.fireredasr2`, and loads the local directory with:

```python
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
model = FireRedAsr2.from_pretrained("aed", model_dir, fr_cfg)
```

Device and dtype resolution:

- **CPU:** device `cpu`, compute type `float32` (`use_half=False`).
- **CUDA:** device `cuda`, compute type `float32` (`use_half=False`) by default; set `ASR_DTYPE=float16` to enable half precision.
- Overrides: `ASR_DEVICE=auto|cpu|cuda`, `ASR_DTYPE=auto|float32|float16`. `bfloat16` is rejected because the upstream AED configuration supports only float32 or float16 half precision.
- Decode defaults come from `config/service.json`: `beam_size` 3, `nbest` 1, `decode_max_len` 0 (no explicit cap), `softmax_smoothing` 1.25, `aed_length_penalty` 0.6, `eos_penalty` 1.0. Environment overrides are `ASR_BEAM_SIZE`, `ASR_NBEST`, `ASR_DECODE_MAX_LEN`, `ASR_SOFTMAX_SMOOTHING`, `ASR_LENGTH_PENALTY`, and `ASR_EOS_PENALTY`.

The model is loaded once per worker process and reused for all `asr.transcribe` calls until the service shuts down. The first request therefore includes model load time; later requests reuse the resident worker.

## Audio preprocessing and output mapping

- Audio is decoded with `soundfile` (`libsndfile`); `torchaudio` is an optional fallback for extra formats.
- Multi-channel audio is mixed to mono.
- Audio is resampled to 16 kHz with `scipy.signal.resample_poly`.
- The decoded float samples are scaled and clipped to PCM16 integer range because the upstream Kaldi fbank front end expects PCM16-scale amplitudes. The worker passes the in-memory `(16000, audio_int16)` tuple directly to `model.transcribe(["utt"], [(16000, audio_16k)])`.
- The worker reads the first result dictionary and maps `text` and `confidence` into the zASR response. Upstream AED output is plain text without punctuation restoration and lower-case for English in the validated runs.
- Language handling: FireRedASR2-AED has no runtime language prompt. `language` accepts `auto`, `zh`, or `en` for API compatibility. The response sets `requested_language` to the requested value, and sets `language` to a simple script hint from the recognized text (`zh` when CJK characters dominate, `en` when Latin letters dominate, `zh,en` when both appear, or the requested code when the text has no recognized letters). This is not a dedicated language-identification model.
- FireRedASR2-AED does not return calibrated language probability. The worker sets `language_probability` to `0.0`, emits one segment covering the whole audio duration, and keeps `confidence` from the upstream AED result.
- `use_itn` is accepted for API compatibility and echoed in the response; it does not change decoding.
- `emotion` and `event` are returned as empty strings.

## Language support

The service exposes 3 entries from `asr.list_languages`: `auto`, `zh`, and `en`.

- `auto`: default; accepted compatibility value.
- `zh`: compatibility label for Chinese audio.
- `en`: compatibility label for English audio.

Because the AED model has no runtime language prompt, these labels do not steer decoding. The response `language` field is a script hint derived from the recognized text as described above.

## Licenses

- FireRedASR2-AED model weights: Apache-2.0, Alibaba FireRed team.
- FireRedASR2S inference code (`vendor/fireredasr2s/`): Apache-2.0.
- PyTorch: BSD-3-Clause.
- Transformers: Apache-2.0.
- NumPy: BSD-3-Clause.
- soundfile: BSD-3-Clause.
- SciPy: BSD-3-Clause.
- LingoFuse: MIT, https://github.com/PassByYou888/LingoFuse

See `THIRD_PARTY_NOTICES.md` and `LICENSES/` for the repository copies and notes.