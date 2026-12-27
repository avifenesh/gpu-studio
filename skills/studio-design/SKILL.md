---
name: studio-design
description: Create thumbnails, branded cards, carousel slides and animated titles with GPU Studio.
---

Use studio_process with one project name for related slides and inspect each studio_job result. Files are output-relative names from studio_files.

- image runs Sharp. Options are file, width, height, fit (cover or contain), brightness, saturation and an optional centered PNG overlay. A value of 1 preserves brightness or saturation.
- card renders one PNG with Playwright. Supply title, optional subtitle, a background image in file, accent and background colors as six-digit hex with a leading #, and even width and height. Match supplied brand colors. Shorten text if it overflows.
- motion uses the same options plus seconds. The fixed GSAP title animation renders at 30 fps without sound. Use render to sequence the cards or mix to add authorized audio.

Use the requested aspect ratio and verify a small-screen preview with qc. Preserve the original text, font intent and important margins. For a custom composition on the machine, use the optional HyperFrames CLI in ~/Studio/bin with a local HTML project. Work in a project folder and save exports under ~/Studio/output. The remote MCP accepts text and image data only for these templates. Use Blender for actual 3D scenes.

The customer template includes the motion tools. For a base install, run `bash ~/.gpu-studio/toolbox.sh motion` in the guest or `./studio tools motion` from the launcher.
