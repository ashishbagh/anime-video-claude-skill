"""Paint keyframes for a song video with a free, open-source image model (no paid APIs).

Runs on Apple Silicon (MPS), NVIDIA (CUDA) or CPU; picks the fastest available device.

  python3 keyframes.py shots.json out_dir [--model dreamshaper-xl] [--seeds 5,17] [--w 1344 --h 768]

shots.json: {"style": "...prefix...", "negative": "...", "shots": {"s2-chorus1": "prompt", ...}}

Models (Hugging Face ids, downloaded once to ~/.cache/huggingface):
  dreamshaper-xl   Lykon/dreamshaper-xl-lightning   SDXL, 3D animated-movie / stylized cartoon, ~6 steps
  sdxl             stabilityai/stable-diffusion-xl-base-1.0 + SDXL-Lightning 8-step LoRA
  anime            gsdf/Counterfeit-V2.5 + LCM LoRA  SD 1.5, painterly anime, 8 steps (what the CPU build used)
  animagine-xl     cagliostrolab/animagine-xl-4.0     SDXL anime, crisp line art at 1344x768, 28 steps Euler a (slow, sharpest anime)
"""
import argparse, json, os, time
import torch

MODELS = {
    "dreamshaper-xl": dict(repo="Lykon/dreamshaper-xl-lightning", xl=True, steps=6, cfg=2.0),
    "sdxl": dict(repo="stabilityai/stable-diffusion-xl-base-1.0", xl=True, steps=8, cfg=1.0,
                 lora=("ByteDance/SDXL-Lightning", "sdxl_lightning_8step_lora.safetensors")),
    "animagine-xl": dict(repo="cagliostrolab/animagine-xl-4.0", xl=True, steps=28, cfg=5.0, euler_a=True),
    "anime": dict(repo="gsdf/Counterfeit-V2.5", xl=False, steps=8, cfg=1.8,
                  lora=("latent-consistency/lcm-lora-sdv1-5", "pytorch_lora_weights.safetensors"), lcm=True),
}


def device():
    if torch.backends.mps.is_available():
        return "mps", torch.float16
    if torch.cuda.is_available():
        return "cuda", torch.float16
    torch.set_num_threads(os.cpu_count() or 4)
    return "cpu", torch.float32


def load(name):
    from diffusers import (StableDiffusionPipeline, StableDiffusionXLPipeline, LCMScheduler,
                           DPMSolverMultistepScheduler, EulerDiscreteScheduler)
    m = MODELS[name]
    dev, dt = device()
    P = StableDiffusionXLPipeline if m["xl"] else StableDiffusionPipeline
    kw = {} if m["xl"] else {"safety_checker": None}
    if m["xl"] and dt == torch.float16:
        # The stock SDXL VAE upcasts to fp32 to decode, which swaps a 16 GB Mac until it is killed.
        from diffusers import AutoencoderKL
        kw["vae"] = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=dt)
    pipe = P.from_pretrained(m["repo"], torch_dtype=dt, **kw)
    if "lora" in m:
        pipe.load_lora_weights(m["lora"][0], weight_name=m["lora"][1]); pipe.fuse_lora()
    if m.get("lcm"):
        pipe.scheduler = LCMScheduler.from_config(pipe.scheduler.config)
    elif m.get("euler_a"):
        from diffusers import EulerAncestralDiscreteScheduler
        pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)
    elif name == "sdxl":
        pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
    else:
        pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True,
                                                                 algorithm_type="dpmsolver++", final_sigmas_type="sigma_min")
    pipe.to(dev)
    if m["xl"] and dev == "mps":
        pipe.vae.enable_tiling()
        pipe.enable_attention_slicing()
    return pipe, m, dev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shots"); ap.add_argument("out")
    ap.add_argument("--model", default="animagine-xl", choices=MODELS)
    ap.add_argument("--seeds", default="5,17")
    ap.add_argument("--w", type=int); ap.add_argument("--h", type=int)
    ap.add_argument("--only", help="comma-separated shot ids")
    a = ap.parse_args()
    spec = json.load(open(a.shots))
    pipe, m, dev = load(a.model)
    w = a.w or (1344 if m["xl"] else 768); h = a.h or (768 if m["xl"] else 512)
    os.makedirs(a.out, exist_ok=True)
    only = set(a.only.split(",")) if a.only else None
    print(f"model {a.model} on {dev}, {w}x{h}", flush=True)
    for sid, p in spec["shots"].items():
        if only and sid not in only:
            continue
        for seed in [int(s) for s in a.seeds.split(",")]:
            f = os.path.join(a.out, f"{sid}_{seed}.png")
            if os.path.exists(f):
                continue
            t = time.time()
            g = torch.Generator("cpu").manual_seed(seed)
            neg = spec.get("negative", "")
            for tag in spec.get("allow", {}).get(sid, []):   # per-shot exceptions to the shared negative
                neg = neg.replace(f" {tag},", "").replace(f"{tag}, ", "")
            pipe(spec.get("style", "") + p, negative_prompt=neg, width=w, height=h,
                 num_inference_steps=m["steps"], guidance_scale=m["cfg"], generator=g).images[0].save(f)
            print(sid, seed, round(time.time() - t, 1), "s", flush=True)


if __name__ == "__main__":
    main()
