# 1702 — zASR-FireRedASR2 File Batch Transcription Demo

`transcribe_files.py` transcribes a single audio file or a whole folder through the LingoFuse HTTP Bridge and writes structured JSON and readable Markdown reports alongside a console summary.

## Prerequisites

- The zASR-FireRedASR2 service must be running on `ipc:asr` (App `ASR`) and the LingoFuse HTTP Bridge on `http://127.0.0.1:8082` (or another `--bridge` URL).
- Python 3 standard library only.
- The worker environment and model must already be installed under `ASR_LAB_ROOT`; see `docs/BUILD_AND_RUN.md`.

Start the service and Bridge with the WebUI launcher:

```powershell
powershell -ExecutionPolicy Bypass -File demos\web\_1701_ZASR_FireRedASR2_WebUI\start_web_demo.ps1 `
  -LabRoot $env:ASR_LAB_ROOT -Python "python.exe" -BridgePort 8082 -WebPort 8092
```

Or start them manually:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start_service.ps1 -LabRoot $env:ASR_LAB_ROOT
python -X utf8 vendor\lingofuse\bridge.py --endpoint ipc:asr --app ASR --port 8082 --timeout 600000 --no-precheck
```

## Run

Single file:

```powershell
python -X utf8 demos\file_batch\_1702_ZASR_FireRedASR2_FileReader\transcribe_files.py `
  --input samples\en.mp3 --language en --out-dir out_batch_one
```

Folder:

```powershell
python -X utf8 demos\file_batch\_1702_ZASR_FireRedASR2_FileReader\transcribe_files.py `
  --input samples --language auto --out-dir out_batch
```

## Options

- `--input`: required. Audio file or folder.
- `--recursive`: walk sub-folders when input is a folder.
- `--extensions`: comma-separated extensions without dots, for example `mp3,wav,flac`. Default uses the service whitelist.
- `--language`: `auto`, `zh`, or `en` (default `auto`). Compatibility label only; FireRedASR2-AED has no runtime language prompt.
- `--no-itn`: set `use_itn` to false for API compatibility; FireRedASR2-AED output is unchanged.
- `--model`: model id or alias (default `fireredasr2-aed`).
- `--bridge`: bridge base URL (default `http://127.0.0.1:8082`).
- `--out-dir`: report directory. Default is `<repo>/out/batch_<timestamp>`.
- `--timeout`: per-file HTTP timeout in seconds (default 330).

## Outputs

- `batch_report.json`: `total`, `succeeded`, `failed`, `elapsed_s`, `audio_s`, `inference_s`, `bridge`, `directory`, `files`, and an `items` array. Each item contains `path`, `name`, `status`, `error`, `text`, `language`, `requested_language`, `language_probability`, `confidence`, `device`, `compute_type`, `duration_s`, `elapsed_s`, `rtf`, `audio_bytes`, and `format`.
- `batch_report.md`: Markdown report with one heading and block per file plus the summary line.
- Console: `PASS` or `FAIL` line per file, then `X/Y succeeded | audio 12.80s | inference 3.17s | wall 3.47s`.

The batch script prints the absolute path in progress lines and report `path` fields. Sanitize paths before sharing reports outside the local machine. The committed evidence under `source-data/demo/` has been sanitized.

## Verified result

Recorded on CUDA with compute type `float32`, through the LingoFuse HTTP Bridge on port 8082:

- Input: two local MP3 clips `01_en.mp3` and `02_zh.mp3`, copied from `samples\en.mp3` and `samples\zh.mp3`.
- Result: `2/2 succeeded | audio 12.80s | inference 3.17s | wall 3.47s`.
- English `01_en.mp3`: 7.18 seconds of audio, 2.255 seconds inference, RTF 0.314, model `fireredasr2-aed`, device `cuda`, compute type `float32`.
- Chinese `02_zh.mp3`: 5.622 seconds of audio, 0.911 seconds inference, RTF 0.162, model `fireredasr2-aed`, device `cuda`, compute type `float32`.
- The first file pays the cold model load; subsequent files reuse the resident worker and run faster.
- Evidence: `source-data/demo/batch_gpu_20261223.json`, `batch_gpu_20261223.md`, `batch_gpu_20261223.log`; screenshot `demos/screenshots/1702_file_batch.jpg` (1380x420).

## Notes and troubleshooting

- Files are processed sequentially. The batch script does not parallelize requests.
- FireRedASR2-AED returns plain recognition text without punctuation restoration. Chinese output may appear without spaces or punctuation; this is model output format, not a lost field.
- Language selection is a compatibility label. `language` in the result is a script hint (`zh`, `en`, `zh,en`) derived from the text.
- If `--extensions` is omitted, the allowed list is `.wav`, `.mp3`, `.flac`, `.m4a`, `.ogg`, `.opus`, `.aac`, `.wma`, `.webm`.
- If bridge connection is refused, ensure `bridge.py` is listening on the chosen port and the service is healthy. See `docs/DEMOS.md` for full startup.
- On Windows PowerShell, prefix with `-X utf8` to print Chinese transcripts correctly in the console.
- Exit code is 0 when all files succeed (or no failures occurred), 1 on partial failure, and 2 on input/usage errors.