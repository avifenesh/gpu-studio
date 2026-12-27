# GPU Studio

Generate images, songs, 3D assets and video on one Instabox GPU machine. Edit in Blender, Krita, Audacity and Kdenlive from a browser. Give Codex, Antigravity or Claude Code a brief, a timeline or an asset to work on through [nine skills](skills) and ten MCP tools.

**For the Instabox team** · [Build the one-click customer template](instabox/README.md). The installer fits in a single setup file. The reference launcher waits for the models and desktop, then requests a private browser link. Each customer gets a separate machine, with no shared login.

**For customers** · If you already have a Studio link, open it and [start creating](#make-something). To use an agent on that machine, choose its name in the footer and click **Open terminal**. Sign in with your own account. For a local agent or a self-managed machine, see below.

## Start from your computer

Install [Instabox](https://instabox.sh/docs/quickstart) and sign in with `instabox login`. Use a paid account with GPU capacity, Python 3.9+ on your computer, and an open pair of local ports, 7860 and 8188.

On macOS, double-click **Launch Studio.command**. For a new RTX 5090 with native video audio, use **Launch Quality.command** instead. Both use the same machine name and stop button. On Linux or macOS, the equivalent command is `./studio up`. This starts billing for a new or stopped GPU box named `gpu-studio`. The default install downloads 76.23 GB of weights. Quality downloads 98.16 GB. Both install the editors. Keep the terminal open.

| Task | Command |
| --- | --- |
| Preview the plan without contacting Instabox | `./studio plan` |
| Create, resume or repair the default RTX 4090 studio | `./studio up` |
| Start with MiniMax H3 on a new RTX 5090 | `./studio up --gpu rtx5090` |
| Install on a specific existing GPU machine | `./studio up --existing --box my-gpu` |
| Install speech, vision, audio and motion extensions on a running studio | `./studio tools all` |
| Upload one media file | `./studio import ./shot.mov` |
| Reconnect to a running studio | `./studio open` |
| Check the machine without waking it | `./studio status` |
| Copy the output folder home while running | `./studio pull ./renders` |
| Pull a single file of any size | `./studio pull ./shot.mp4 --file video/shot.mp4` |
| End the GPU session and retain the disk | `./studio stop` |

**Save your edits and double-click Stop Studio.command when finished.** Closing the browser or tunnel alone leaves the machine running. The provider's idle policy still applies. A stop ends processes. Files persist under `/data/home/Studio` until machine deletion or provider retention limits. Back up finished work. Instabox limits compressed directory pulls to 5 GiB. Use `pull --file` for a large cut or individual project. See [GPU billing and storage](https://instabox.sh/docs/machines/gpu).

For a studio launched through the Instabox worker, use `./studio open --existing --box NAME` while it runs. After a stop, `./studio up --existing --box NAME` starts that same machine and restores its service. This resumes billing. Use `--ready-timeout SECONDS` to allow more time for startup.

For a custom box, repeat `--box NAME` on each command. Add `--existing` if Studio didn't create it. Setup on an existing machine uses its GPU, starts a desktop, installs system packages with sudo and puts code in `~/.gpu-studio`. Use a dedicated, trusted machine. Selecting another GPU requires a different box. No fallback automatically rents another one.

## Make something

Use the private customer link or open [Studio](http://127.0.0.1:7860) through the local tunnel. Choose **Image**, **Song**, **3D** or **Video**. The seed is optional. Your prompt, duration and seed go to the selected model on the machine. The queue runs one generation at a time.

- For design work, start with Ming. Describe the composition, materials and exact lettering. For a mesh, give the model one isolated object with its entire silhouette visible.
- For a song, specify the voice, instruments, style and tempo. Put your own words in Lyrics. The duration is a target or upper bound, depending on the model. Use ACE-Step for explicit language and BPM controls.
- To animate a still or build a mesh, select an image under Output, choose **Video** or **3D** and click **Use as input**. You can also upload a PNG, JPEG or WebP. Wan emits silent video. MiniMax H3 can generate audio with the shot.
- **Import** adds a still, audio file or clip to Output. Select an output to download it or open it in Blender, Krita, Audacity or Kdenlive. Save project files under `~/Studio/output` to include them in `pull`. **Desktop** opens the remote screen. Click **Enable sound** there to listen. Use **Release VRAM** before a heavy Blender render.
- Through the local tunnel, [ComfyUI](http://127.0.0.1:8188) gives direct access to the queue and graph editor. API graphs under `runtime/graphs` contain parameter slots. The studio fills them before submission. No custom nodes or external generation APIs are required.

## Choose the models

| Profile | Image | Song | 3D | Video | Weights |
| --- | --- | --- | --- | --- | --- |
| `customer` | Ming Image 0.2 Design | ACE-Step 1.5 Turbo | TRELLIS.2 | Wan 2.2 5B | 63.06 GB |
| `studio` | Ming Image 0.2 Design | ACE Music v1 Flash, ACE-Step 1.5 Turbo | TRELLIS.2, Pixal3D | Wan 2.2 5B | 76.23 GB |
| `quality` | Ming Image 0.2 Design | ACE Music v1 Flash, ACE-Step 1.5 Turbo | TRELLIS.2, Pixal3D | MiniMax H3 | 98.16 GB |
| `all` | Also Z-Image Turbo, Qwen Image 2.1 and Edit | Also MiniMax Music 3 and YuE2 | Also Hunyuan3D 2.1 | Both | 179.93 GB |

**YuE2 is noncommercial.** The `all` profile includes it and research-licensed Qwen Image 2.1. Check individual model terms before using outputs in a project.

The customer installer uses `customer` across GPU types. In the self-managed launcher the 5090, H100 and PRO 6000 use `quality` by default. Other cards use `studio`. Aim for 24 GB VRAM or more. The 5090 and 4090 have Instabox's hardware X display. Other templates can use a virtual screen. Preview the exact list with `./studio plan --profile quality`. Add models later with `./studio up --profile music3,edit` after closing the tunnel. Existing weights stay in place. The model selector lists everything verified on disk.

[Model choices, evidence and terms](MODELS.md) covers the variants and licensing. Weight sizes are disk usage in decimal GB. Published benchmark results use different runtimes, precision and prompts.

## Use Codex, Antigravity or Claude Code

**Keep the account on your computer.** With access to the running machine through the Instabox CLI, use `./studio open --box NAME --existing` for the local tunnel. Install [uv](https://docs.astral.sh/uv/) and your preferred client. With this checkout in a stable location, run one command for each client you use.

```sh
./studio connect codex
./studio connect agy
./studio connect claude
```

Each command registers a user-level stdio MCP server named `gpu-studio` and installs the nine skills for that client. Restart the client. The bridge only calls the private tunnel when a tool is used. Connecting an agent never creates a GPU. Start or reconnect the studio in a separate terminal. To remove a connection, use the client's `mcp remove gpu-studio` command, adding `--scope user` for Claude.

Try “Make a product photo of a sea-green kettle, turn it into a textured 3D model and open it in Blender.” Or import a clip, then ask “Cut the first ten seconds, add highlighted captions, show me three frames and keep the original.”

The bridge offers `studio_status`, `studio_generate`, `studio_job`, `studio_files`, `studio_edit`, `studio_unload`, `studio_process`, `studio_history`, `studio_read` and `studio_frame`. It takes file names, structured options and job IDs. It has no general shell tool. Media and prompts sent to an agent follow the client's data settings.

**Run your account on the GPU machine.** With Studio up, open a second terminal and run one of these.

```sh
./studio agent codex
./studio agent agy
./studio agent claude
```

This opens interactive SSH, installs the selected CLI if missing, starts its own login flow if needed, registers MCP on the box and opens the client in `~/Studio`. Use `./studio login codex` for sign-in alone. [Codex device login](https://learn.chatgpt.com/docs/auth) must be allowed by the account. [Antigravity](https://antigravity.google/docs/cli/reference/) prints a link and accepts a code. [Claude Code](https://code.claude.com/docs/en/authentication) uses the Claude subscription login. Follow the vendor prompts in your terminal.

New machines request no inherited Vault or org Secrets. Direct sign-in stores credentials on the remote machine. People with shell access or snapshot copies may be able to use them. Sign out with `./studio logout codex`, `./studio logout agy` or `./studio logout claude` before sharing or snapshotting. Stopping preserves account files. Prefer the local connection on shared infrastructure.

## Skills and editing tools

Use `./studio skills all` to install just the skills. [Codex](https://developers.openai.com/codex/skills/) and [Antigravity](https://antigravity.google/docs/skills/) share `~/.agents/skills`. [Claude Code](https://code.claude.com/docs/en/skills) uses its own skills directory. `./studio skills all --remove` removes managed copies and refuses to overwrite local edits.

| Skill | What it does |
| --- | --- |
| [studio-create](skills/studio-create/SKILL.md) | Select an installed model, submit a job and reuse an image for video or 3D |
| [studio-write](skills/studio-write/SKILL.md) | Use the connected language model, a brief, brand material and transcripts for copy and shot lists |
| [studio-project](skills/studio-project/SKILL.md) | Organize sources, replay JSON revisions and render batches |
| [studio-edit](skills/studio-edit/SKILL.md) | Cut, crossfade, crop, stabilize, adjust color and step through speeds with FFmpeg |
| [studio-design](skills/studio-design/SKILL.md) | Resize and composite with Sharp. Render HTML, CSS and SVG cards with Playwright and animated titles with GSAP |
| [studio-audio](skills/studio-audio/SKILL.md) | Denoise, mix and normalize with FFmpeg. Enhance speech with DeepFilterNet or split stems with Audio Separator |
| [studio-captions](skills/studio-captions/SKILL.md) | Run multilingual faster-whisper with word times. Export SRT, WebVTT and highlighted ASS or burn subtitles with libass |
| [studio-vision](skills/studio-vision/SKILL.md) | Read text with Tesseract, track a crop with OpenCV, cut out a background with rembg or select a subject with SAM 2.1 |
| [studio-qc](skills/studio-qc/SKILL.md) | Inspect FFprobe streams, audio levels, frames and safe margins with a connected agent |

The customer setup includes all four tool groups. On self-managed installations use `./studio tools speech`, `vision`, `audio` or `motion` as needed. The motion group adds the HyperFrames and FFmpeg Skill CLIs on the guest. The base includes Sharp, Playwright, GSAP, Tesseract, FFmpeg and the editors. Some tools fetch weights on first use. Speech defaults to automatic language detection. To add OCR languages, install the corresponding Tesseract language packs.

Every `studio_process` job records the options and source names in `~/Studio/projects` and writes new files under `~/Studio/output/projects`. Recipes depend on the original assets. Native editor projects need their own saves. Import authorized assets from other services such as Runway or Sound through **Import**. These services and video-understanding APIs require separate connections outside Studio. No external generation provider is called by default.

## Operations

- A setup interruption leaves the box available. Check `./studio status`, then run the same `up` command to reuse verified files. Run `./studio stop` if leaving it unattended.
- On the box, inspect `~/Studio/logs/{session,comfy,vnc,editors}.log`. Recheck every byte of the installed profile with `~/Studio/venv/bin/python ~/.gpu-studio/models.py studio --verify` in an Instabox shell. Restart the machine with `stop` and `up` to apply backend upgrades.
- The app binds only to loopback. Its endpoints, the desktop and ComfyUI trust local users. Keep them off public port publishing. The installation needs package and model downloads. Inference uses the local weights. Prompt metadata is disabled on export. The ComfyUI session still holds job history.
- The launcher pushes an explicit list of runtime files. The checkout, CLI account folders and developer settings stay on your machine. Setup uses the template's CUDA PyTorch, a separate Python environment, ComfyUI v0.50.0 pinned by checksum, and a file manifest with revisions, sizes and SHA-256 hashes.
- With FFmpeg and FFprobe installed, run `uv run --python 3.12 --with aiohttp,pillow python -m unittest discover -s tests` for the launcher, file handling and gateway tests. In a prepared environment, run `python tests/validate_comfy.py /path/to/ComfyUI` for the real CPU prompt validator. It uses temporary placeholders and submits no jobs.

## License

[MIT](LICENSE) covers the Studio code and skills, including commercial use. Retain the notice when distributing copies. [Workflow templates](runtime/graphs/LICENSE), tools and [model weights](MODELS.md) retain their own terms.
