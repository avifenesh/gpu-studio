# GPU Studio

Make an image, use it as the first frame of a video or the source for a textured mesh, and open the results in an editor. One Instabox machine runs the models, ComfyUI queue and desktop. Your browser connects through a private SSH tunnel.

## Start

Install [Instabox](https://instabox.sh/docs/quickstart) and sign in with `instabox login`. Use a paid account with GPU capacity, Python 3.9+ on your computer, and an open pair of local ports, 7860 and 8188.

On macOS, double-click **Launch Studio.command**. For a new RTX 5090 with native video audio, use **Launch Quality.command** instead. Both use the same machine name and stop button. On Linux or macOS, the equivalent command is `./studio up`. This starts billing for a new or stopped GPU box named `gpu-studio`. The default install downloads 76.23 GB of weights. Quality downloads 98.16 GB. Both install the editors. Keep the terminal open.

| Task | Command |
| --- | --- |
| Preview the plan without contacting Instabox | `./studio plan` |
| Create, resume or repair the default RTX 4090 studio | `./studio up` |
| Start with MiniMax H3 on a new RTX 5090 | `./studio up --gpu rtx5090` |
| Install on a specific existing GPU machine | `./studio up --existing --box my-gpu` |
| Reconnect to a running studio | `./studio open` |
| Check the machine without waking it | `./studio status` |
| Copy the output folder home while running | `./studio pull ./renders` |
| Pull a single file of any size | `./studio pull ./shot.mp4 --file video/shot.mp4` |
| End the GPU session and retain the disk | `./studio stop` |

**Save your edits and double-click Stop Studio.command when finished.** Closing the browser or tunnel alone leaves the machine running. The provider's idle policy still applies. A stop ends processes. Files persist under `/data/home/Studio` until machine deletion or provider retention limits. Back up finished work. Instabox limits compressed directory pulls to 5 GiB. Use `pull --file` for a large cut or individual project. See [GPU billing and storage](https://instabox.sh/docs/machines/gpu).

For a custom box, repeat `--box NAME` on each command. Add `--existing` if Studio didn't create it. Setup on an existing machine uses its GPU, starts a desktop, installs system packages with sudo and puts code in `~/.gpu-studio`. Use a dedicated, trusted machine. Selecting another GPU requires a different box. No fallback automatically rents another one.

## Make something

The launcher opens [Studio](http://127.0.0.1:7860). Choose **Image**, **Song**, **3D** or **Video**. The seed is optional. Your prompt, duration and seed go to the selected model on the machine. The queue runs one generation at a time.

- For design work, start with Ming. Describe the composition, materials and exact lettering. For a mesh, give the model one isolated object with its entire silhouette visible.
- For a song, specify the voice, instruments, style and tempo. Put your own words in Lyrics. The duration is a target or upper bound, depending on the model. Use ACE-Step for explicit language and BPM controls.
- To animate a still or build a mesh, select an image under Output, choose **Video** or **3D** and click **Use as input**. You can also upload a PNG, JPEG or WebP. Wan emits silent video. MiniMax H3 can generate audio with the shot.
- Select an output to download it or open it in Blender, Krita, Audacity or Kdenlive. Save project files under `~/Studio/output` to include them in `pull`. **Desktop** opens the remote screen. Click **Enable sound** there to listen. Use **Release VRAM** before a heavy Blender render.
- [ComfyUI](http://127.0.0.1:8188) gives direct access to the queue and graph editor. API graphs under `runtime/graphs` contain parameter slots. The studio fills them before submission. No custom nodes or external generation APIs are required.

## Choose the models

| Profile | Image | Song | 3D | Video | Weights |
| --- | --- | --- | --- | --- | --- |
| `studio` | Ming Image 0.2 Design | ACE Music v1 Flash, ACE-Step 1.5 Turbo | TRELLIS.2, Pixal3D | Wan 2.2 5B | 76.23 GB |
| `quality` | Ming Image 0.2 Design | ACE Music v1 Flash, ACE-Step 1.5 Turbo | TRELLIS.2, Pixal3D | MiniMax H3 | 98.16 GB |
| `all` | Also Z-Image Turbo, Qwen Image 2.1 and Edit | Also MiniMax Music 3 and YuE2 | Also Hunyuan3D 2.1 | Both | 179.93 GB |

**YuE2 is noncommercial.** The `all` profile includes it and research-licensed Qwen Image 2.1. Check individual model terms before using outputs in a project.

The 5090, H100 and PRO 6000 use `quality` by default. Other cards use `studio`. Aim for 24 GB VRAM or more. The 5090 and 4090 have Instabox's hardware X display. Other templates can use a virtual screen. Preview the exact list with `./studio plan --profile quality`. Add models later with `./studio up --profile music3,edit` after closing the tunnel. Existing weights stay in place. The model selector lists everything verified on disk.

[Model choices, evidence and terms](MODELS.md) covers the variants and licensing. Weight sizes are disk usage in decimal GB. Published benchmark results use different runtimes, precision and prompts.

## Use Codex, Antigravity or Claude Code

**Keep the account on your computer.** Install [uv](https://docs.astral.sh/uv/) and your preferred client. With this checkout in a stable location, run one command for each client you use.

```sh
./studio connect codex
./studio connect agy
./studio connect claude
```

These register a user-level stdio MCP server named `gpu-studio`. Restart the client. The bridge only calls the private tunnel when a tool is used. Connecting an agent never creates a GPU. Start or reconnect the studio in a separate terminal. To remove a connection, use the client's `mcp remove gpu-studio` command, adding `--scope user` for Claude.

Ask the client to list installed models, generate a product photo, wait for completion, build a mesh from that output and open it in Blender. The tools are `studio_status`, `studio_generate`, `studio_job`, `studio_files`, `studio_edit` and `studio_unload`. They accept output names and generated job IDs. They expose no general shell. Prompts and results sent to an agent follow that client's data settings.

**Run your account on the GPU machine.** With Studio up, open a second terminal and run one of these.

```sh
./studio agent codex
./studio agent agy
./studio agent claude
```

This opens interactive SSH, installs the selected CLI if missing, starts its own login flow if needed, registers MCP on the box and opens the client in `~/Studio`. Use `./studio login codex` for sign-in alone. [Codex device login](https://learn.chatgpt.com/docs/auth) must be allowed by the account. [Antigravity](https://antigravity.google/docs/cli/reference/) prints a link and accepts a code. [Claude Code](https://code.claude.com/docs/en/authentication) uses the Claude subscription login. Follow the vendor prompts in your terminal.

New machines request no inherited Vault or org Secrets. Direct sign-in stores credentials on the remote machine. People with shell access or snapshot copies may be able to use them. Sign out with `./studio logout codex`, `./studio logout agy` or `./studio logout claude` before sharing or snapshotting. Stopping preserves account files. Prefer the local connection on shared infrastructure.

## Operations

- A setup interruption leaves the box available. Check `./studio status`, then run the same `up` command to reuse verified files. Run `./studio stop` if leaving it unattended.
- On the box, inspect `~/Studio/logs/{session,comfy,vnc,editors}.log`. Recheck every byte of the installed profile with `~/Studio/venv/bin/python ~/.gpu-studio/models.py studio --verify` in an Instabox shell. Restart the machine with `stop` and `up` to apply backend upgrades.
- The app binds only to loopback. Its endpoints, the desktop and ComfyUI trust local users. Keep them off public port publishing. The installation needs package and model downloads. Inference uses the local weights. Prompt metadata is disabled on export. The ComfyUI session still holds job history.
- The launcher pushes an explicit list of runtime files. The private checkout, CLI account folders and developer settings stay on your machine. Setup uses the template's CUDA PyTorch, a separate Python environment, ComfyUI v0.50.0 pinned by checksum, and a file manifest with revisions, sizes and SHA-256 hashes.
- Run `uv run --with aiohttp,pillow python -m unittest discover -s tests` for the launcher, file handling and gateway tests. In a prepared environment, run `python tests/validate_comfy.py /path/to/ComfyUI` for the real CPU prompt validator. It uses temporary placeholders and submits no jobs.
