---
name: studio-edit
description: Assemble, cut, reframe, stabilize, retime or grade video in GPU Studio from a shot list or transcript.
---

Read studio_files. For an unknown clip, queue studio_process with action qc and options containing file, then get studio_job to see duration and streams. Use the original output-relative names.

Submit a timeline through studio_process. For example, with project demo and action render, pass these options.

```json
{"clips":[{"file":"video/first.mp4","start":1,"duration":4,"speed":1.25,"saturation":0.9},{"file":"image/end.png","duration":2}],"width":1080,"height":1920,"fit":"pad","transition":0.3}
```

Times are source seconds. Use positive duration. Pad keeps the full frame, crop fills from center. Each clip supports stabilize, saturation from 0 to 3 and speed from 0.5 to 2. Split a clip into adjacent ranges to step between speeds. Use transition 0 for hard cuts. After retiming, each end shot must be longer than one fade and each interior shot longer than two fades. The timeline renders 30 fps H.264 with AAC.

For transcript edits, use exact start and end times from words.json. Render the cut before timing final captions. For several aspect ratios resubmit the same clips with new even dimensions. Keep the project name for revision history.

Check studio_job until success or error. Inspect the cut around the joins with qc and studio_frame. For manual work call studio_edit on the output to open Kdenlive.
