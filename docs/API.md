# API Reference

zASR-FireRedASR2 exposes a LingoFuse service on App `ASR` and endpoint `ipc:asr`. The Pascal CLI talks to the service directly through LingoFuse. The WebUI and the file-batch demo talk to the same service through the LingoFuse HTTP Bridge.

## Wire format

Requests and responses are UTF-8 JSON. The protocol version is 1.

Request envelope:

```json
{"v": 1, "seq": 7, "data": {"model": "fireredasr2-aed", "audio_path": "samples/en.mp3", "language": "en", "use_itn": true}}
```

Success envelope:

```json
{"ok": true, "v": 1, "api": "asr.transcribe", "data": {}, "meta": {"elapsed_ms": 2885.0, "uid": "", "ts": 1797940000, "api": "asr.transcribe"}}
```

Error envelope:

```json
{"ok": false, "v": 1, "api": "asr.transcribe", "error": {"code": "AUDIO_NOT_FOUND", "message": "audio file does not exist: missing.wav"}, "meta": {}}
```

The `meta` fields are elapsed milliseconds for this call, caller uid when available, a Unix timestamp, and the API name. `data` is omitted or empty on errors. The service also accepts a bare JSON object as `data` when no envelope is used.

## API methods

### `asr.info`

Returns a service information object describing the service.

Important fields:

- `name`: `zASR-FireRedASR2`
- `version`: `1.0.0`
- `app`: `ASR`
- `endpoint`: `ipc:asr`
- `default_model`: `fireredasr2-aed`
- `models_total`, `models_ready`, `transcribe_count`, `fail_count`
- `models`: per-model status list

Example:

```json
{"ok": true, "v": 1, "api": "asr.info", "data": {"name": "zASR-FireRedASR2", "version": "1.0.0", "app": "ASR", "endpoint": "ipc:asr", "default_model": "fireredasr2-aed", "models_total": 1, "models_ready": 0, "transcribe_count": 0, "fail_count": 0, "models": []}}
```

### `asr.health`

Returns a compact status object with `ok`, `name`, `app`, `endpoint`, `default_model`, `models_total`, `models_ready`, `transcribe_count`, and `fail_count`.

### `asr.list_models`

Returns `{"models": [status...], "default": "fireredasr2-aed"}`. Each model status includes `id`, `title`, `status` (`stopped`, `starting`, `ready`, `error`), `enabled`, `model_dir`, `missing_files`, `python_ok`, and `model_ok`. The service lists one model, `fireredasr2-aed`.

### `asr.list_languages`

Optional parameter: `model` (defaults to `fireredasr2-aed`; aliases are accepted).

Returns `{"model": "fireredasr2-aed", "languages": ["auto", "zh", "en"], "default": "auto"}`.

The labels are accepted for zASR API compatibility. FireRedASR2-AED has no runtime language-prompt switch, so the labels do not steer decoding. The response `language` field is a script hint derived from the transcript.

### `asr.transcribe`

Parameters:

- `audio_path` (required): absolute or relative path to a local audio file. Relative paths resolve against the service working directory. `input` is accepted as an alias.
- `language` (optional, default `auto`): `auto`, `zh`, or `en`. Compatibility label only; the AED model has no runtime language prompt.
- `use_itn` (optional, default `true`): accepted for compatibility with other zASR backends. FireRedASR2-AED produces plain text without punctuation restoration, so the flag does not change decoding and is echoed in the response as `itn` and `requested_itn`.
- `model` (optional, default `fireredasr2-aed`): model id or alias. `engine` is accepted as an alias for `model`.

Response `data` fields:

- `text`, `raw_text`: recognized text. Both contain the same UTF-8 string for this backend. The upstream AED output is plain text without punctuation restoration; English output is lower-case in the validated runs.
- `language`: script hint derived from the recognized text: `zh` when CJK characters appear without Latin letters, `en` when Latin letters appear without CJK characters, `zh,en` when both appear, or the requested language code when the text contains neither.
- `requested_language`: the value sent by the caller, normalized to `auto`, `zh`, or `en`.
- `language_probability`: always `0.0` for FireRedASR2-AED because the model does not return a calibrated language probability. The WebUI displays `n/a`.
- `confidence`: upstream AED confidence score rounded to 4 decimals (for example `0.996`). This is a recognition confidence, not a calibrated language probability.
- `emotion`, `event`: empty strings; FireRedASR2-AED does not emit emotion or audio-event tags.
- `itn`, `requested_itn`: echoed `use_itn` values.
- `tags`: empty array.
- `segments`: array with one `{start, end, text}` object covering `0.0` to `duration_s`; the AED backend returns a full transcript rather than word timestamps.
- `duration_s`: audio duration in seconds.
- `sample_rate`: source sample rate in Hz.
- `channels`: source channel count.
- `elapsed_s`: audio decode plus inference time in seconds. The first call also includes worker startup before timing, while model load happens inside the worker startup path.
- `rtf`: real-time factor, `elapsed_s / duration_s`.
- `device`: `cpu` or `cuda`.
- `compute_type`: dtype used by PyTorch, `float32` or `float16`.
- `audio_path`, `audio_bytes`, `audio_format`.
- `model`, `model_id`: `fireredasr2-aed`.
- `wall_ms`: end-to-end time measured by the service, including worker scheduling.

Example response data from `samples/en.mp3` (CUDA self-test):

```json
{
  "text": "the tribal chieftain called for the boy and presented him with fifty pieces of gold",
  "raw_text": "the tribal chieftain called for the boy and presented him with fifty pieces of gold",
  "language": "en",
  "requested_language": "en",
  "language_probability": 0.0,
  "confidence": 0.996,
  "emotion": "",
  "event": "",
  "itn": true,
  "tags": [],
  "segments": [{"start": 0.0, "end": 7.18, "text": "the tribal chieftain called for the boy and presented him with fifty pieces of gold"}],
  "duration_s": 7.18,
  "sample_rate": 48000,
  "channels": 1,
  "elapsed_s": 2.885,
  "rtf": 0.4018,
  "device": "cuda",
  "compute_type": "float32",
  "audio_bytes": 57441,
  "audio_format": "mp3",
  "model": "fireredasr2-aed",
  "model_id": "fireredasr2-aed",
  "requested_itn": true,
  "wall_ms": 34704.3
}
```

Notes:

- `audio_path` is an absolute local path in the raw JSON response. The WebUI adds `audio_name` and uses the basename in its display; sanitized evidence replaces the path with `samples/en.mp3`.
- The service checks extension, existence, non-empty size, and the 256 MB limit before starting a worker.
- Allowed extensions: `.wav`, `.mp3`, `.flac`, `.m4a`, `.ogg`, `.opus`, `.aac`, `.wma`, `.webm`. Decoding support is documented in `docs/DEPENDENCIES.md`; WAV, MP3, FLAC, and OGG are the tested local formats.
- FireRedASR2-AED returns text in UTF-8. No punctuation restoration is applied because FireRedPunc is not part of this release.

### `asr.ping`

Returns `{"pong": true, "uptime_s": <seconds>}`. Used by health checks.

### `asr.bye`

Releases the caller. The service tracks connected callers and can stay resident after a client disconnects.

### `asr.shutdown`

Stops the service and its worker process. Optional `reason` is recorded in the service log.

## Error codes

- `BAD_REQUEST`: invalid request JSON or parameter type.
- `UNKNOWN_API`: API name is not registered.
- `UNKNOWN_MODEL`: model id or alias is unknown. The message lists known ids.
- `MODEL_DISABLED`: model is disabled in `config/service.json`.
- `MODEL_NOT_READY`: worker has not finished loading the model.
- `MODEL_MISSING`: model directory or required files are missing.
- `MODEL_INCOMPLETE`: one or more required model files are absent or too small.
- `MODEL_LOAD_FAILED`: PyTorch or the vendored `fireredasr2s` code could not load the weights, including out-of-memory or CUDA errors.
- `AUDIO_REQUIRED`: `audio_path` was not provided.
- `AUDIO_NOT_FOUND`: file does not exist.
- `AUDIO_EMPTY`: file size is zero.
- `AUDIO_TOO_LARGE`: file exceeds the 256 MB service limit.
- `AUDIO_UNSUPPORTED`: extension is not in the allowed list.
- `LANGUAGE_UNSUPPORTED`: language code is not in the model's 3-entry list (`auto`, `zh`, `en`).
- `INFERENCE_FAILED`: audio decoding or model inference failed.
- `INTERNAL`: unexpected service error.

Every error response uses `{"ok": false, "error": {"code": "...", "message": "..."}}` and keeps the same `v`, `api`, and `meta` fields as success responses.

## LingoFuse HTTP Bridge

`vendor/lingofuse/bridge.py` listens on `http://127.0.0.1:8082` by default. It maps HTTP POST requests to LingoFuse methods by path:

```text
POST http://127.0.0.1:8082/ASR/asr.transcribe
Content-Type: application/json

{"audio_path": "...", "language": "auto", "use_itn": true, "model": "fireredasr2-aed"}
```

The bridge accepts a JSON `data` object in the POST body, forwards it to App `ASR` on `ipc:asr`, and returns the service JSON envelope. A successful call returns HTTP 200 with `"ok": true`; model, audio, or inference errors are returned in a JSON error envelope. The WebUI and file-batch demo both use this route.

## WebUI routes

`serve_web_demo.py` listens on port 8092 and provides:

- `GET /` or `GET /index.html`: serves the responsive single-page WebUI. Query parameter `?demo=en` or `?demo=zh` runs a built-in sample automatically.
- `GET /api/health`: calls the bridge `asr.ping` and returns `ok`, bridge URL, HTTP status, bridge response, and upload output directory.
- `POST /api/sample`: JSON body `{"name": "en.mp3" | "zh.mp3", "language": "auto", "use_itn": true, "model": "fireredasr2-aed"}`. Transcribes a bundled sample and returns `{"ok": true, "data": {...}}` with `audio_name` added.
- `POST /api/transcribe`: raw audio bytes in the request body, optional query parameters `language`, `use_itn`, `model`, and header `X-Filename`. Limited to 128 MB. Saves to `<out_dir>/uploads` with a sanitized timestamped name and forwards the absolute path to the service.

The WebUI server binds to `0.0.0.0` by default so a phone on the same network can connect; pass `--host 127.0.0.1` to restrict access to the local machine. It uses only the Python standard library. Uploaded audio stays on the local machine.

## Pascal client

`clients/pascal/` exposes the typed client used by the CLI demo:

- `ASR.Types.pas`: records for service info, model list, language list, and transcripts.
- `ASR.Protocol.pas`: JSON envelope and error parsing.
- `ASR.Client.pas`: LingoFuse client calls for all eight APIs.
- `ASR.Service.Manager.pas`: starts and stops the Python service, finds the service script and control Python, and waits for readiness.
- `ASR.ShellRunner.pas`: local FPC-compatible copy of the LingoFuse shell runner with a UTF-8 to UTF-16 command-line fix. Delphi uses the original `BuildWideChar`; FPC uses `UTF8Decode`.
- `ASR.Json.pas`: small JSON helpers.
- LingoFuse binding units: `lingofuse_import.pas` and `lingofuse_helper.pas`.

The CLI calls `ASRClient.Info`, `ListModels`, `ListLanguages`, `Transcribe`, and the manager's `StartService` and `StopService`. See `docs/BUILD_AND_RUN.md` for compiler flags.