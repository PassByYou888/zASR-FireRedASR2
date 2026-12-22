# Third-Party Notices

zASR-FireRedASR2 original code and documentation are released under the Apache License 2.0 (see `LICENSE`). The project uses or references the following third-party components. Third-party components remain under their own licenses.

## Vendored source

### LingoFuse Python binding, HTTP Bridge, and Pascal binding helpers

- Location: `vendor/lingofuse/`, `clients/pascal/lingofuse_import.pas`, `clients/pascal/lingofuse_helper.pas`, `clients/pascal/ASR.ShellRunner.pas` (derived from the LingoFuse shell runner)
- Copyright: LingoFuse authors
- License: MIT
- Upstream: https://github.com/PassByYou888/LingoFuse
- License copy: `LICENSES/lingofuse-MIT.txt`
- Notes: `ASR.ShellRunner.pas` is a local modified copy of `Z.ShellRunner.pas` with an FPC UTF-8 to UTF-16 command-line fix.

### FireRedASR2S inference code (`fireredasr2s`)

- Location: `vendor/fireredasr2s/`
- Upstream project: https://github.com/FireRedTeam/FireRedASR2S
- Copyright: Alibaba FireRed team
- License: Apache-2.0
- License copy: `LICENSES/FireRedASR2S-Apache-2.0.txt`
- Notes: The upstream Python package is vendored in this repository and imported directly by `src/zasr/workers/fireredasr2.py`. Only the AED recognition path is used by zASR-FireRedASR2. The upstream LLM module is not used.

## Model and inference runtime

### FireRedASR2-AED model weights

- Upstream model: `FireRedTeam/FireRedASR2-AED`, Alibaba FireRed team
- Upstream project: https://github.com/FireRedTeam/FireRedASR2S
- Model page: https://huggingface.co/FireRedTeam/FireRedASR2-AED
- Default download mirror: https://www.modelscope.cn/models/PassByYou888/FireRedASR2-AED
- License: Apache-2.0
- License copy: `LICENSES/FireRedASR2-AED-Apache-2.0.txt`
- Notes: Model weights are not redistributed in this repository. `scripts/download_models.py` downloads the runtime files from ModelScope or the upstream Hugging Face repository.

## Runtime dependencies installed separately

The worker environment installs these packages from PyPI (or a PyTorch wheel index). They are not redistributed in this repository:

- `torch` (PyTorch), BSD-3-Clause, https://github.com/pytorch/pytorch
- `torchaudio`, BSD-2-Clause, https://github.com/pytorch/audio
- `transformers`, Apache-2.0, https://github.com/huggingface/transformers
- `numpy`, BSD-3-Clause, https://github.com/numpy/numpy
- `soundfile`, BSD-3-Clause, https://github.com/bastibe/python-soundfile
- `scipy`, BSD-3-Clause, https://github.com/scipy/scipy
- `sentencepiece`, Apache-2.0, https://github.com/google/sentencepiece
- `cn2an`, Apache-2.0, https://github.com/AterCoder/cn2an
- `kaldiio`, Apache-2.0, https://github.com/nttcslab-sp/kaldiio
- `kaldi-native-fbank`, Apache-2.0, https://github.com/csukuangfj/kaldi-native-fbank
- `textgrid`, MIT, https://github.com/kylebgorman/textgrid
- Optional for the upstream LLM module only: `peft`, Apache-2.0, https://github.com/huggingface/peft
- Optional `modelscope`, Apache-2.0, https://github.com/modelscope/modelscope
- Optional `requests`, Apache-2.0, https://github.com/psf/requests
- `flask`, BSD-3-Clause, https://github.com/pallets/flask (HTTP Bridge only)

## LingoFuse native runtime

- Location: `deploy/` (not committed to Git; fetched with `scripts/fetch_runtime.ps1`)
- Files: `LingoFuse64.dll`, `z_ipc_64.dll`, `mimalloc64.dll`, `mimalloc-redirect.dll`
- License: MIT (LingoFuse)
- Notes: Native runtime required by the resident service and Pascal demo.

## Data and samples

- `samples/en.mp3` and `samples/zh.mp3`: short speech samples used by the built-in demos.
- Batch evidence in `source-data/demo/` records local test runs on copies of those two samples. Absolute paths and machine-specific details were removed before committing.

## Trademarks

All product names, model names, and project names are the property of their respective owners. They are used only for identification and attribution.