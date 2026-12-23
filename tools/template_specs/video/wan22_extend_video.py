from .._parts import Wan, match_colours

SPEC = {
    "title": "Extend a video (Wan 2.2, 4 steps)",
    "purpose": "Five more seconds after the end of a video, from a prompt.",
    "description": "Wan 2.2 makes about five seconds that start from the last frame of the video, following the prompt. "
                   "The new part is joined to the end, at the video's size and frame rate, and saved as a new video. The "
                   "video it starts from stays as it is. Extend a video again and again to make one long shot, part by "
                   "part, and make a part again until it is right. Extend before smoothing or slowing a video: the new "
                   "part is made at 16 frames a second. The video's own frames are copied as they are, never encoded again, so "
                   "a video extended many times keeps its quality and colours. The new part's colours are brought back to those of "
                   "the video's last frame, so it goes on as the video ended. For a video whose colours already drifted, use Fix colours on it first. The "
                   "video's sound is kept; the new part is silent.",
    "tags": ["Video", "Image to Video", "Wan 2.2"],
    "applies_to": "videos", "menu": "Extend",  # the Extend menu of a video
    "keeps_source": True,  # the video before becomes an artifact of the longer one (Undo extension puts it back)
    "vram": 24,
    "tips": {  # what each setting of the window does, shown on its name
        "Prompt": "What happens in the new part. It starts as the video's latest prompt.",
        "Wan high-noise model": "The Wan 2.2 model that lays out the motion of the new part.",
        "Wan low-noise model": "The Wan 2.2 model that draws the detail. It follows the high-noise model you pick when that model has a pair.",
        "length": "How many frames the new part has. 81 frames is about five seconds at 16 frames a second. More frames take longer and more memory.",
        "colour method": "How the colours are matched to the first frame. mkl_lab keeps colours natural. histogram matches harder.",
        "colour strength": "How closely the colours follow the first frame. 1 matches fully, 0.5 halfway, and 0 leaves them as made.",
    },
}


def build(b):
    w = Wan(b, "i2v", "She turns toward the window and smiles. The camera slowly pushes in.")
    with b.stage("Video"):
        video = b.add("LoadVideo", title="Video", file="example.mp4")[0]
        parts = b.add("GetVideoComponents", video=video)
        frames, audio, fps = parts[0], parts[1], parts[2]
        last = b.add("ImageFromBatch", title="Last frame", image=frames, batch_index=-1, length=1)[0]
        size = b.add("GetImageSize", title="Video size", image=last)
    with b.stage("Next part"):
        v = b.add("WanImageToVideo", title="Next part: size and length", positive=w.pos, negative=w.neg, vae=w.vae, start_image=last,
                  width=size[0], height=size[1], length=81, batch_size=1)
        part = match_colours(b, w.sample(b, v[0], v[1], v[2]), last, "Next part: colours of the last frame")
        rest = b.add("ImageFromBatch", title="Next part without its first frame", image=part, batch_index=1, length=4096)[0]
    with b.stage("Save"):
        # the video as it was (its encoded frames copied, never encoded again: a video extended many times does not
        # lose quality or colour), then the new part, encoded alike; the video's sound as the whole soundtrack
        rate = b.add("ShelfVideoRate", title="Frame rate the video was made at", fps=fps)[0]  # a joined video reads it slightly off
        new = b.add("CreateVideo", title="Next part as video", images=rest, fps=rate)[0]
        joined = b.add("ConcatenateVideo", title="The video and the next part", codec="auto", complete_audio=audio,
                       **{"videos.video0": video, "videos.video1": new})[0]
        b.add("SaveVideo", video=joined, filename_prefix="video/ComfyShelf", format="auto", **{"format.codec": "auto"})
