"""A 3D model from one picture, with Pixal3D or TRELLIS.2: ComfyUI's own "Pixal3D & TRELLIS.2: Image to Model" workflow,
with its settings, laid out as a ComfyShelf template. The model is made in three passes (where it is, its shape, its
colours), then its surface is made lighter and given textures."""
HF = "https://huggingface.co"
MODELS = {
    "pixal3d_int8_convrot.safetensors": ("diffusion_models", f"{HF}/Comfy-Org/Pixal3D/resolve/main/diffusion_models/pixal3d_int8_convrot.safetensors"),
    "trellis_2_int8_convrot.safetensors": ("diffusion_models", f"{HF}/Comfy-Org/TRELLIS.2/resolve/main/diffusion_models/trellis_2_int8_convrot.safetensors"),
    "trellis_2_shape_vae_bf16.safetensors": ("vae", f"{HF}/Comfy-Org/Pixal3D/resolve/main/vae/trellis_2_shape_vae_bf16.safetensors"),
    "trellis_2_texture_vae_bf16.safetensors": ("vae", f"{HF}/Comfy-Org/Pixal3D/resolve/main/vae/trellis_2_texture_vae_bf16.safetensors"),
}
TIPS = {
    "Picture of the object": "One object, whole and in plain sight. What is behind it is removed before the model is made.",
    "seed": "Another number gives another model of the same picture.",
    "Triangles": "How many triangles the model's surface is made of. Fewer make a smaller file that opens faster, with less fine detail.",
    "Texture size": "The side of the model's textures, in pixels. 2048 makes a smaller file. 4096 keeps the most detail.",
}

SPEC = {
    "title": "Image to 3D model (Pixal3D)",
    "purpose": "Make a 3D model of what a picture shows.",
    "description": "Give it a picture of one object, a character or a piece of furniture. Pixal3D makes a 3D model of it that "
                   "follows the picture closely, with its colours as textures. The model is saved as a GLB file, which the "
                   "gallery shows and games and 3D programs open. A model takes a few minutes.",
    "tags": ["3D", "Image to 3D", "Pixal3D"],
    "vram": 24,
    "usual": True,
    "tips": {**TIPS, "Pixal3D model": "The model that makes the 3D model. Pixal3D follows the picture more closely than TRELLIS.2."},
}


def model(b, trellis: bool = False):
    """trellis: TRELLIS.2 itself, where Pixal3D (made on it) reads the picture's camera too."""
    unet = b.add("UNETLoader", title="TRELLIS.2 model" if trellis else "Pixal3D model", weight_dtype="default",
                 unet_name="trellis_2_int8_convrot.safetensors" if trellis else "pixal3d_int8_convrot.safetensors")[0]
    vision = b.add("CLIPVisionLoader", clip_name="dino_v3_L_naf_fp32.safetensors")[0]
    shape_vae = b.add("VAELoader", title="Shape VAE", vae_name="trellis_2_shape_vae_bf16.safetensors")[0]
    texture_vae = b.add("VAELoader", title="Texture VAE", vae_name="trellis_2_texture_vae_bf16.safetensors")[0]
    with b.stage("Picture"):
        picture = b.add("LoadImage", title="Picture of the object", image="example.png")[0]
        remover = b.add("LoadBackgroundRemovalModel", bg_removal_name="birefnet.safetensors")[0]
        mask = b.add("RemoveBackground", title="The object alone", bg_removal_model=remover, image=picture)[0]
        alone = b.add("ImageCropToMask", title="The object, centred", images=picture, masks=mask, width=1024, height=1024, pad_factor=1.1,
                      grow_mask=0, background="#000000")[0]
        if trellis:
            cond = b.add("Trellis2Conditioning", clip_vision_model=vision, image=alone)
        else:
            moge = b.add("LoadMoGeModel", model_name="moge_2_vitl_normal_fp16.safetensors")[0]
            seen = b.add("MoGeInference", title="How the picture was taken", moge_model=moge, image=alone, resolution_level=9, fov_x_degrees=0,
                         batch_size=4, force_projection=True, apply_mask=True, refine_steps=3)[0]
            angle = b.add("MoGeGeometryToFOV", moge_geometry=seen, axis="horizontal", unit="degrees")[0]
            cond = b.add("Pixal3DConditioning", clip_vision_model=vision, image=alone, camera_angle_x=angle)
    with b.stage("Where it is"):
        m = b.add("CFGOverride", model=unet, cfg=1, start_percent=0.667, end_percent=1)[0]
        m = b.add("RescaleCFG", model=m, multiplier=0.7)[0]
        m = b.add("ModelSamplingSD3", model=m, shift=5)[0]
        empty = b.add("EmptyTrellis2LatentStructure", batch_size=1)[0]
        s = b.add("KSampler", model=m, positive=cond[0], negative=cond[1], latent_image=empty, seed=0, steps=12, cfg=7.5, sampler_name="euler",
                  scheduler="normal", denoise=1.0)[0]
        voxel = b.add("VaeDecodeStructureTrellis2", samples=s, vae=shape_vae, resolution="32")[0]
    with b.stage("Shape"):
        m = b.add("CFGOverride", model=unet, cfg=1, start_percent=0.769, end_percent=1)[0]
        m = b.add("RescaleCFG", model=m, multiplier=0.5)[0]
        first = b.add("Trellis2ShapeStage", positive=cond[0], negative=cond[1], voxel=voxel)
        coarse = b.add("KSampler", title="Shape", model=m, positive=first[0], negative=first[1], latent_image=first[2], seed=0, steps=20, cfg=7.5,
                       sampler_name="euler", scheduler="normal", denoise=1.0)[0]
        finer = b.add("Trellis2UpsampleStage", positive=first[0], negative=first[1], shape_latent=coarse, vae=shape_vae, target_resolution=1536)
        fine = b.add("KSampler", title="Shape, finer", model=m, positive=finer[0], negative=finer[1], latent_image=finer[2], seed=0, steps=12, cfg=7.5,
                     sampler_name="euler", scheduler="simple", denoise=1.0)[0]
        shape = b.add("VaeDecodeShapeTrellis", samples=fine, vae=shape_vae)
    with b.stage("Colours"):
        stage = b.add("Trellis2TextureStage", positive=finer[0], negative=finer[1], shape_latent=fine)
        s = b.add("KSampler", title="Colours", model=unet, positive=stage[0], negative=stage[1], latent_image=stage[2], seed=0, steps=12, cfg=1.0,
                  sampler_name="euler", scheduler="normal", denoise=1.0)[0]
        colours = b.add("VaeDecodeTextureTrellis", samples=s, vae=texture_vae, shape_subdivides=shape[1])[0]
    with b.stage("Surface"):
        whole = b.add("RemeshMesh", title="One closed surface", mesh=shape[0], resolution=768, sign_mode="solid", band=1.0, project_back=0.0, fix_poles=False,
                      smooth_iters=20, drop_small_components=0.01, precluster_max_verts=20000000, **{"sign_mode.fill": 20.0, "sign_mode.qef": False})[0]
        triangles = b.add("PrimitiveInt", title="Triangles", value=700000)[0]
        light = b.add("DecimateMesh", title="Fewer triangles", mesh=whole, target_face_count=triangles, placement_mode="midpoint")[0]
        smooth = b.add("MeshSmoothNormals", mesh=light, crease_angle=180)[0]
    with b.stage("Textures"):
        side = b.add("PrimitiveInt", title="Texture size", value=4096)[0]
        flat = b.add("UnwrapMesh", title="The surface laid flat", mesh=smooth, segmenter="pec", resolution=side, padding=1, weld_distance=0.0002)[0]
        baked = b.add("BakeTextureFromVoxel", mesh=flat, voxel_colors=colours, reference_mesh=shape[0], texture_size=side)
        relief = b.add("BakeNormalMapFromMesh", low_poly=flat, high_poly=whole, resolution=2048, cage_distance=0.05, ignore_backfaces=True)[0]
        shadow = b.add("BakeAmbientOcclusion", low_poly=flat, high_poly=whole, resolution=1024, samples=64, max_distance=0.71, strength=1.0, bias=0.01)[0]
        done = b.add("ApplyTextureToMesh", mesh=flat, base_color=baked[0], metallic=baked[1], roughness=baked[2], occlusion=shadow, normal_map=relief)[0]
        done = b.add("MeshSmoothNormals", mesh=done, crease_angle=180)[0]
    with b.stage("Save"):
        b.add("SaveGLB", mesh=done, filename_prefix="ComfyShelf")


def build(b):
    model(b)
