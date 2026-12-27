---
name: studio-audio
description: Clean speech, separate stems, mix a bed or normalize an audio or video file in GPU Studio.
---

Use studio_files to resolve inputs. Each operation is a studio_process call. Use one project name. Call studio_job on each returned id before using its files.

- mix takes file, optional bed, bed_gain as a linear multiplier, denoise as a boolean and lufs for the loudness target. Bed starts at zero. With existing audio the primary track determines the mix duration. This is single-pass normalization. Inspect the output before claiming delivery loudness.
- enhance takes file. DeepFilterNet returns mono 48 kHz speech. Keep the original stereo program for comparison.
- stems takes an audio file. Audio Separator writes separate WAVs. Inspect the returned file names before choosing a stem. The first run may download model weights.

The latter two require the audio tools on the machine. A missing tool is a setup issue. Do not send a recording to another service to recover. Use Sound for an original voiceover or effects only if requested and connected. Bring the resulting authorized file into Studio.

Check peak and mean levels with qc. Listen for clipping, pumping and changed consonants in Audacity via studio_edit. Use source-relative timestamps when reporting defects.

The customer template includes the audio tools. For a base install, run `bash ~/.gpu-studio/toolbox.sh audio` in the guest or `./studio tools audio` from the launcher.
