const $ = (id) => document.getElementById(id);
if (location.protocol === "https:") document.querySelector('header a[href^="http:"]').hidden = true;
const form = document.querySelector("form");
let models = {},
  kind = "",
  current,
  source = "",
  files = [],
  last = "",
  timer;
const media = { image: "Image", song: "Song", mesh: "3D", video: "Video" };
for (let n = 0; n < 62; n++) {
  const t = (n * Math.PI * 2) / 62;
  const line = document.createElementNS(
    "http://www.w3.org/2000/svg",
    "ellipse",
  );
  for (const [k, v] of Object.entries({
    cx: 78,
    cy: 0,
    rx: 57 + 13 * Math.cos(3 * t),
    ry: 26 + 19 * Math.sin(3 * t),
    transform:
      "rotate(" + (n * 360) / 62 + ") rotate(" + (n * 540) / 62 + " 78 0)",
    fill: "none",
    stroke: "currentColor",
    "stroke-width": 1.12,
  }))
    line.setAttribute(k, v);
  $("mark").append(line);
}
function message(s) {
  $("message").textContent = s;
}
async function api(path, body) {
  const r = await fetch(
    "/api/" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "X-Studio": "1", "Content-Type": "application/json" },
          body: body instanceof File ? body : JSON.stringify(body),
        },
  );
  if (!r.ok)
    throw new Error(
      (await r.json().catch(() => ({}))).error || "Studio unavailable",
    );
  return r.json();
}
function configure() {
  const key = $("model").value;
  $("source").hidden = kind !== "video" && kind !== "mesh" && key !== "edit";
  $("optional").textContent = kind === "video" ? "Optional" : "";
  $("brief").hidden = kind === "mesh";
  $("caption").textContent =
    kind === "song"
      ? "Style and vocals"
      : key === "edit"
        ? "Edit instructions"
        : "Prompt";
  $("prompt").placeholder =
    kind === "song"
      ? "Genre, tempo, instruments and voice…"
      : kind === "video"
        ? key === "h3"
          ? "Scene, camera motion and sound…"
          : "Describe the scene and camera motion…"
        : key === "edit"
          ? "Describe what to change…"
          : "Describe the subject, lighting and composition…";
  $("duration").hidden = !["song", "video"].includes(kind);
  $("seconds").max =
    { h3: 149, wan: 682, flash: 600, step: 1000, yue: 900, music3: 360 }[key] || "";
  $("verse").hidden = kind !== "song";
  $("step").hidden = key !== "step";
  $("dimensions").hidden = !["image", "video"].includes(kind) || key === "edit";
  const sizes =
    kind === "video"
      ? ["832×480", "480×832", "1280×704", "704×1280"]
      : ["1024×1024", "1536×1024", "1024×1536", "2048×2048"];
  $("size").replaceChildren(...sizes.map((s) => new Option(s, s)));
  $("submit").firstChild.data =
    "Generate " + (kind === "mesh" ? "3D model" : media[kind].toLowerCase());
  for (const input of form.querySelectorAll("input,select,textarea"))
    input.disabled = !!input.closest("[hidden]");
}
const drafts = {};
function choose(k) {
  if (kind) drafts[kind] = $("prompt").value;
  kind = k;
  $("prompt").value = drafts[k] || "";
  for (const b of document.querySelectorAll("nav button"))
    b.setAttribute("aria-pressed", b.dataset.kind === k);
  $("model").replaceChildren(
    ...Object.entries(models)
      .filter(([, m]) => m.kind === k)
      .map(([id, m]) => new Option(m.name, id)),
  );
  $("seconds").value = k === "song" ? 60 : 5;
  $("image").value = "";
  $("sourceName").textContent = "";
  $("clearSource").hidden = true;
  source = "";
  configure();
}
$("model").onchange = configure;
$("image").onchange = () => {
  source = "";
  $("sourceName").textContent = "";
  $("clearSource").hidden = !$("image").files.length;
};
$("clearSource").onclick = () => {
  $("image").value = "";
  $("image").onchange();
  $("image").focus();
};
function url(f) {
  return "/file/" + f.name.split("/").map(encodeURIComponent).join("/");
}
function preview(f) {
  current = f;
  $("title").textContent = f.name;
  const type = {
    krita: "img",
    audacity: "audio",
    kdenlive: "video",
    blender: "p",
  }[f.editor];
  const e = document.createElement(type);
  if (type === "p") e.textContent = "GLB mesh · Open in Blender to inspect";
  else {
    e.src = url(f);
    e.controls = true;
    e.alt = f.name;
  }
  $("stage").replaceChildren(e);
  $("download").href = url(f);
  $("edit").textContent =
    "Open in " + f.editor[0].toUpperCase() + f.editor.slice(1) + " ↗";
  $("actions").hidden = false;
  $("reuse").hidden =
    f.editor !== "krita" ||
    (!Object.values(models).some(
      (m) => m.kind === "mesh" || m.kind === "video",
    ) &&
      !models.edit);
  for (const b of $("files").children)
    b.classList.toggle("active", b.title === f.name);
}
$("reuse").onclick = () => {
  if (kind !== "mesh" && kind !== "video" && $("model").value !== "edit") {
    if (Object.values(models).some((m) => m.kind === "mesh")) choose("mesh");
    else if (Object.values(models).some((m) => m.kind === "video"))
      choose("video");
    else {
      choose("image");
      $("model").value = "edit";
      configure();
    }
  }
  $("image").value = "";
  source = current.name;
  $("sourceName").textContent = source;
  $("clearSource").hidden = false;
};
async function refresh() {
  const [s, items] = await Promise.all([api("status"), api("files")]);
  $("device").textContent = s.device.replace(/^cuda:\d+ /, "").split(" : ")[0];
  $("disk").textContent = s.freeGB + " GB free";
  $("queue").textContent =
    s.running.length + " active  /  " + s.waiting.length + " queued";
  if (JSON.stringify(models) !== JSON.stringify(s.models)) {
    models = s.models;
    const nav = document.querySelector("nav");
    nav.replaceChildren();
    for (const [k, label] of Object.entries(media)) {
      if (!Object.values(models).some((v) => v.kind === k)) continue;
      const b = document.createElement("button");
      b.textContent = label;
      b.dataset.kind = k;
      b.onclick = () => choose(k);
      nav.append(b);
    }
    if (nav.firstChild) choose(nav.firstChild.dataset.kind);
  }
  if (JSON.stringify(items) !== JSON.stringify(files)) {
    files = items;
    $("files").replaceChildren(
      ...files.map((f) => {
        const b = document.createElement("button");
        b.title = f.name;
        b.onclick = () => preview(f);
        if (f.editor === "krita") {
          const img = new Image();
          img.alt = f.name;
          img.loading = "lazy";
          img.src = url(f);
          b.append(img);
        } else b.textContent = f.name.split("/").pop();
        return b;
      }),
    );
    if (files.length) preview(files[0]);
  }
  if (last) {
    const job = await api("job/" + last.id);
    message((job.error || job.state) + " · seed " + last.seed);
    if (!["pending", "running"].includes(job.state)) last = "";
  }
}
form.onsubmit = async (ev) => {
  ev.preventDefault();
  $("submit").disabled = true;
  try {
    const data = { model: $("model").value, prompt: $("prompt").value };
    if (!$("source").hidden) {
      if ($("image").files.length) {
        message("Uploading…");
        source = (await api("upload", $("image").files[0])).image;
      }
      data.image = source;
    }
    if (!$("dimensions").hidden)
      [data.width, data.height] = $("size").value.split("×").map(Number);
    if (!$("duration").hidden) data.seconds = Number($("seconds").value);
    if (kind === "song") data.lyrics = $("lyrics").value;
    if (data.model === "step") {
      data.bpm = Number($("bpm").value);
      data.language = $("language").value;
    }
    if ($("seed").value) data.seed = Number($("seed").value);
    last = await api("generate", data);
    message("Queued · seed " + last.seed);
    clearTimeout(timer);
    timer = setTimeout(poll, 1000);
  } catch (e) {
    message(e.message);
  } finally {
    $("submit").disabled = false;
  }
};
function editor(data) {
  window.open("/web/desktop.html", "editors");
  api("editor", data).catch((e) => message(e.message));
}
$("edit").onclick = () => editor({ file: current.name });
for (const b of document.querySelectorAll("footer button:not(#unload):not(#terminal)"))
  b.onclick = () =>
    editor({ app: b.dataset.app || b.textContent.toLowerCase() });
$("unload").onclick = () =>
  api("free", {})
    .then(() => message("Requested model unload"))
    .catch((e) => message(e.message));
$("importButton").onclick = () => $("imports").click();
$("imports").onchange = async () => {
  const file = $("imports").files[0];
  if (!file) return;
  $("importButton").disabled = true;
  try {
    const type = file.name.split(".").pop().toLowerCase();
    message("Uploading " + file.name);
    const label = file.name.slice(0, file.name.lastIndexOf("."));
    const data = await api("import/" + encodeURIComponent(type) + "?label=" + encodeURIComponent(label), file);
    message("Imported " + file.name);
    await refresh();
  } catch (e) {
    message(e.message);
  } finally {
    $("imports").value = "";
    $("importButton").disabled = false;
  }
};
$("terminal").onclick = () => {
  window.open("/web/desktop.html", "editors");
  api("terminal", {client: $("agent").value}).catch(e => message(e.message));
};

async function poll() {
  clearTimeout(timer);
  try {
    await refresh();
  } catch (e) {
    $("device").textContent = "Disconnected";
    message(e.message);
  }
  if (!document.hidden) timer = setTimeout(poll, last ? 2200 : 10000);
}
document.onvisibilitychange = () => {
  if (!document.hidden) poll();
};
poll();
