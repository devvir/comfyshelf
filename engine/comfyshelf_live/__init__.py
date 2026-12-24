"""ComfyShelf's part of the engine (built into its image): ComfyUI sends a task's progress, node by node, and its
sampler previews only to the page that queued it. This sends them to ComfyShelf as well (its connections' ids
start with "comfyshelf-"), so ComfyShelf follows every task live, wherever it was queued: its own pages, ComfyUI's
page on the engine's port, a script."""
import os

import server

PREFIX = "comfyshelf-"
NODE_CLASS_MAPPINGS: dict = {}


def also_to_shelf(prompt_server) -> None:
    send = prompt_server.send_sync

    def send_sync(event, data, sid=None):
        send(event, data, sid)
        if sid is None or str(sid).startswith(PREFIX):
            return  # everyone got it, or ComfyShelf did
        for other in list(prompt_server.sockets):
            if str(other).startswith(PREFIX):
                send(event, data, other)

    prompt_server.send_sync = send_sync


if getattr(server.PromptServer, "instance", None) is not None:  # not when a script imports this (the engine checks)
    also_to_shelf(server.PromptServer.instance)
    try:  # the key every request must carry (key.py), when ComfyShelf set one (SHELF_TOKEN; ./shelf always does)
        if os.environ.get("SHELF_TOKEN"):
            from .key import ask_the_key
            ask_the_key(server.PromptServer.instance)
    except Exception as e:  # noqa: BLE001 - an engine open to every program on the machine must not run: it stops, and says why
        print(f"comfyshelf_live: the engine cannot ask for ComfyShelf's key ({e}). It stops rather than run without it.", flush=True)
        os._exit(1)


def tidy_after_a_stopped_job() -> None:
    """A job that was stopped or failed leaves its half-done work in memory (the error keeps hold of it) until
    ComfyUI's next tidy-up, up to ten seconds later. A job that starts before then finds the GPU's memory short
    and makes room by unloading the models, only to load them again. So the memory is given back at once."""
    import gc

    import comfy.model_management
    import execution

    def tidy(self) -> None:
        if not getattr(self, "success", True):
            gc.collect()
            comfy.model_management.soft_empty_cache()

    P = execution.PromptExecutor
    if hasattr(P, "execute_async"):  # every job goes through it (execute too), in the releases that have it
        run_async = P.execute_async

        async def execute_async(self, *args, **kwargs):
            try:
                return await run_async(self, *args, **kwargs)
            finally:
                tidy(self)

        P.execute_async = execute_async
    else:
        run = P.execute

        def execute(self, *args, **kwargs):
            try:
                return run(self, *args, **kwargs)
            finally:
                tidy(self)

        P.execute = execute


try:
    tidy_after_a_stopped_job()
except Exception as e:  # noqa: BLE001 - a ComfyUI release that names these otherwise: the engine runs as before
    print(f"comfyshelf_live: not tidying after stopped jobs ({e})")

try:  # a video's decode gets the card cleared, as far as the machine's memory allows (video_decode.py)
    from .video_decode import free_the_card_for_video_decodes
    free_the_card_for_video_decodes()
except Exception as e:  # noqa: BLE001 - a ComfyUI release that names these otherwise: the engine runs as before
    print(f"comfyshelf_live: not freeing the card before video decodes ({e})")

try:  # a job starts without the last job's models, unless it uses them too (leftovers.py)
    from .leftovers import let_the_last_jobs_leftovers_go
    let_the_last_jobs_leftovers_go()
except Exception as e:  # noqa: BLE001 - a ComfyUI release that names these otherwise: the engine runs as before
    print(f"comfyshelf_live: not letting the last job's results go when a job starts ({e})")

try:  # a video job lets go of what it no longer needs as it runs, when ComfyShelf asks (release.py)
    from .release import let_video_jobs_free_memory
    let_video_jobs_free_memory()
except Exception as e:  # noqa: BLE001 - a ComfyUI release that names these otherwise: the engine runs as before
    print(f"comfyshelf_live: video jobs keep ComfyUI's own memory headroom ({e})")

try:  # LTX's latent upsampler gets the card cleared too (video_decode.py)
    from .video_decode import free_the_card_for_latent_upscales
    free_the_card_for_latent_upscales()
except Exception as e:  # noqa: BLE001 - a ComfyUI release that names these otherwise: the engine runs as before
    print(f"comfyshelf_live: not freeing the card before latent upscales ({e})")

try:  # a video's preview shows frames from across its whole length (preview.py)
    from .preview import frames_across_a_video
    frames_across_a_video()
except Exception as e:  # noqa: BLE001 - a ComfyUI release that names these otherwise: its own preview, the first frame
    print(f"comfyshelf_live: a video's preview shows its first frame only ({e})")



try:
    from .precision import keep_the_files_precision
    if keep_the_files_precision():
        print("comfyshelf_live: on the CPU, models keep the precision their files store (CPU_PRECISION=full turns this off)")
except Exception as e:  # noqa: BLE001 - a ComfyUI release that names these otherwise: models load as ComfyUI chooses
    print(f"comfyshelf_live: models load at ComfyUI's precision ({e})")


try:
    from .state import serve
    if getattr(server.PromptServer, "instance", None) is not None:
        serve(server.PromptServer.instance)
except Exception as e:  # noqa: BLE001 - a ComfyUI release that names these otherwise: the queue chooses without it
    print(f"comfyshelf_live: the engine does not report what it holds ({e})")
