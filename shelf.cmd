@echo off
rem ComfyShelf on Windows: ./shelf in WSL2, in this folder (the same commands: shelf.cmd, shelf.cmd update...).
rem Keep the folder in WSL's own files (\\wsl.localhost\...): Docker reads them much faster there than on C:.
wsl.exe --cd "%~dp0." -e sh ./shelf %*
