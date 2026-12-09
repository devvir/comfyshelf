# PyTorch versions, one file per kind of hardware

`cpu.txt`, `xpu.txt` (Intel) and `cu128.txt` (NVIDIA) name the PyTorch versions the engine is built with, so every
machine with the same hardware gets the same engine. The files are pip constraints. They hold for the whole build:
a node pack cannot replace PyTorch with another version.

A missing file means the newest versions at build time. AMD has no file: its PyTorch comes with the base image
(`AMD_BASE` in `shelf`).

The files are written by `tools/torch_locks.sh`. The "Engine versions" workflow runs it every week, and opens a
pull request when newer versions exist. CI builds the engine with them and runs a job before the request is merged.
