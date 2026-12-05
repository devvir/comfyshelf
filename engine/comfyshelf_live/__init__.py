"""ComfyShelf's part of the engine (built into its image): ComfyUI sends a task's progress, node by node, and its
sampler previews only to the page that queued it. This sends them to ComfyShelf as well (its connections' ids
start with "comfyshelf-"), so ComfyShelf follows every task live, wherever it was queued: its own pages, ComfyUI's
page on the engine's port, a script."""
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


also_to_shelf(server.PromptServer.instance)
