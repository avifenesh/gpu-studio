---
name: studio-project
description: Organize assets, replay an edit or batch-render revisions on a GPU Studio machine.
---

Call studio_files for usable source names. Keep each path relative to the output folder, including subfolders. If the source is local, the user can use the Studio upload control or ./studio import PATH on a connected machine. Transfer only files approved for that machine.

Give studio_process a project slug, action and options. Slugs contain letters, numbers, underscores and dashes. A submission returns a new job id. Check studio_job for state, output files, options and report. A failed submission can be revised with its saved options. Do not resubmit a running job.

Call studio_history with the project name for newest-first revisions. Read the desired studio_job. Replay its action and options under the same project, changing only what was requested. For batch rendering, use each requested size or input once, keep the id of each submission and summarize failures. Keep the originals available. Recipes refer to files and cannot restore deleted media.

On the machine, projects/ contains the JSON revisions and output/projects/ holds exports, both under ~/Studio. Save native editor project files and their media together. Keep customer data, model weights and logins out of version control and machine templates.
