# The engine's Python packages, one file per kind of hardware

`cpu.txt`, `xpu.txt` (Intel), `cu132.txt` and `cu128.txt` (NVIDIA) name every Python package the engine is built
with, at an exact version: PyTorch for that hardware, then everything ComfyUI and the built-in node packs need.
Every machine with the same hardware gets the same engine, whenever it is installed. `preinstalled.txt` is the
same list without PyTorch, for AMD, whose PyTorch comes with the base image (`AMD_BASE` in `shelf`).

The files are pip constraints. They hold for the whole build, so a node pack cannot replace a package with
another version. A pack whose requirements do not fit is left out, and the build log says so.

NVIDIA has two builds. `cu132` needs driver 580 or later and a card from the RTX 20 or GTX 16 series on. `cu128`
runs on every card, with an older PyTorch. `./shelf` picks one from the installed driver and the card's name, and
asks when it cannot tell (`NVIDIA_BUILD` in `.env` keeps the answer).

Each file is worked out for the ComfyUI release named on its second line. If you choose another release in the
Manager, only the file's PyTorch versions hold, and that release's own requirements decide the rest. Packages that
a pack you added brings are not in the file either. The build remembers the versions it installed for those, on
your machine, and uses them again until you change the release, the packs, or update ComfyShelf.

## Newer versions

Versions change only through a pull request. The "Engine versions" workflow runs `tools/locks.sh` every week and
opens a pull request when newer versions exist. CI builds an engine with each file and checks that the packages
fit together and PyTorch loads, before the request is merged. The same script writes `requirements.lock`, the API's
packages.
