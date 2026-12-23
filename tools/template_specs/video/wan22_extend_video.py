from .._parts import Wan, match_colours, video_part

SPEC = {
    "title": "Extend a video (Wan 2.2, 4 steps)",
    "purpose": "Five more seconds after the end of a video, from a prompt.",
    "description": "Wan 2.2 makes about five seconds that start from the last frame of the video, following the prompt. "
                   "The new part is joined to the end, at the video's size and frame rate, and saved as a new video. The "
                   "video it starts from stays as it is. Extend a video again and again to make one long shot, part by "
                   "part, and make a part again until it is right. Extend before smoothing or slowing a video: the new "
                   "part is made at 16 frames a second. The video's own frames are copied as they are, never encoded again, so "
                   "a video extended many times keeps its quality and colours. The new part is exactly what Wan makes from "
                   "the video's last frame: nothing changes its colours. Colour strength above 0 pulls the new part's colours "
                   "toward the last frame, for a model whose colours drift. The video's sound is kept; the new part is silent.",
    "tags": ["Video", "Image to Video", "Wan 2.2"],
    "applies_to": "videos", "menu": "Extend",  # the Extend menu of a video
    "keeps_source": True,  # the video before becomes an artifact of the longer one (Undo extension puts it back)
    "vram": 24,
    "tips": {  # what each setting of the window does, shown on its name
        "Prompt": "What happens in the new part. It starts as the video's latest prompt.",
        "Wan high-noise model": "The Wan 2.2 model that lays out the motion of the new part.",
        "Wan low-noise model": "The Wan 2.2 model that draws the detail. It follows the high-noise model you pick when that model has a pair.",
        "length": "How many frames the new part has. 81 frames is about five seconds at 16 frames a second. More frames take longer and more memory.",
        "colour method": "How the new part's colours are matched to the video's last frame when colour strength is above 0. mkl_lab keeps colours natural. histogram matches harder.",
        "colour strength": "0 leaves the new part exactly as Wan made it. Above 0, its colours are pulled toward the video's last frame: 1 matches fully, 0.5 halfway. The match is worked out on the first new frame, so it can shift the whole part when that frame is unlike the rest.",
    },
}


def build(b):
    w = Wan(b, "i2v", "She turns toward the window and smiles. The camera slowly pushes in.")
    with b.stage("Video"):
        video = b.add("LoadVideo", title="Video", file="example.mp4")[0]
        end = video_part(b, video, -1.0, 0.0, "The video's last second")  # the last frame alone is needed: never the whole video decoded
        last = b.add("ImageFromBatch", title="Last frame", image=end, batch_index=-1, length=1)[0]
        size = b.add("GetImageSize", title="Video size", image=last)
    with b.stage("Next part"):
        v = b.add("WanImageToVideo", title="Next part: size and length", positive=w.pos, negative=w.neg, vae=w.vae, start_image=last,
                  width=size[0], height=size[1], length=81, batch_size=1)
        # off unless asked (strength 0: the frames pass through untouched): the new part is what Wan makes from the last frame
        part = match_colours(b, w.sample(b, v[0], v[1], v[2]), last, "Next part: colours of the last frame", strength=0.0)
        rest = b.add("ImageFromBatch", title="Next part without its first frame", image=part, batch_index=1, length=4096)[0]
    with b.stage("Save"):
        # the video as it was, every packet copied, then the new part encoded like it: an ffmpeg merge, never the
        # video encoded again (a video extended many times keeps every earlier part exactly)
        joined = b.add("ShelfAppendVideo", title="The video and the next part", video=video, part=rest)[0]
        b.add("SaveVideo", video=joined, filename_prefix="video/ComfyShelf", format="auto", **{"format.codec": "auto"})
