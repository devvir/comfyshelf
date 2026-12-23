from .._svi import MODELS, OVERLAP, PART, svi_wan  # noqa: F401 - MODELS: where its files come from

SPEC = {
    "title": "Extend a video, same person (Wan 2.2 + SVI, 4 steps)",
    "purpose": "Five more seconds after the end of a video, keeping who it shows.",
    "description": "Wan 2.2 makes about five seconds that continue the motion at the end of the video, following the "
                   "prompt. The new part keeps to the video's first frame, so faces and clothes stay the same even when "
                   "they are not in view at the end. Stable Video Infinity 2.0 Pro LoRAs on both Wan models are made for "
                   "this. Start the video on a frame that shows the person well. The new part is joined to the end and "
                   "saved as a new video. The video's own frames are copied as they are, never encoded again, so a video "
                   "extended many times keeps its quality. The video's sound is kept; the new part is silent.",
    "tags": ["Video", "Image to Video", "Long video", "Wan 2.2"],
    "applies_to": "videos", "menu": "Extend, same person",  # the Extend menu of a video
    "keeps_source": True,  # the video before becomes an artifact of the longer one (Undo extension puts it back)
    "vram": 24,
    "tips": {  # what each setting of the window does, shown on its name
        "Prompt": "What happens in the new part. It starts as the video's latest prompt.",
        "Wan high-noise model": "The Wan 2.2 model that lays out the motion of the new part.",
        "Wan low-noise model": "The Wan 2.2 model that draws the detail. It follows the high-noise model you pick when that model has a pair.",
    },
}


def build(b):
    w = svi_wan(b, "She turns toward the window and smiles. The camera slowly pushes in.")
    with b.stage("Video"):
        video = b.add("LoadVideo", title="Video", file="example.mp4")[0]
        parts = b.add("GetVideoComponents", video=video)
        frames, audio, fps = parts[0], parts[1], parts[2]
        first = b.add("ImageFromBatch", title="First frame: who the video shows", image=frames, batch_index=0, length=1)[0]
        tail = b.add("ImageFromBatch", title="Last frames: how things move", image=frames, batch_index=-OVERLAP, length=OVERLAP)[0]
    with b.stage("Next part"):
        anchor = b.add("VAEEncode", title="Anchor: the picture the new part keeps to", pixels=first, vae=w.vae)[0]
        before = b.add("VAEEncode", title="The end of the video", pixels=tail, vae=w.vae)[0]
        c = b.add("ShelfWanContinue", title="Next part: continues the video", positive=w.pos, negative=w.neg, anchor=anchor,
                  length=PART, motion_latents=1, previous=before)
        part = b.add("VAEDecodeTiled", samples=w.denoise(b, c[0], c[1], c[2]), vae=w.vae, tile_size=512, overlap=64,
                     temporal_size=4096, temporal_overlap=8)[0]
        rest = b.add("ImageFromBatch", title="Next part without the frames the video has", image=part, batch_index=OVERLAP, length=4096)[0]
    with b.stage("Save"):
        rate = b.add("ShelfVideoRate", title="Frame rate the video was made at", fps=fps)[0]  # a joined video reads it slightly off
        new = b.add("CreateVideo", title="Next part as video", images=rest, fps=rate)[0]
        joined = b.add("ConcatenateVideo", title="The video and the next part", codec="auto", complete_audio=audio,
                       **{"videos.video0": video, "videos.video1": new})[0]
        b.add("SaveVideo", video=joined, filename_prefix="video/ComfyShelf", format="auto", **{"format.codec": "auto"})
