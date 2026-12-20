from .._parts import Wan, match_colours

SPEC = {
    "title": "Extend a video (Wan 2.2, 4 steps)",
    "purpose": "Five more seconds after the end of a video, from a prompt.",
    "description": "Wan 2.2 makes about five seconds that start from the last frame of the video, following the prompt. "
                   "The new part is joined to the end, at the video's size and frame rate, and saved as a new video. The "
                   "video it starts from stays as it is. Extend a video again and again to make one long shot, part by "
                   "part, and make a part again until it is right. Extend before smoothing or slowing a video: the new "
                   "part is made at 16 frames a second. The video's own frames are copied as they are, never encoded again, so "
                   "a video extended many times keeps its quality and colours. The new part's colours are matched to the "
                   "video's first frame. For a video whose colours already drifted, use Fix colours on it first. The "
                   "video's sound is kept; the new part is silent.",
    "tags": ["Video", "Image to Video", "Wan 2.2"],
    "applies_to": "videos", "menu": "Extend",  # the Enhance menu of a video
    "keeps_source": True,  # the video before becomes an artifact of the longer one (Undo extension puts it back)
    "vram": 24,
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
        first = b.add("ImageFromBatch", title="First frame", image=frames, batch_index=0, length=1)[0]
        part = match_colours(b, w.sample(b, v[0], v[1], v[2]), first, "Next part: colours of the first frame")
        rest = b.add("ImageFromBatch", title="Next part without its first frame", image=part, batch_index=1, length=4096)[0]
    with b.stage("Save"):
        # the video as it was (its encoded frames copied, never encoded again: a video extended many times does not
        # lose quality or colour), then the new part, encoded alike; the video's sound as the whole soundtrack
        new = b.add("CreateVideo", title="Next part as video", images=rest, fps=fps)[0]
        joined = b.add("ConcatenateVideo", title="The video and the next part", codec="auto", complete_audio=audio,
                       **{"videos.video0": video, "videos.video1": new})[0]
        b.add("SaveVideo", video=joined, filename_prefix="video/ComfyShelf", format="auto", **{"format.codec": "auto"})
