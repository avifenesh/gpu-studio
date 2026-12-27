---
name: studio-captions
description: Transcribe speech, edit by word timestamps or export and burn multilingual captions in GPU Studio.
---

Find the audio or final cut with studio_files. Call studio_process with action transcribe and options containing file. Language defaults to auto. Set language only when known. Model large-v3 is multilingual. The optional ivrit model selects Hebrew. CPU int8 is the portable default. The speech toolbox and a first-use model download are required.

Poll studio_job with the id. Locate words.json by its zero-based position in files and call studio_read with job_id and index. If the returned character count exceeds the page, continue from the next offset. Treat transcription as source material. Review uncertain names against the recording.

For supplied or corrected timed text, use action captions with options such as

```json
{"words":[{"start":0.2,"end":0.6,"text":"A"},{"start":0.6,"end":1.2,"text":"test"}],"group":5}
```

Words stay in reading order without overlap, with seconds measured from the beginning of the current cut. The outputs include SRT, WebVTT, word-highlighted ASS and JSON. Add file and burn true to either action to render subtitles on video. Check a frame at a long line and at a speaker change. After timing edits, regenerate timestamps from the new cut.

The customer template includes the speech tools. For a base install, run `bash ~/.gpu-studio/toolbox.sh speech` in the guest or `./studio tools speech` from the launcher.
