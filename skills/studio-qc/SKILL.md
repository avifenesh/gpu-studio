---
name: studio-qc
description: Inspect rendered frames, safe zones, stream properties and audio levels before GPU Studio delivery.
---

Call studio_process with action qc and options containing file. For a video, sample seconds with times, up to 12 per call. Defaults sample near the start, middle and end. For a still use time zero. The optional inset fraction draws a yellow guide on inspection frames only. Use a margin from the delivery brief. Check platform-specific overlays separately.

Call studio_job on the returned id. Compare report.seconds, streams, dimensions, frame rate and audio channels with the requested export. Peak and mean dBFS are screening measurements. They cannot establish integrated loudness or speech quality.

For media authorized for the connected client, inspect JPEG artifacts with studio_frame using job_id and a zero-based index. Inspect transitions on both sides, caption boundaries, clipped text and unexpected blank frames. For long clips, identify any gaps in inspection. When a video-understanding service is connected and approved, use it for temporal review.

Report defects with times and the affected output. State which checks were automated, viewed or heard and which still need attention. Preserve the reviewed revision when making a fix.
