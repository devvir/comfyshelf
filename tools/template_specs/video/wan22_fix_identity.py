from .._parts import load_video, save_video

FRAMES, STEP = 81, 76    # each part: 81 frames, starting 76 after the part before (SCAIL-2 is trained so)
OVERLAP = FRAMES - STEP  # the frames of the part before that each part continues from
LONGEST = 896            # the longer side it is made at (SCAIL-2's size); the result is the video's own size again

SPEC = {
    "title": "Replace a person (SCAIL-2)",
    "purpose": "One person drawn again all through a video, as they are in its first frame: face, body and clothes.",
    "description": "In a long video a face slowly changes, part after part. SCAIL-2 draws the person you pick again in "
                   "every frame, as they look in the first frame, keeping their motion and everything around them. "
                   "Click the person on the first frame: SAM3 finds them and follows them through the video. The video "
                   "is made in parts of 81 frames, each joined to the part before. The new video has the same size, "
                   "frame rate and sound. The person is drawn from their pose, so what their clothes do (a jacket taken "
                   "off) is not kept: to keep everything but the face, use Fix face.",
    "tags": ["Video", "Video to Video", "SCAIL-2", "Wan 2.1"],
    "applies_to": "videos", "menu": "Replace person",  # the Enhance menu of a video
    "points": ["Person"],  # a setting picked as points on the video's first frame (the window shows the frame)
    "parts": {"frames": FRAMES, "step": STEP},  # built for each video with as many parts as it needs (app/routes/applying.py)
    "vram": 24,
    "tips": {  # what each setting of the window does, shown on its name
        "Prompt": "What the video shows. It starts as the video's latest prompt.",
        "Person": "Click the person on the first frame. Only that person is drawn again, even when others are in the video.",
        "SAM3 model": "The model that finds the person and follows them through the video.",
        "SCAIL-2 model": "The model that draws the person again from their pose in each frame.",
        "Longest side": "The size the person is drawn at, in pixels. Larger is sharper but slower, and needs more memory.",
        "colour method": "How each part's colours are matched to the last frame of the part before. mkl_lab keeps colours natural. histogram matches harder.",
        "colour strength": "How closely each part's colours follow the part before. 1 matches fully, 0.5 halfway, and 0 leaves them as made.",
    },
}


def build(b, parts: int = 2):
    with b.stage("Video"):
        frames, audio, fps = load_video(b)
        size = b.add("GetImageSize", title="Video size", image=frames)
        longest = b.add("PrimitiveInt", title="Longest side", value=LONGEST)[0]
        side = b.add("ComfyMathExpression", title="Longer side to make it at", expression="min(a, max(b, c))",
                     **{"values.a": longest, "values.b": size[0], "values.c": size[1]})[1]

    def working(x, title):  # the video's frames (or a mask of them) at the size SCAIL-2 makes it at
        small = b.add("ResizeImageMaskNode", title=f"{title} at the working size", input=x, resize_type="scale longer dimension",
                      scale_method="area", **{"resize_type.longer_size": side})[0]
        return b.add("ResizeImageMaskNode", title=f"{title}, sides divisible by 32", input=small, resize_type="scale to multiple",
                     scale_method="area", **{"resize_type.multiple": 32})[0]

    with b.stage("Models"):
        unet = b.add("UNETLoader", title="SCAIL-2 model", unet_name="wan2.1_14B_SCAIL_2_int8_convrot.safetensors", weight_dtype="default")
        dpo = b.add("LoraLoaderModelOnly", title="SCAIL-2 quality LoRA", model=unet[0], lora_name="wan2.1_SCAIL_2_DPO_lora_bf16.safetensors", strength_model=1.0)
        fast = b.add("LoraLoaderModelOnly", title="6-step LoRA", model=dpo[0],
                     lora_name="lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors", strength_model=0.8)
        model = b.add("ModelSamplingSD3", model=fast[0], shift=5)[0]
        clip = b.add("CLIPLoader", clip_name="umt5_xxl_fp8_e4m3fn_scaled.safetensors", type="wan", device="default")[0]
        vae = b.add("VAELoader", vae_name="wan_2.1_vae.safetensors")[0]
        vision = b.add("CLIPVisionLoader", clip_name="clip_vision_h.safetensors")[0]
        sam = b.add("CheckpointLoaderSimple", title="SAM3 model", ckpt_name="sam3.1_multiplex_fp16.safetensors")[0]
        sigmas = b.add("BasicScheduler", model=model, scheduler="simple", steps=6, denoise=1.0)[0]
        sampler = b.add("KSamplerSelect", sampler_name="euler")[0]

    with b.stage("Person"):
        first = b.add("ImageFromBatch", title="First frame", image=frames, batch_index=0, length=1)[0]
        person = b.add("PrimitiveString", title="Person", value='[{"x": 416, "y": 240}]')[0]  # where they are on the first frame (pixels)
        found = b.add("SAM3_Detect", title="The person on the first frame", model=sam, image=first, positive_coords=person,
                      threshold=0.5, refine_iterations=2, individual_masks=False)[0]
        video = working(frames, "Video")
        mask = working(found, "The person")
        reference = working(first, "First frame")
        track = b.add("SAM3_VideoTrack", title="The person, followed through the video", images=video, model=sam, initial_mask=mask,
                      detection_threshold=0.5, max_objects=1, detect_interval=1)[0]
        colored = b.add("SCAIL2ColoredMask", title="The person's masks", driving_track_data=track, ref_track_data=mask,
                        object_indices="", sort_by="left_to_right", replacement_mode=True)
        seen = b.add("CLIPVisionEncode", clip_vision=vision, image=reference, crop="none")[0]
        wh = b.add("GetImageSize", title="Working size", image=reference)

    with b.stage("Prompt"):
        pos = b.text(clip, "A person moves naturally in the scene, the same face and clothes all through the video.", "Prompt")
        neg = b.text(clip, "", "Negative prompt (not used at CFG 1)")

    with b.stage("Frames"):
        n = size[2]
        made = None
        for k in range(parts):
            made = _part(b, k, parts, n, video, colored, reference, seen, pos, neg, model, (sigmas, sampler), vae, wh, made)

    with b.stage("Save"):
        kept = b.add("ImageFromBatch", title="As many frames as the video", image=made, batch_index=0, length=n)[0]
        back = b.add("ShelfResizeVideo", title="The video's own size again", frames=kept, scale_by=1.0, megapixels=0.0, size_step=1,
                     width=size[0], height=size[1])[0]
    save_video(b, back, fps, audio)


def _part(b, k: int, parts: int, n, video, colored, reference, seen, pos, neg, model, schedule, vae, wh, made):
    """Part k of the video, 81 frames: where it starts (the last part ends with the video); the frames the part before
    made, continued from; the frames made so far, this part's joined after them."""
    name = f"Part {k + 1}" if parts > 1 else "The video"
    with b.stage(name):
        start = b.add("ComfyMathExpression", title=f"{name}: first frame", expression=f"max(0, min({STEP * k}, a - {FRAMES}))", **{"values.a": n})[1]
        pose = b.add("ImageFromBatch", title=f"{name}: frames", image=video, batch_index=start, length=FRAMES)[0]
        pose_mask = b.add("ImageFromBatch", title=f"{name}: the person's mask", image=colored[0], batch_index=start, length=FRAMES)[0]
        before = b.add("ImageFromBatch", title=f"{name}: frames it continues", image=made, batch_index=start, length=OVERLAP)[0] if made else None
        s = b.add("WanSCAILToVideo", title=f"{name}: SCAIL-2", positive=pos, negative=neg, vae=vae, width=wh[0], height=wh[1],
                  length=FRAMES, batch_size=1, pose_strength=1.0, pose_start=0.0, pose_end=1.0, video_frame_offset=0, previous_frame_count=OVERLAP,
                  pose_video=pose, pose_video_mask=pose_mask, replacement_mode=True, reference_image=reference, reference_image_mask=colored[1],
                  clip_vision_output=seen, **({"previous_frames": before} if before else {}))
        sigmas, sampler = schedule
        z = b.add("SamplerCustom", title=f"{name}: draw", model=model, add_noise=True, noise_seed=0, cfg=1.0, positive=s[0], negative=s[1],
                  sampler=sampler, sigmas=sigmas, latent_image=s[2])
        frames = b.add("VAEDecode", samples=z[0], vae=vae)[0]
        if made is None:
            return frames
        new = b.add("ImageFromBatch", title=f"{name}: its new frames", image=frames, batch_index=OVERLAP, length=4096)[0]
        last = b.add("ImageFromBatch", title=f"{name}: last frame before it", image=before, batch_index=-1, length=1)[0]
        # the change that takes the part's first new frame to the last frame before it, applied to all its frames alike:
        # no jump at the seam, and what changes within the part stays (matched frame by frame, every frame was forced
        # to that one frame's colours, whatever it showed)
        matched = b.add("ColorTransfer", title=f"{name}: colours matched to the part before", image_target=new, image_ref=last,
                        method="reinhard_lab", source_stats="target_frame", strength=1.0, **{"source_stats.target_index": 0})[0]
        keep = b.add("ComfyMathExpression", title=f"{name}: frames kept before it", expression=f"a + {OVERLAP}", **{"values.a": start})[1]
        head = b.add("ImageFromBatch", title=f"{name}: the video before it", image=made, batch_index=0, length=keep)[0]
        return b.add("BatchImagesNode", title=f"Up to {name.lower()}", **{"images.image0": head, "images.image1": matched})[0]

