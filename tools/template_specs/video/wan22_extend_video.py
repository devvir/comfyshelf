from .._parts import Wan, load_video, match_colours, save_video

SPEC = {
    "title": "Extend a video (Wan 2.2, 4 steps)",
    "purpose": "Five more seconds after the end of a video, from a prompt.",
    "description": "Wan 2.2 makes about five seconds that start from the last frame of the video, following the prompt. "
                   "The new part is joined to the end, at the video's size and frame rate, and saved as a new video. The "
                   "video it starts from stays as it is. Extend a video again and again to make one long shot, part by "
                   "part, and make a part again until it is right. Extend before smoothing or slowing a video: the new "
                   "part is made at 16 frames a second. The new part's colours are matched to the video's first frame, so they "
                   "do not drift. For a video whose colours already drifted, use Fix colours on it first. The new video has no sound.",
    "tags": ["Video", "Image to Video", "Wan 2.2"],
    "applies_to": "videos", "menu": "Extend",  # the Enhance menu of a video
    "keeps_source": True,  # the video before becomes an artifact of the longer one (Undo extension puts it back)
    "vram": 24,
}


def build(b):
    w = Wan(b, "i2v", "She turns toward the window and smiles. The camera slowly pushes in.")
    with b.stage("Video"):
        frames, _audio, fps = load_video(b)
        last = b.add("ImageFromBatch", title="Last frame", image=frames, batch_index=-1, length=1)[0]
        size = b.add("GetImageSize", title="Video size", image=last)
    with b.stage("Next part"):
        v = b.add("WanImageToVideo", title="Next part: size and length", positive=w.pos, negative=w.neg, vae=w.vae, start_image=last,
                  width=size[0], height=size[1], length=81, batch_size=1)
        first = b.add("ImageFromBatch", title="First frame", image=frames, batch_index=0, length=1)[0]
        part = match_colours(b, w.sample(b, v[0], v[1], v[2]), first, "Next part: colours of the first frame")
        rest = b.add("ImageFromBatch", title="Next part without its first frame", image=part, batch_index=1, length=4096)[0]
        video = b.add("ImageBatch", title="The video and the next part", image1=frames, image2=rest)[0]
    save_video(b, video, fps)
