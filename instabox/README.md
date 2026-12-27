# GPU Studio for the Instabox catalog

[Source](https://github.com/avifenesh/gpu-studio) · [Model choices and terms](https://github.com/avifenesh/gpu-studio/blob/main/MODELS.md) · [Skills](https://github.com/avifenesh/gpu-studio/tree/main/skills)

Give each customer a fresh [GPU machine](https://instabox.sh/docs/machines/gpu). A single launch installs four generation models, Blender, Krita, Audacity, Kdenlive, the media tools and nine agent skills. Customers open Studio in their browser. No CLI or model account is required to generate media. Agent sign-in is optional.

## Wire the launch button

The handoff archive contains a ready-to-use **setup.sh** and a reference **launch.py** worker. To build from a reviewed commit instead, run this in the repository root with Python 3.11 or newer.

```sh
python3 instabox/build.py --handoff studio-package
cd studio-package
sha256sum -c SHA256SUMS
```

1. Show the selected GPU, price, disk retention and Stop control before launch. Use a new, unique machine name per order. Run provisioning in the customer's account context. Deduplicate retries on the order ID.
2. Pass **setup.sh** to the create request as the setup file. Use the Linux GPU template with passwordless sudo, home at `/data/home` and CUDA PyTorch in `/opt/venv`. Disable inherited Vault items and Secrets. The walkthrough uses the L4 with a virtual display. Pass the customer's GPU explicitly. The worker also accepts an RTX 4090 (the CLI default) or RTX 5090.
3. Show **Installing** after the setup hook succeeds. The hook registers a systemd service on the GPU metal template. On guests without systemd it launches one detached worker. The worker installs packages and downloads 63.06 GB of model weights, plus tools and caches. Check worker status and poll `GET http://127.0.0.1:7860/health` **inside the guest**. Wait for HTTP 200 with body `studio`. The check requires ComfyUI and the desktop socket. A successful setup hook alone is insufficient.
4. Only then issue a **private** HTTPS port for 7860. Open its native Instabox URL in a new tab for the signed-in owner. Preserve WebSockets for desktop and audio. Never put the link in logs, analytics or a public response. Studio trusts the machine and the private gateway. Anyone holding the link can control a desktop and may reach the customer's accounts.
5. Map **Stop** to stopping that machine. Closing the browser leaves billing active. For a stopped machine, start the existing ID and run the restart command below. Wait for health before opening the private port. Never run the fresh-install hook again on the same disk.

### Restart a saved studio

The GPU metal service starts on boot. The L4 guest uses a detached process and needs a start hook after a cold boot. The following command is safe to repeat on either template.

```sh
instabox exec "$BOX" -- 'if test -f "$HOME/.gpu-studio/profile"; then bash "$HOME/.gpu-studio/managed.sh" start; else sudo systemctl start gpu-studio; fi'
```

The local launcher also runs the detached start hook on `./studio up --box NAME --existing` for a machine tagged with `studio-launch`. Set `--ready-timeout SECONDS` when the machine needs longer to come online.

### Reference worker

The included Python worker uses the signed-in Instabox CLI. It runs on the provider side, outside the guest. From the folder containing the two files, preview the selection without contacting Instabox.

```sh
python3 launch.py --name example-studio --gpu l4
```

For a real order the worker takes these arguments. **This creates a paid GPU machine.** Supply the name and the provisioning deadline in seconds from the order. Connect stdout directly to the authenticated portal's private response handler. It receives the CLI's private port JSON. Disable stdout logging before running.

```sh
python3 launch.py --create --name "$BOX" --gpu l4 --timeout "$BUDGET_SECONDS"
```

If the selected GPU is full, the default launch fails immediately. Add `--queue-seconds 600` to let an order wait up to ten minutes. Instabox accepts 60 to 86400 seconds. A queued machine holds no GPU. The queue allowance is separate from the provisioning deadline. Give the portal job enough time for both. To check pending requests use `instabox gpu queue`. The worker attempts to cancel its own pending request on interruption. On a process or host crash, the platform must reconcile the order and its queue entry.

The worker tags the new machine, checks readiness and calls `instabox port publish ID 7860 --private --name "GPU Studio" --json`. The time budget applies separately to creation and readiness. It attempts to stop just the tagged machine on failure. Reconcile the launch tag if provisioning is interrupted, times out or loses network access. The platform must handle abandoned launches and duplicate orders. No automatic fallback to a second rental.

For a native integration, use an opaque order ID and a fresh machine name.

```sh
instabox create --name "$BOX" --gpu rtx4090 --no-vault --secrets none \
  --meta app=gpu-studio --meta studio-launch="$ORDER_ID" --setup-file ./setup.sh
```

The app only listens on loopback. It accepts the [Instabox proxy headers](https://instabox.sh/docs/access/custom-domains) for the native `7860-<id>.instabox.tech` address. Keep VNC, ComfyUI and other ports unpublished. A custom hostname needs a separate origin review. Never use a public port.

## Customer experience

- Choose **Image**, **Song**, **3D** or **Video**. The customer preset uses Ming Image 0.2 Design, ACE-Step 1.5 Turbo, TRELLIS.2 and Wan 2.2 TI2V 5B. Wan renders silent video. For a textured object, select an image and use it as the input to 3D.
- **Import** brings in images, audio or video. Select a file to download it or open its editor. **Desktop** opens the workspace. Enable sound there for playback. Save work under `~/Studio/output`.
- Choose **Codex**, **Antigravity** or **Claude Code**, then **Open terminal**. The selected client installs on first use. Sign in through its own prompts. The same launchers are available as `~/Studio/bin/studio-codex`, `studio-agy` and `studio-claude` in that directory. To keep credentials on a local computer, use the [local connection](https://github.com/avifenesh/gpu-studio#use-codex-antigravity-or-claude-code) instead.
- A first transcription, mask, cutout or stem separation downloads additional weights. The service needs outbound HTTPS for installation. The default speech model detects the language.

## Operations and acceptance

Inspect `setup.log`, `download.log`, `session.log`, `comfy.log` and `vnc.log` in `~/Studio/logs`. The installer overlaps weight downloads with editor installation when the template includes the Hugging Face CLI. After a failure, correct the cause and restart.

| Guest | Status | Recovery |
| --- | --- | --- |
| systemd | `systemctl status gpu-studio` | `sudo systemctl restart gpu-studio` |
| Detached worker | `bash ~/.gpu-studio/managed.sh status` returns 17 when stopped | `bash ~/.gpu-studio/managed.sh start` |

Save open edits before a restart. The service reuses verified weights. Check the selected downloads with `~/Studio/venv/bin/python ~/.gpu-studio/models.py customer --verify`.

Before listing a GPU type, run a fresh paid staging launch and check all of the following.

- Confirm an unauthenticated request without the private credential fails. Open the customer link in a clean browser. Check desktop, WebSockets, audio, import and download.
- Generate an image, open its 3D version in Blender, play a song, then generate a short video. Check memory with editors closed and open. Try an edit and an export.
- Verify the optional login flow with test accounts, skill discovery and MCP access. Sign out in each client before reusing any machine. Never distribute a customer disk, account, port token or snapshot. Stop preserves credentials. Destroy the tenant disk at end of retention under the customer's policy.
- Stop and start the machine. Check that the service returns and saved work survives. Simulate setup failure and confirm billing stops. Verify access revocation.

### L4 staging result

A fresh L4 reached the private port in about ten minutes on one run. Its setup hook finished well before Studio was ready. The worker waited for all 12 verified weight files, ComfyUI and the desktop. A request without a credential returned HTTP 401. An earlier failed setup stopped its own machine.

Through the local tunnel, the browser generated and reimported an image. The bridge turned it into a textured GLB. Blender opened the mesh and the remote desktop accepted viewport input. Allow time for the first shader compilation. The browser played a stereo track and downloaded the video with the track mixed in. QC returned three frames and a JSON report. A stop and restart restored all four models and the saved project. The exported file kept the same SHA-256 digest.

Codex, Antigravity and Claude Code each called `studio_status` locally. On the guest all three opened their sign-in flows. Separate temporary profiles registered the bridge. It listed ten tools and returned the live models. The installer put nine skills in each of the two skill directories.

Still to check before listing are the signed-in portal link, its desktop and audio sockets, account sign-in and sign-out on the guest, and each additional GPU type. The browser checks above used the tunnel. The systemd service has a simulated test only.

## Distribution

The original Studio code and skills use the [MIT license](https://github.com/avifenesh/gpu-studio/blob/main/LICENSE), including commercial use. Keep the copyright and license notice. The payload includes the separate workflow template notice. No weights, credentials, customer projects or account files are bundled. Check model, encoder, tool, codec and provider terms separately before offering a preset or distributing a populated snapshot. The customer preset excludes the research and noncommercial options in the extended catalog. The source build also accepts `--extras base` for a smaller installation or `--profile studio` and `--profile quality` for other model sets.
