from .._parts import load_video, save_video
from .._wan_more import MODELS  # noqa: F401 - their download links

FRAMES, STEP = 81, 76    # each part: 81 frames, starting 76 after the part before (VACE's longest)
OVERLAP = FRAMES - STEP  # the frames of the part before that each part continues from, kept as they were made
LONGEST = 832            # the longer side the face is drawn at (VACE's size); the result is the video's own size again
GROW = 12                # pixels the face's mask is widened by, at the working size: the edge of the face is drawn too
SOFT = 8                 # pixels the drawn face fades into the video over, so no seam shows

SPEC = {
    "title": "Fix a face (Wan VACE)",
    "purpose": "One face kept the same all through a video, as it is in the first frame. Nothing else changes.",
    "description": "In a long video a face slowly changes, part after part. This draws the face you pick again in every "
                   "frame, as it looks in the first frame, and keeps every other pixel of the video: clothes, hands, what "
                   "the person does, the background. Click the face on the first frame: SAM3 follows that person, and "
                   "their face, through the video. A face turned away has nothing to draw and is left as it is. The video "
                   "is made in parts of 81 frames, each joined to the part before. The new video has the same size, "
                   "frame rate and sound.",
    "tags": ["Video", "Video to Video", "Inpaint", "VACE", "Wan 2.1"],
    "applies_to": "videos", "menu": "Fix face",  # the Enhance menu of a video
    "points": ["Face"],  # a setting picked as points on the video's first frame (the window shows the frame)
    "parts": {"frames": FRAMES, "step": STEP},  # built for each video with as many parts as it needs (app/routes/applying.py)
    "vram": 24,
    "fixed": ["length"],  # each part's frames: what the parts are built for, not a setting
    "tips": {  # what each setting of the window does, shown on its name
        "Part to redraw": "What to draw again in every frame, in a few words, such as face, or face and hair. SAM3 finds "
                          "that part on the person you click. Everything else in the video stays as it is.",
        "Face": "Click the person's face on the first frame. Only that person is redrawn, even when others are in the video.",
        "Prompt": "How the redrawn part should look. The first frame decides the face, so this rarely needs changing.",
        "SAM3 model": "The model that finds the person and their face, and follows them through the video.",
        "Wan 2.1 VACE model": "The model that draws the face again in every frame.",
        "Longest side": "The size the part is drawn at, in pixels. Larger is sharper but slower, and needs more memory.",
    },
}


def build(b, parts: int = 2):
    with b.stage("Video"):
        frames, audio, fps = load_video(b)
        size = b.add("GetImageSize", title="Video size", image=frames)
        longest = b.add("PrimitiveInt", title="Longest side", value=LONGEST)[0]
        side = b.add("ComfyMathExpression", title="Longer side to make it at", expression="min(a, max(b, c))",
                     **{"values.a": longest, "values.b": size[0], "values.c": size[1]})[1]

    def working(x, title):  # the video's frames (or a mask of them) at the size VACE draws at
        small = b.add("ResizeImageMaskNode", title=f"{title} at the working size", input=x, resize_type="scale longer dimension",
                      scale_method="area", **{"resize_type.longer_size": side})[0]
        return b.add("ResizeImageMaskNode", title=f"{title}, sides divisible by 16", input=small, resize_type="scale to multiple",
                     scale_method="area", **{"resize_type.multiple": 16})[0]

    with b.stage("Models"):
        unet = b.add("UNETLoader", title="Wan 2.1 VACE model", unet_name="wan2.1_vace_14B_fp16.safetensors",
                     weight_dtype="fp8_e4m3fn")[0]  # held in half the memory: room for SAM3 and the frames on a 32 GB card
        fast = b.add("LoraLoaderModelOnly", title="CausVid LoRA", model=unet, lora_name="Wan21_CausVid_14B_T2V_lora_rank32.safetensors", strength_model=0.5)[0]
        model = b.add("ModelSamplingSD3", model=fast, shift=8)[0]
        clip = b.add("CLIPLoader", title="Wan text encoder", clip_name="umt5_xxl_fp8_e4m3fn_scaled.safetensors", type="wan", device="default")[0]
        vae = b.add("VAELoader", title="Wan VAE", vae_name="wan_2.1_vae.safetensors")[0]
        sam = b.add("CheckpointLoaderSimple", title="SAM3 model", ckpt_name="sam3.1_multiplex_fp16.safetensors")

    with b.stage("Face"):
        first = b.add("ImageFromBatch", title="First frame", image=frames, batch_index=0, length=1)[0]
        point = b.add("PrimitiveString", title="Face", value='[{"x": 416, "y": 240}]')[0]  # where it is on the first frame (pixels)
        person = b.add("SAM3_Detect", title="The person on the first frame", model=sam[0], image=first, positive_coords=point,
                       threshold=0.5, refine_iterations=2, individual_masks=False)[0]
        video = working(frames, "Video")
        followed = b.add("SAM3_VideoTrack", title="The person, followed through the video", images=video, model=sam[0],
                         initial_mask=working(person, "The person"), detection_threshold=0.5, max_objects=1, detect_interval=1)[0]
        what = b.add("CLIPTextEncode", title="Part to redraw", clip=sam[1], text="face")[0]
        faces = b.add("SAM3_VideoTrack", title="Every face, followed through the video", images=video, model=sam[0], conditioning=what,
                      detection_threshold=0.5, max_objects=8, detect_interval=1)[0]
        theirs = b.add("MaskComposite", title="The person's face", operation="and", x=0, y=0,
                       destination=b.add("SAM3_TrackToMask", track_data=faces, object_indices="")[0],
                       source=b.add("SAM3_TrackToMask", track_data=followed, object_indices="")[0])[0]
        drawn = b.add("GrowMask", title="The face and its edge", mask=theirs, expand=GROW, tapered_corners=True)[0]
        as_frames = b.add("MaskToImage", mask=drawn)[0]  # masks cut into parts as frames are
        wh = b.add("GetImageSize", title="Working size", image=video)
        start_face = b.add("ImageToMask", channel="red", image=b.add("ImageFromBatch", image=as_frames, batch_index=0, length=1)[0])[0]
        white = b.add("EmptyImage", width=wh[0], height=wh[1], batch_size=1, color=0xFFFFFF)[0]
        reference = b.add("ImageCompositeMasked", title="The face as it should look: the first frame's, on white", destination=white,
                          source=working(first, "First frame"), x=0, y=0, resize_source=False, mask=start_face)[0]

    with b.stage("Prompt"):
        pos = b.text(clip, "The same face all through the video, sharp and natural, with the same expression as the person's.", "Prompt")
        neg = b.text(clip, "", "Negative prompt (not used at CFG 1)")

    with b.stage("Frames"):
        n = size[2]
        made = None
        for k in range(parts):
            made = _part(b, k, parts, n, video, as_frames, reference, pos, neg, model, vae, wh, made)

    with b.stage("Save"):
        kept = b.add("ImageFromBatch", title="As many frames as the video", image=made, batch_index=0, length=n)[0]
        own = {"resize_type.width": size[0], "resize_type.height": size[1], "resize_type.crop": "disabled"}
        back = b.add("ShelfResizeVideo", title="The video's own size again", frames=kept, scale_by=1.0, megapixels=0.0, size_step=1,
                     width=size[0], height=size[1])[0]
        soft = b.add("ImageBlur", title="The face's edge, soft", image=as_frames, blur_radius=SOFT, sigma=SOFT / 2)[0]
        soft = b.add("ResizeImageMaskNode", title="The soft edge at the video's own size", input=soft, resize_type="scale dimensions",
                     scale_method="bilinear", **own)[0]
        out = b.add("ImageCompositeMasked", title="The new face on the video as it was", destination=frames, source=back, x=0, y=0,
                    resize_source=False, mask=b.add("ImageToMask", channel="red", image=soft)[0])[0]
    save_video(b, out, fps, audio)


def _part(b, k: int, parts: int, n, video, masks, reference, pos, neg, model, vae, wh, made):
    """Part k of the video, 81 frames: where it starts (the last part ends with the video); its first frames, the
    part before's last ones, kept as they were made (nothing drawn there); the frames made so far, this part's after them."""
    name = f"Part {k + 1}" if parts > 1 else "The video"
    with b.stage(name):
        start = b.add("ComfyMathExpression", title=f"{name}: first frame", expression=f"max(0, min({STEP * k}, a - {FRAMES}))", **{"values.a": n})[1]
        frames = b.add("ImageFromBatch", title=f"{name}: frames", image=video, batch_index=start, length=FRAMES)[0]
        face = b.add("ImageFromBatch", title=f"{name}: the face", image=masks, batch_index=start, length=FRAMES)[0]
        face = b.add("ImageToMask", channel="red", image=face)[0]
        if made is not None:  # its first frames: the part before's, kept; the face drawn in the rest
            after = b.add("ComfyMathExpression", title=f"{name}: first new frame", expression=f"a + {OVERLAP}", **{"values.a": start})[1]
            before = b.add("ImageFromBatch", title=f"{name}: frames it continues", image=made, batch_index=start, length=OVERLAP)[0]
            rest = b.add("ImageFromBatch", title=f"{name}: its new frames", image=video, batch_index=after, length=STEP)[0]
            frames = b.add("BatchImagesNode", title=f"{name}: frames to draw on", **{"images.image0": before, "images.image1": rest})[0]
            masked = b.add("ImageFromBatch", image=masks, batch_index=start, length=OVERLAP)[0]
            masked = b.add("ImageToMask", channel="red", image=masked)[0]
            none = b.add("MaskComposite", title=f"{name}: nothing drawn in the frames it continues", destination=masked, source=masked,
                         operation="subtract", x=0, y=0)[0]
            ahead = b.add("ImageToMask", channel="red", image=b.add("ImageFromBatch", image=masks, batch_index=after, length=STEP)[0])[0]
            face = b.add("BatchMasksNode", title=f"{name}: where the face is drawn", **{"masks.mask0": none, "masks.mask1": ahead})[0]
        v = b.add("WanVaceToVideo", title=f"{name}: the face drawn again", positive=pos, negative=neg, vae=vae, width=wh[0], height=wh[1],
                  length=FRAMES, batch_size=1, strength=1.0, control_video=frames, control_masks=face, reference_image=reference)
        z = b.add("KSampler", title=f"{name}: draw", model=model, positive=v[0], negative=v[1], latent_image=v[2], seed=0, steps=4, cfg=1.0,
                  sampler_name="uni_pc", scheduler="simple", denoise=1.0)[0]
        z = b.add("TrimVideoLatent", samples=z, trim_amount=v[3])[0]
        out = b.add("VAEDecode", samples=z, vae=vae)[0]
        if made is None:
            return out
        new = b.add("ImageFromBatch", title=f"{name}: its new frames, drawn", image=out, batch_index=OVERLAP, length=4096)[0]
        keep = b.add("ComfyMathExpression", title=f"{name}: frames kept before it", expression=f"a + {OVERLAP}", **{"values.a": start})[1]
        head = b.add("ImageFromBatch", title=f"{name}: the video before it", image=made, batch_index=0, length=keep)[0]
        return b.add("BatchImagesNode", title=f"Up to {name.lower()}", **{"images.image0": head, "images.image1": new})[0]
