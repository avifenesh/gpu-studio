---
name: studio-vision
description: Mask a subject, remove a background, extract visible text or track a crop with GPU Studio.
---

Inspect a source frame and dimensions before choosing a box. Use studio_process with file in options. Check studio_job for files and errors.

- ocr reads a still with Tesseract. Default eng. Request installed language codes joined by + when needed. Read the .txt artifact through studio_read. Empty output can mean low contrast or insufficient resolution.
- cutout uses rembg on the full still and returns a transparent PNG.
- mask uses SAM 2.1 with box [left,top,right,bottom] in original pixels. Choose the target tightly. CPU is the default. If using cuda on a dedicated idle GPU, release other models first.
- track uses OpenCV to follow a textured patch in a video from that same box format in frame one. It returns a centered vertical crop and a per-frame JSON track. This is template matching. Occlusion, scene changes and scale changes can break it.

Cutout and track require the vision tools. Mask uses the Studio model environment. The segmentation models download on first use. Inspect edges or several tracked frames before handing off, especially around motion or cuts.

The customer template includes the vision tools. For a base install, run `bash ~/.gpu-studio/toolbox.sh vision` in the guest or `./studio tools vision` from the launcher.
