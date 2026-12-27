# Model selection

Checked 27 December 2026. The goal is a single NVIDIA machine that can create media with local weights. Choices account for the published comparisons, input controls, license, download access and whether the pinned ComfyUI build can run the graph without custom nodes.

The leaderboards measure particular endpoints. The studio uses smaller weights, local prompts and its own resolution and step settings. The scores below describe the published runs. No head-to-head quality scores were measured for the Studio builds.

## Images

[Ming Image 0.2 Design](https://huggingface.co/inclusionAI/Ming-Image-0.2-Design) led [Artificial Analysis open-weight text-to-image](https://artificialanalysis.ai/image/leaderboard/text-to-image/open-weights) at 1094 ± 12, followed by MiniMax H3 Image at 1064 ± 13, Qwen Image 2.1 at 1046 ± 11 and FLUX 3 Image Klein at 1037 ± 11. This is a generation comparison. Editing is a separate task.

| ID | Best use in Studio | Standalone weights |
| --- | --- | --- |
| `ming` | Default for illustration, design and lettering. [Comfy INT8](https://huggingface.co/Comfy-Org/Ming-Image) with Ling Mini 2.0, 12 steps, direct prompts. The upstream model is MIT licensed. | 25.94 GB |
| `qwen`, `edit` | [Qwen Image 2.1](https://huggingface.co/Qwen/Qwen-Image-2.1) for generation and instruction-based edits to one image. Both graphs share the same INT8 weights. Qwen Research terms. | 17.28 GB together |
| `zimage` | [Z-Image Turbo](https://huggingface.co/Comfy-Org/Z-Image-Turbo) for quick drafts. BF16 diffusion model. Apache 2.0. | 20.69 GB |

[H3 Image](https://huggingface.co/MiniMaxAI/MiniMax-H3-Image) would require a substantially larger model and encoder. [FLUX 3 Image Klein](https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy) and [Ideogram 4.6 dev](https://huggingface.co/ideogram-ai/Ideogram-4.6-dev) introduce access steps on a fresh machine. Studio only downloads public, ungated files.

## Songs

[ACE Music v1 Flash](https://huggingface.co/ACE-Music/ACE-Music-V1-Flash) reports a SongBench mean of 6.582 against 6.494 for YuE2 in its own evaluation on [WildSongBench](https://huggingface.co/datasets/m-a-p/WildSongBench). The [YuE2 paper](https://arxiv.org/abs/2609.33757) reports 6.73 in a separate evaluation. Sampling, selection and scoring differ. There is no clear winner for every language, singer and genre. Both evaluations use predominantly English and Chinese material.

| ID | Best use in Studio | Standalone weights |
| --- | --- | --- |
| `flash` | Default for a complete song from a style description and lyrics. INT8. ACE Music community license. | 6.92 GB |
| `step` | [ACE-Step 1.5 Turbo](https://huggingface.co/Comfy-Org/ACE-Step-1.5) offers explicit language and tempo. Apache 2.0. | 10.03 GB |
| `music3` | [MiniMax Music 3](https://huggingface.co/Comfy-Org/MiniMax-Music-3) for caption and lyric control with a pruned INT8 text encoder, FP16 diffusion and tiled audio decoding. Apache 2.0. | 14.33 GB |
| `yue` | [YuE2 3B](https://huggingface.co/m-a-p/YuE2-3B) with a symbolic composition stage before audio rendering. INT8. **CC BY-NC 4.0, noncommercial.** | 3.96 GB |

## 3D

[Rapidata's image-to-3D preference study](https://www.benchmark.ai/image-to-3d) placed Tripo H3.5 first overall. Among the local choices, TRELLIS.2 ranked 10th, Pixal3D 12th and Hunyuan3D 2.1 15th. A preference rank says little about topology, UV seams or accuracy on hidden surfaces. Inspect the GLB in Blender before production.

| ID | Best use in Studio | Standalone weights |
| --- | --- | --- |
| `trellis` | [Microsoft TRELLIS.2](https://huggingface.co/microsoft/TRELLIS.2-4B) for a textured object from a single view. Default. | 8.96 GB |
| `pixal` | [TencentARC Pixal3D](https://huggingface.co/TencentARC/Pixal3D) for a second reconstruction with an additional geometry estimator. | 9.95 GB |
| `hunyuan` | [Hunyuan3D 2.1](https://huggingface.co/Comfy-Org/Hunyuan-3D-2.1) for shape only. Tencent community license. | 7.37 GB |

TRELLIS.2 and Pixal3D share their vision encoder, background removal and decoders. Both main models list MIT. Check the terms of each auxiliary model too, including [DINOv3](https://github.com/facebookresearch/dinov3), [BiRefNet](https://github.com/ZhengPeng7/BiRefNet) and [MoGe](https://github.com/microsoft/MoGe). [Direct3D-V3 1.1](https://huggingface.co/wushuang98/Direct3D-V3-1.1) is another candidate for fine geometry. Its recommended workflow adds aligned normal or clay inputs and a separate albedo stage. The current presets take one ordinary image.

## Video

[Artificial Analysis open-weight text-to-video](https://artificialanalysis.ai/video/leaderboard/text-to-video/open-weights) places MiniMax H3 at 768p (1162 ± 11) and Hyperflow H3 (1157 ± 12) at the top, with overlapping intervals. Pika H3 Flex, LTX-2.5 Fast and LTX-2.5 Pro follow. The local H3 preset starts at 832 × 480 to fit more cards. Its output should be evaluated separately from the 768p entry.

| ID | Best use in Studio | Standalone weights |
| --- | --- | --- |
| `h3` | [MiniMax H3](https://huggingface.co/MiniMaxAI/MiniMax-H3) generates picture and sound together. [Comfy build](https://huggingface.co/Comfy-Org/MiniMax-H3) with pruned INT8 diffusion, NVFP4 AWQ encoder and 20 steps. MiniMax H3 community terms. | 40.07 GB |
| `wan` | [Wan 2.2 TI2V 5B](https://huggingface.co/Comfy-Org/Wan-2.2) for lighter, silent generation. FP16 diffusion, FP8 encoder, 20 steps. Apache 2.0. | 18.14 GB |

Both accept an optional first frame. At 24 fps, the graphs round durations up to a valid frame count. H3 uses 17n + 5 and Wan uses 4n + 1. Add a soundtrack in Kdenlive to put the same song under several shots.

## Reproducibility

[The manifest](runtime/models.json) names the repository, revision, exact file, byte count and SHA-256 of each download. Standalone totals include shared components. `./studio plan --profile ming,edit,flash,trellis,h3` counts each file once. These totals describe disk space. GPU and host memory use depend on the model, the frame size, clip length and concurrent editors.

The [API graphs](runtime/graphs) adapt [Comfy's workflow templates](https://github.com/Comfy-Org/workflow_templates/tree/0b7d926a3ea5e40a26e930dae06813d79c572b45/templates) for [ComfyUI 0.50.0](https://github.com/Comfy-Org/ComfyUI/tree/908b255d84823bcd8449ce149bdd1ef3706a6490). The [template license](runtime/graphs/LICENSE) covers those templates. Each model has its own terms. Recheck the linked terms before commercial use or redistribution.

## What has run

On 27 December 2026, one Linux RTX 5090 Laptop GPU with 24 GB VRAM, 60 GiB host memory, PyTorch 2.11 with CUDA 12.8 and the pinned ComfyUI build ran the following checks. These are functional checks with one seed, 415.

| Graph | Result checked |
| --- | --- |
| `ming` | Decoded a 1024 × 1024 PNG of a teal teapot. |
| `trellis` | Converted the PNG to a GLB. Blender imported one material and three textures. |
| `pixal` | Converted the same PNG to a second GLB. Verified size, GLB header, one mesh, one material and three embedded images. |
| `flash`, `step` | Both rendered non-silent 48 kHz stereo FLAC clips with an original two-line lyric. A 15-second request returned 14.2 and 15 seconds respectively. |
| `wan` | 73 H.264 frames, 832 × 480, silent. |
| `h3` | 124 H.264 frames, 832 × 480, 5.17 seconds, non-silent stereo AAC. |

The other six graphs and the first-frame variants for both video models passed ComfyUI prompt validation only. That check verifies the node inputs and connections with placeholder filenames. It cannot validate weight loading or image quality.

The gateway queued Wan, Pixal3D and ACE-Step and returned their output names. The MCP bridge listed the live models and files through an SSH tunnel. Browser checks covered image reuse, clearing an input, both themes and mobile layout. A separate Debian 13 desktop test opened all four editors and checked the display and audio sockets. Codex, Antigravity and Claude Code accepted registration in isolated local profiles.

All four customer presets ran on this GPU. Linux CPU checks covered FFmpeg timelines and levels, caption burning, Sharp, a Playwright card and GSAP clip, OCR, OpenCV tracking, DeepFilterNet and word-timed multilingual Whisper. On a short synthetic speech clip, Audio Separator wrote two WAV stems. SAM 2.1 and rembg each produced a 1024 × 1024 PNG with transparency. These are file and execution checks. They do not measure mask accuracy, separation quality or transcription error rate.

### Instabox L4

A fresh customer installation on an NVIDIA L4 produced a 1024 × 1024 Ming PNG, a TRELLIS.2 GLB with 385,113 vertices and three textures, 15 seconds of stereo ACE-Step audio and a silent 73-frame Wan clip at 832 × 480. FFmpeg mixed the clip and audio. The exported MP4 decoded with H.264 video and stereo AAC. See the [live setup checks and remaining tests](instabox/README.md#l4-staging-result).

With the textured mesh open in Blender, one sample during Wan decoding showed 22,309 of 23,034 MiB in use. This is a single observation. Close heavy editors if a job runs out of memory.

The [provider templates](https://instabox.sh/docs/machines/gpu) differ in driver, PyTorch and host memory. In particular, the 4090 and 5090 templates have 24 GiB of host memory. Keep large editors closed during initial generation. No model is guaranteed to fit every combination of resolution and duration.
