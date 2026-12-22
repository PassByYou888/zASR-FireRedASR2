# Dependencies and runtime environments

zASR-FireRedASR2 has two Python environments by design:

- **Control process** (`asr_lf_service.py`, `src/zasr/`): lightweight, standard library plus the vendored LingoFuse Python binding. It talks to LingoFuse and spawns the worker process.
- **Worker process** (`src/zasr/workers/fireredasr2.py`): heavy, runs the vendored `fireredasr2s` FireRedASR2-AED inference code with PyTorch. It is installed in a dedicated virtual environment.

The HTTP Bridge (`vendor/lingofuse/bridge.py`) and the WebUI proxy also run in the control Python. The Bridge needs Flask; the rest of the WebUI and batch demo use only the standard library.

## Tested versions

- **Control Python:** Python 3.14.7 (Python 3.10+ is supported by the code).
- **Control packages:** `flask 3.1.3` for the LingoFuse HTTP Bridge; optional `requests 2.34.2` and `modelscope 1.40.3` for the downloader.
- **Worker Python:** Python 3.12.10.
- **Worker packages:** `torch 2.10.0+cu126`, `torchaudio 2.10.0+cu126`, `transformers 5.1.0`, `numpy 2.4.2`, `scipy 1.18.1`, `soundfile 0.13.1`, `sentencepiece 0.2.1`, `cn2an 0.5.23`, `kaldiio 2.18.1`, `kaldi-native-fbank 1.24.0`, `textgrid 1.6.1`, `huggingface_hub 1.33.0`, `modelscope 1.40.3`, `requests 2.34.2`. `peft` was not installed and is not needed by the AED path because only `fireredasr_llm.py` imports it.
- **Model:** FireRedASR2-AED, 4 required runtime files, 4,731,890,696 bytes.
- **Devices verified:** CPU with `float32`; NVIDIA CUDA GPU with `float32`. The CUDA path was executed end to end with the CUDA-enabled PyTorch build above.

## Control process requirements

Install these into the control Python:

```powershell
python -m pip install -r requirements\service.txt
```

`requirements/service.txt` contains:

- `flask>=3.0`: required by `vendor/lingofuse/bridge.py` for the HTTP Bridge used by the WebUI and batch demo.
- `requests>=2.31`: used by the optional ModelScope SDK path and download helpers.
- `modelscope>=1.20`: optional; `scripts/download_models.py` falls back to standard-library HTTPS when the SDK is not installed.

The Pascal CLI demo does not need Flask. It uses the vendored LingoFuse native runtime and starts `asr_lf_service.py` directly. Place the LingoFuse DLLs in `deploy\` with `scripts\fetch_runtime.ps1 -Source "<lingofuse>\Binary"`.

## Worker environment requirements

`requirements/model.txt` contains:

- `torch>=2.1`: tensor runtime. A CPU-only wheel is enough for CPU inference; a CUDA wheel is required for GPU inference.
- `torchaudio>=2.1`: optional extra audio decoder fallback and matching CUDA audio package.
- `transformers>=4.51.3`: tokenizer/processor support used by the vendored `fireredasr2s` code.
- `numpy>=1.26`: audio arrays and numeric work.
- `scipy>=1.10.0`: resampling to 16 kHz mono.
- `soundfile>=0.12.1`: WAV/MP3/FLAC/OGG decoding through libsndfile.
- `sentencepiece>=0.1.99`: BPE tokenizer model support.
- `cn2an>=0.5.23`: Chinese number helper required by vendored `fireredasr2s`.
- `kaldiio>=2.18.0`: Kaldi archive matrix reader used by the upstream AED code.
- `kaldi-native-fbank>=1.15`: fbank feature extraction.
- `textgrid>=1.6`: timestamp/text-grid helper in the vendored package.
- `peft>=0.13.2` is documented as optional in the requirements file and is only needed by the upstream LLM module (`fireredasr_llm.py`), not by the AED path.

The actual upstream `fireredasr2s` AED inference code is vendored in `vendor/fireredasr2s/` and imported directly by the worker. It is not installed from PyPI.

### Windows worker setup

```powershell
$env:ASR_LAB_ROOT = "<path-to-data-root>"
python -m venv "$env:ASR_LAB_ROOT\envs\fireredasr2-asr"
& "$env:ASR_LAB_ROOT\envs\fireredasr2-asr\Scripts\python.exe" -m pip install --upgrade pip
& "$env:ASR_LAB_ROOT\envs\fireredasr2-asr\Scripts\python.exe" -m pip install -r requirements\model.txt
```

### Linux or macOS worker setup

```bash
export ASR_LAB_ROOT="<path-to-data-root>"
python3 -m venv "$ASR_LAB_ROOT/envs/fireredasr2-asr"
"$ASR_LAB_ROOT/envs/fireredasr2-asr/bin/python" -m pip install --upgrade pip
"$ASR_LAB_ROOT/envs/fireredasr2-asr/bin/python" -m pip install -r requirements/model.txt
```

The service checks the Windows interpreter path first:
`${ASR_LAB_ROOT}/envs/fireredasr2-asr/Scripts/python.exe`, then the Unix path
`${ASR_LAB_ROOT}/envs/fireredasr2-asr/bin/python`.

## CPU mode

CPU is the simplest path and needs no NVIDIA software.

```powershell
$env:ASR_LAB_ROOT = "<path-to-data-root>"
$env:ASR_DEVICE = 'cpu'
python -X utf8 asr_lf_service.py --selftest --audio samples\en.mp3 --language en
```

Behavior:

- `device: auto` falls back to CPU when `torch.cuda.is_available()` is false.
- Compute type on CPU is `float32`.
- The model is loaded lazily on the first transcription and kept resident in the worker process.
- The first call includes model load time (roughly 30 to 35 seconds in the validation environment). Later calls reuse the loaded model.
- Memory: the weights are 4.73 GB; allow at least 8 GB of free RAM for PyTorch working memory and audio buffers.

Measured CPU result in this release: the 7.18-second English sample took 7.249 seconds after load (RTF 1.0095, confidence 0.996) in the one-shot self-test. The Pascal CLI CPU run transcribed the same sample in 7.342 seconds (RTF 1.023) and passed 10/10 checks.

## GPU (CUDA) mode

GPU inference uses the same worker code and requires a CUDA-enabled PyTorch wheel in the worker environment.

1. Install PyTorch with the CUDA version matching your NVIDIA driver. The validated environment used `torch 2.10.0+cu126`.
2. Confirm CUDA visibility in the worker Python:

```powershell
& "$env:ASR_LAB_ROOT\envs\fireredasr2-asr\Scripts\python.exe" -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'none')"
```

3. Set the device and dtype:

```powershell
$env:ASR_DEVICE = 'cuda'
$env:ASR_DTYPE = 'float32'   # or float16 on supported GPUs
$env:ASR_LAB_ROOT = "<path-to-data-root>"
python -X utf8 asr_lf_service.py --selftest --audio samples\en.mp3 --language en
```

Dtype guidance:

- `auto` and `float32` both select `float32` (`use_half=False`).
- `float16` enables half precision (`use_half=True`) and may reduce VRAM use on supported GPUs.
- `bfloat16` is not supported by the upstream AED configuration and raises a clear error. Use `float32` or `float16`.
- The validation GPU run used `float32`.
- If CUDA is requested with `ASR_DEVICE=cuda` but `torch.cuda.is_available()` is false, the worker raises a clear error instead of silently switching to CPU.

VRAM: the 4.73 GB model plus activations needs roughly 6 to 10 GB depending on dtype and audio length. Use a GPU with at least 8 GB free VRAM for comfortable runs; close other GPU applications if allocation fails.

Measured GPU results in this release (CUDA, `float32`): the 7.18-second English sample took 2.885 seconds after load (RTF 0.4018, confidence 0.996) in the one-shot self-test, and the 5.622-second Chinese sample took 2.003 seconds (RTF 0.3563, confidence 0.997). The Pascal CLI self-test transcribed the English sample in 2.943 seconds (RTF 0.410). The 2-file English and Chinese batch processed 12.80 seconds of audio in 3.17 seconds of inference (RTF 0.314 and 0.162).

## Environment variables

- `ASR_LAB_ROOT`: data root containing `envs/fireredasr2-asr`, `models/FireRedASR2-AED`, and `out`. Required unless passed with `--lab-root` / `-LabRoot`.
- `ASR_LF_ROOT`: repository root used by demos and scripts when the repository is not in the current directory.
- `ASR_SERVICE_PYTHON`: interpreter used to run the control service and worker manager. If unset, the service probes a working Python automatically.
- `ASR_DEVICE`: `auto`, `cpu`, or `cuda`. Overrides `device` in `config/service.json`.
- `ASR_DTYPE`: `auto`, `float32`, or `float16`. Overrides `dtype` in `config/service.json`. `bfloat16` is rejected.
- `ASR_BEAM_SIZE`: beam size (default 3).
- `ASR_NBEST`: n-best size (default 1).
- `ASR_DECODE_MAX_LEN`: maximum decode length (default 0, no explicit cap).
- `ASR_SOFTMAX_SMOOTHING`: softmax smoothing value (default 1.25).
- `ASR_LENGTH_PENALTY`: AED length penalty (default 0.6).
- `ASR_EOS_PENALTY`: EOS penalty (default 1.0).

## Configuration file

`config/service.json` defines one model:

- `default_model`: `fireredasr2-aed`.
- `models.fireredasr2-aed.adapter`: `fireredasr2`, selecting `src/zasr/workers/fireredasr2.py`.
- `models.fireredasr2-aed.model_dir`: `${ASR_LAB_ROOT}/models/FireRedASR2-AED`.
- `models.fireredasr2-aed.required_files`: the 4 runtime files checked before the model is reported ready.
- `models.fireredasr2-aed.device`: `auto`.
- `models.fireredasr2-aed.dtype`: `auto` (`float32`).
- `models.fireredasr2-aed.beam_size`: `3`; `nbest`: `1`; `decode_max_len`: `0`; `softmax_smoothing`: `1.25`; `aed_length_penalty`: `0.6`; `eos_penalty`: `1.0`.
- `models.fireredasr2-aed.languages`: `auto`, `zh`, `en`.
- `worker_start_timeout_s`: `600`; `worker_call_timeout_s`: `600`. These generous timeouts cover cold model load on slow disks and CPUs.

## Troubleshooting

- `Model directory not found`: check `ASR_LAB_ROOT`, then run `python scripts\download_models.py --check`. The expected directory is `<data-root>/models/FireRedASR2-AED`.
- `CUDA device requested but torch.cuda.device_count() is 0`: the worker environment has a CPU-only torch wheel, the NVIDIA driver is unavailable, or the GPU is not visible in this session. Install a CUDA PyTorch wheel or set `ASR_DEVICE=cpu`.
- CUDA out-of-memory: try `ASR_DTYPE=float16`, reduce `ASR_BEAM_SIZE`, or transcribe shorter clips.
- `FireRedASR2-AED supports float32 or float16 only; bfloat16 is not supported`: set `ASR_DTYPE=float32` or `ASR_DTYPE=float16`.
- `cannot decode audio file`: `soundfile`/libsndfile does not support the format. Convert to 16 kHz mono WAV with FFmpeg, or install `torchaudio` in the worker environment.
- Empty transcript: check that the audio is 16-bit PCM-compatible speech and not silent. The worker rescales float audio to PCM16 range before passing it to the upstream Kaldi fbank front end; if you modify the worker, keep that scaling.
- First request times out: the model is 4.73 GB and loads slowly on cold disks; keep the default 600-second worker timeout and check `logs/worker_fireredasr2-aed.log`.
- Worker keeps restarting: run the one-shot self-test to see the underlying Python traceback, then verify `torch`, `transformers`, `soundfile`, `scipy`, `kaldiio`, and `kaldi_native_fbank` import in the worker environment.
- WebUI says bridge unreachable: install `flask` in the control Python and start the WebUI launcher, which starts the Bridge on port 8082.
- Pascal CLI says `CreateProcess failed: 2`: ensure `clients\pascal\ASR.ShellRunner.pas` is on the compiler search path; the FPC build script includes `clients\pascal` automatically. The local unit fixes UTF-8 to UTF-16 command-line conversion on FPC.