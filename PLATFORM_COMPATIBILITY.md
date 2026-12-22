# Platform Compatibility

## Verified scope

This release was validated on Windows x64 with Python and FPC, on both CPU and an NVIDIA CUDA GPU:

- **OS:** Windows x64.
- **Control Python:** Python 3.14.7, standard library plus vendored LingoFuse binding; Flask 3.1.3 for the HTTP Bridge.
- **Worker Python:** Python 3.12.10 in a dedicated virtual environment.
- **Worker packages:** torch 2.10.0+cu126, torchaudio 2.10.0+cu126, transformers 5.1.0, numpy 2.4.2, scipy 1.18.1, soundfile 0.13.1, sentencepiece 0.2.1, cn2an 0.5.23, kaldiio 2.18.1, kaldi-native-fbank 1.24.0, textgrid 1.6.1. Vendored fireredasr2s AED code under `vendor/fireredasr2s/`.
- **Models:** FireRedASR2-AED, 4 required runtime files, 4,731,890,696 bytes, verified with `scripts/download_models.py --check`.
- **CPU device:** `float32`; one-shot self-test passed, Pascal CLI 10/10 passed.
- **CUDA device:** NVIDIA CUDA GPU with torch CUDA available; `float32` used for the recorded runs; one-shot self-test passed, Pascal CLI 10/10 passed, WebUI desktop/mobile passed, batch 2/2 passed.
- **Pascal compiler:** FPC 3.2.2 x86_64-win64 compiled `_1700_ZASR_FireRedASR2_CLI` and passed 10/10 checks. The source units are written to be Delphi-compatible, but a separate Delphi IDE build was not executed in this release.
- **WebUI and batch:** Python standard library control server and HTTP Bridge passed with the bundled English and Chinese samples and a 2-file English/Chinese batch.

## CPU support

CPU is fully supported and verified.

- The worker uses PyTorch `float32`.
- `device: auto` chooses CPU when CUDA is unavailable.
- Model load takes roughly 30 to 35 seconds in the validation environment; steady-state inference on the 7.18-second English sample measured RTF 1.0095 (7.249 seconds) in the one-shot self-test and RTF 1.023 (7.342 seconds) in the Pascal CLI run.

## GPU support

CUDA is supported and verified in this release on NVIDIA hardware with a CUDA-enabled PyTorch wheel.

- The worker selects CUDA when `torch.cuda.is_available()` is true and `device` is `auto`, or when `ASR_DEVICE=cuda` is set.
- Supported compute types are `float32` and `float16`. `float32` is the default and was used for every recorded run. `float16` sets the upstream `use_half` flag; `bfloat16` is not supported by the upstream AED configuration and is rejected with a clear error.
- CUDA results with `float32`: one-shot self-test English RTF 0.4018 (2.885 seconds) and Chinese RTF 0.3563 (2.003 seconds); Pascal CLI RTF 0.410 (2.943 seconds); WebUI English 2.80 seconds (RTF 0.390) and Chinese 1.23 seconds (RTF 0.218); batch English RTF 0.314 and Chinese RTF 0.162.
- CUDA requires the matching NVIDIA driver and a CUDA PyTorch wheel in the worker environment. If `ASR_DEVICE=cuda` is forced without CUDA, the worker fails with a clear error rather than silently falling back to CPU.
- Other GPU vendors (ROCm, DirectML, Apple MPS) were not verified.

## Pascal compatibility

The client units in `clients/pascal/` are plain Object Pascal and avoid platform-specific modules beyond the LingoFuse import layer. They compile with FPC 3.2.2 in Delphi mode.

`ASR.ShellRunner.pas` is a local copy of the LingoFuse shell runner. It keeps the Delphi branch on `TPascalString.BuildWideChar` and adds an FPC-specific UTF-8 to UTF-16 conversion in `ASRBuildWideChar` (`UTF8Decode`), because FPC 3.2.2 reproduced `CreateProcess failed: 2` when UTF-8 bytes were copied directly into a UTF-16 command line. This fix is required for FPC builds on Windows.

No Delphi-only feature or FPC-only language extension was added to the shared client units or the CLI source beyond this conditional in `ASR.ShellRunner.pas`.

## Linux and macOS

The Python service, worker, downloader, WebUI proxy, and batch client are portable Python code, and Unix shell helpers (`scripts/run_selftest.sh`, `scripts/start_service.sh`, `demos/web/_1701_ZASR_FireRedASR2_WebUI/start_web_demo.sh`) are included. Linux and macOS runtime behavior was not verified in this release. On Unix, provide `liblingofuse.so` and its dependent libraries in `deploy/`.

## Model and backend limits

- The repository contains one backend and one model: FireRedASR2-AED (`fireredasr2-aed`).
- Only the AED recognition module is included. FireRedVAD, FireRedLID, and FireRedPunc are not bundled, downloaded, or called.
- FireRedASR2-AED returns a single plain transcript without punctuation restoration. English output is lower-case in the validated runs. It does not provide Whisper-style word timestamps or a calibrated language-ID probability; the service returns one full-duration segment and `language_probability: 0.0`, and keeps the upstream AED `confidence`.
- Emotion and audio-event fields are returned empty because the model does not produce them.
- The API exposes three compatibility labels (`auto`, `zh`, `en`). The returned `language` value is a script hint derived from the recognized text (`zh`, `en`, `zh,en`), not a dedicated language-ID model.
- CPU inference is slower than GPU but was close to real time on the validation CPU for the short sample. Cold model load dominates the first request.
- Long recordings are transcribed as one result; keep interactive demo clips short and split very long recordings into separate files if per-file progress is useful.