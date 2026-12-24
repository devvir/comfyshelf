"""Adapters: the editor's ports made real with outside tools (MLT, FFmpeg, PySceneDetect, the file system).

Each adapter knows its tool and the editor's ports, and nothing of the host. The host picks the ones it wants and
configures them (`reel.main`).
"""
