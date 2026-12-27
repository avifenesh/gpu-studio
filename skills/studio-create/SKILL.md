---
name: studio-create
description: Generate images, songs, textured 3D objects or video on a running GPU Studio machine.
---

Use the gpu-studio MCP tools. Call studio_status only when a creation is requested. Choose an installed ID. If disconnected, report the missing connection. Never start a rental or switch to a paid API to recover.

Call studio_generate with the following fields, then check studio_job with the returned ID. Report the actual file name and seed on success. A queued job is still running.

- Image. Give ming a concrete composition, exact lettering and materials. For an object destined for 3D, specify one unobstructed subject with the entire silhouette visible. Use edit with an existing image name and instructions for changes. It edits the whole image.
- Song. Give step a style prompt, original or supplied lyrics, seconds and an optional language code and bpm. Flash and music3 take a descriptive prompt and lyrics. Check applicable terms before distribution. YuE2 is noncommercial.
- 3D. Pass a still from studio_files as image to trellis or pixal. Inspect the GLB with studio_edit in Blender. Check hidden geometry and UV seams.
- Video. Use wan for silent output or h3 for sound when installed. Give one camera move, a subject action and a duration in seconds. An image can anchor the first frame. Start with 832 by 480 or the reverse. Dimensions must be multiples of 32.

Keep the returned subfolder in every file name. Use studio_unload when an edit or render needs model memory. Invoke outside generation tools only at the user's request with their authorized connection.
