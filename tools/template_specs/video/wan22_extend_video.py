from .._parts import Wan, continue_colours, video_part

SPEC = {
    "title": "Extend a video (Wan 2.2, 4 steps)",
    "purpose": "Five more seconds after the end of a video, from a prompt.",
    "description": "Wan 2.2 makes about five seconds that start from the last frame of the video, following the prompt. "
                   "The new part is joined to the end, at the video's size and frame rate, and saved as a new video. The "
                   "video it starts from stays as it is. Extend a video again and again to make one long shot, part by "
                   "part, and make a part again until it is right. Extend before smoothing or slowing a video: the new "
                   "part is made at 16 frames a second, and moves less evenly in a video of another rate. The video's own frames are copied as they are, never encoded again, so "
                   "a video extended many times keeps its quality and colours. Wan draws what it makes with a little more "
                   "contrast and colour than the picture it starts from, which would show as a jump where the new part "
                   "begins: that step is measured on the first new frames and taken out of the whole new part, so it goes "
                   "on in the colours the video ends on. The video's sound is kept; the new part is silent.",
    "tags": ["Video", "Image to Video", "Wan 2.2"],
    "applies_to": "videos", "menu": "Extend",  # the Extend menu of a video
    "keeps_source": True,  # the video before becomes an artifact of the longer one (Undo extension puts it back)
    "instead_of": "wan22_image_to_video",  # the same workflow, made for this: not offered twice in the Extend menu
    "vram": 24,
    "tips": {  # what each setting of the window does, shown on its name
        "Prompt": "What happens in the new part. It starts as the video's latest prompt.",
        "Wan high-noise model": "The Wan 2.2 model that lays out the motion of the new part.",
        "Wan low-noise model": "The Wan 2.2 model that draws the detail. It follows the high-noise model you pick when that model has a pair.",
        "length": "How many frames the new part has. 81 frames is about five seconds at 16 frames a second. More frames take longer and more memory.",
        "colour strength": "How closely the new part's colours follow the colours the video ends on. 1 takes the jump at the seam out fully, and 0 leaves the new part as Wan made it.",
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
        # the part's frame 0 is the last frame again; its first new frames, a quarter of a second on, show the same
        # thing in Wan's own look: the step between the two is what is taken out of the whole part
        part = continue_colours(b, w.sample(b, v[0], v[1], v[2]), last, "Next part: the colours the video ends on")
        clip = b.add("CreateVideo", title="Next part, at Wan's 16 frames a second", images=part, fps=16)[0]
    with b.stage("Save"):
        # the video as it was, every packet copied, then the new part encoded like it: an ffmpeg merge, never the
        # video encoded again (a video extended many times keeps every earlier part exactly)
        # (it leaves out the part's first frame, the one both share, and shows a part of 16 frames a second at its own
        # speed in a video of any other rate; the colours are done already)
        joined = b.add("ShelfExtendVideo", title="The video and the next part", video=video, part=clip, last_frame=last, colour_strength=0.0)[0]
        b.add("SaveVideo", video=joined, filename_prefix="video/ComfyShelf", format="auto", **{"format.codec": "auto"})
