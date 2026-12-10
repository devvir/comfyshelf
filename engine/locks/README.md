# PyTorch versions, one file per kind of hardware

`cpu.txt`, `xpu.txt` (Intel), `cu132.txt` and `cu128.txt` (NVIDIA) name the PyTorch versions the engine is built with, so every
machine with the same hardware gets the same PyTorch. The files are pip constraints. They hold for the whole build:
a node pack cannot replace PyTorch with another version.

NVIDIA has two builds. `cu132` needs driver 580 or later and a card from the RTX 20 or GTX 16 series on. `cu128`
runs on every card, with an older PyTorch. `./shelf` picks one from the installed driver and the card's name, and
asks when it cannot tell (`NVIDIA_BUILD` in `.env` keeps the answer).

A missing file means the newest versions at build time. AMD has no file: its PyTorch comes with the base image
(`AMD_BASE` in `shelf`).

The files are written by `tools/torch_locks.sh`. The "Engine versions" workflow runs it every week, and opens a
pull request when newer versions exist. CI then builds an engine with each file and checks that PyTorch loads, before the request is merged.
