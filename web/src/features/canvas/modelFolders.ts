// Which folder of the models folder a node's model input reads (ComfyUI's loaders): where a model found for it
// goes. By node type and input, else by input name alone; unknown ones go where the model's source says.
const BY_NODE: Record<string, Record<string, string>> = {
  UpscaleModelLoader: { model_name: 'upscale_models' },
  CLIPVisionLoader: { clip_name: 'clip_vision' },
  StyleModelLoader: { style_model_name: 'style_models' },
  GLIGENLoader: { gligen_name: 'gligen' },
  HypernetworkLoader: { hypernetwork_name: 'hypernetworks' },
  PhotoMakerLoader: { photomaker_model_name: 'photomaker' },
};
const BY_INPUT: Record<string, string> = {
  ckpt_name: 'checkpoints', lora_name: 'loras', vae_name: 'vae', unet_name: 'diffusion_models', control_net_name: 'controlnet',
  clip_name: 'text_encoders', clip_name1: 'text_encoders', clip_name2: 'text_encoders', clip_name3: 'text_encoders', clip_name4: 'text_encoders',
  model_path: 'diffusion_models', upscale_model: 'upscale_models', embedding: 'embeddings',
};

export const folderOf = (node: string, input: string): string | undefined => BY_NODE[node]?.[input] ?? BY_INPUT[input];
