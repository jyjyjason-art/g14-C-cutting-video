const state = {
  drafts: [],
  tasks: [],
  settings: null,
  modelOptions: [],
  defaultModel: "doubao-seedance-2-0-260128",
};
const TASK_COLUMN_STORAGE_KEY = "seedance-task-column-widths-v1";
const DEFAULT_TASK_COLUMN_WIDTHS = {
  select: 42,
  task: 250,
  status: 120,
  prompt: 280,
  params: 130,
  usage: 120,
  return: 260,
  actions: 84,
};

const defaultDraft = () => ({
  id: crypto.randomUUID(),
  name: "",
  prompt: "",
  options: {
    model: "doubao-seedance-2-0-260128",
    input_mode: "reference",
    ratio: "16:9",
    resolution: "480p",
    duration: 4,
    generate_audio: false,
    watermark: false,
    return_last_frame: false,
  },
  media: {
    first_frame_url: "",
    last_frame_url: "",
    reference_images: "",
    reference_videos: "",
    reference_audios: "",
  },
});

const draftListEl = document.getElementById("draft-list");
const taskTableBodyEl = document.getElementById("task-table-body");
const bulkPromptsEl = document.getElementById("bulk-prompts");
const previewModalEl = document.getElementById("preview-modal");
const previewContentEl = document.getElementById("preview-content");
const taskTableColgroupEl = document.getElementById("task-table-colgroup");
const MEDIA_LIMITS = {
  image: 9,
  video: 3,
  audio: 3,
};

async function fetchJSON(url, options = {}) {
  const resp = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || JSON.stringify(data));
  return data;
}

function renderConfig(config) {
  document.getElementById("default-model").textContent = config.default_model;
  document.getElementById("api-key-status").textContent = config.api_key_configured ? "已配置" : "未配置";
  document.getElementById("download-dir").textContent = config.download_dir;
  state.settings = config.settings || null;
  state.modelOptions = config.model_options || [];
  state.defaultModel = config.default_model || state.defaultModel;
  state.drafts.forEach((draft) => {
    if (!draft.options.model) draft.options.model = state.defaultModel;
  });
  renderSettings();
  renderDrafts();
}

function renderSettings() {
  const settings = state.settings || {};
  document.getElementById("price-per-million").value =
    settings.price_per_million_tokens ?? "";
  document.getElementById("price-currency").value = settings.currency || "CNY";
  document.getElementById("price-note").value = settings.price_note || "";
}

function renderDrafts() {
  draftListEl.innerHTML = "";
  state.drafts.forEach((draft) => {
    const tpl = document.getElementById("draft-template");
    const node = tpl.content.firstElementChild.cloneNode(true);
    node.dataset.id = draft.id;

    const nameEl = node.querySelector(".draft-name");
    const promptEl = node.querySelector(".draft-prompt");
    const modelEl = node.querySelector(".draft-model");
    const inputModeEl = node.querySelector(".draft-input-mode");
    const ratioEl = node.querySelector(".draft-ratio");
    const resolutionEl = node.querySelector(".draft-resolution");
    const durationEl = node.querySelector(".draft-duration");
    const audioEl = node.querySelector(".draft-audio");
    const watermarkEl = node.querySelector(".draft-watermark");
    const lastFrameEl = node.querySelector(".draft-last-frame");
    const imageUploadEl = node.querySelector(".draft-image-upload");
    const videoUploadEl = node.querySelector(".draft-video-upload");
    const audioUploadEl = node.querySelector(".draft-audio-upload");

    nameEl.value = draft.name;
    promptEl.value = draft.prompt;
    const modelOptions = state.modelOptions.length
      ? state.modelOptions
      : [{ id: state.defaultModel, label: state.defaultModel }];
    modelEl.innerHTML = modelOptions
      .map((item) => `<option value="${escapeHtml(item.id)}">${escapeHtml(item.label)}</option>`)
      .join("");
    modelEl.value = draft.options.model || state.defaultModel;
    inputModeEl.value = draft.options.input_mode || "text";
    ratioEl.value = draft.options.ratio;
    resolutionEl.value = draft.options.resolution;
    durationEl.value = draft.options.duration;
    audioEl.checked = draft.options.generate_audio;
    watermarkEl.checked = draft.options.watermark;
    lastFrameEl.checked = draft.options.return_last_frame;

    updateMediaVisibility(node, inputModeEl.value);
    syncDraftUploads(node, draft);

    nameEl.addEventListener("input", (e) => (draft.name = e.target.value));
    promptEl.addEventListener("input", (e) => (draft.prompt = e.target.value));
    modelEl.addEventListener("change", (e) => (draft.options.model = e.target.value));
    inputModeEl.addEventListener("change", (e) => {
      draft.options.input_mode = e.target.value;
      updateMediaVisibility(node, e.target.value);
    });
    ratioEl.addEventListener("change", (e) => (draft.options.ratio = e.target.value));
    resolutionEl.addEventListener("change", (e) => (draft.options.resolution = e.target.value));
    durationEl.addEventListener("input", (e) => (draft.options.duration = Number(e.target.value)));
    audioEl.addEventListener("change", (e) => (draft.options.generate_audio = e.target.checked));
    watermarkEl.addEventListener("change", (e) => (draft.options.watermark = e.target.checked));
    lastFrameEl.addEventListener("change", (e) => (draft.options.return_last_frame = e.target.checked));
    imageUploadEl.addEventListener("change", async (e) => {
      await handleLocalUpload(draft, node, "image", e.target.files);
      e.target.value = "";
    });
    videoUploadEl.addEventListener("change", async (e) => {
      await handleLocalUpload(draft, node, "video", e.target.files);
      e.target.value = "";
    });
    audioUploadEl.addEventListener("change", async (e) => {
      await handleLocalUpload(draft, node, "audio", e.target.files);
      e.target.value = "";
    });

    node.querySelector(".remove-draft-btn").addEventListener("click", () => {
      state.drafts = state.drafts.filter((item) => item.id !== draft.id);
      if (!state.drafts.length) state.drafts = [defaultDraft()];
      renderDrafts();
    });

    node.querySelector(".duplicate-draft-btn").addEventListener("click", () => {
      state.drafts.splice(state.drafts.indexOf(draft) + 1, 0, {
        ...structuredClone(draft),
        id: crypto.randomUUID(),
      });
      renderDrafts();
    });

    draftListEl.appendChild(node);
  });
}

function appendLines(existing, values) {
  const lines = String(existing || "")
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
  lines.push(...values.filter(Boolean));
  return [...new Set(lines)].join("\n");
}

function splitLines(value) {
  return String(value || "")
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

function removeLine(value, target) {
  return splitLines(value)
    .filter((line) => line !== target)
    .join("\n");
}

async function uploadLocalFile(file) {
  const formData = new FormData();
  formData.append("file", file);
  const resp = await fetch("/api/upload", {
    method: "POST",
    body: formData,
  });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || JSON.stringify(data));
  return data;
}

async function deleteUploadedFile(url) {
  return fetchJSON("/api/upload/delete", {
    method: "POST",
    body: JSON.stringify({ url }),
  });
}

async function handleLocalUpload(draft, node, mediaType, files) {
  const picked = Array.from(files || []);
  if (!picked.length) return;
  try {
    const currentImageCount =
      countLines(draft.media.reference_images) +
      countLines(draft.media.first_frame_url) +
      countLines(draft.media.last_frame_url);
    const currentVideoCount = countLines(draft.media.reference_videos);
    const currentAudioCount = countLines(draft.media.reference_audios);
    const currentCount =
      mediaType === "image" ? currentImageCount : mediaType === "video" ? currentVideoCount : currentAudioCount;
    const limit = MEDIA_LIMITS[mediaType];
    if (currentCount + picked.length > limit) {
      throw new Error(
        `${mediaType === "image" ? "参考图片" : mediaType === "video" ? "参考视频" : "参考音频"}最多只能上传 ${limit} 个，当前已上传 ${currentCount} 个。`
      );
    }

    const uploaded = [];
    for (const file of picked) {
      const result = await uploadLocalFile(file);
      uploaded.push(result.url);
    }
    const mode = draft.options.input_mode || "text";
    if (mediaType === "image") {
      if (mode === "first_frame") {
        draft.media.first_frame_url = uploaded[0] || "";
      } else if (mode === "first_last_frame") {
        if (!draft.media.first_frame_url) {
          draft.media.first_frame_url = uploaded[0] || "";
          if (uploaded[1]) draft.media.last_frame_url = uploaded[1];
        } else {
          draft.media.last_frame_url = uploaded[0] || "";
        }
      } else {
        draft.media.reference_images = appendLines(draft.media.reference_images, uploaded);
      }
    }
    if (mediaType === "video") {
      draft.media.reference_videos = appendLines(draft.media.reference_videos, uploaded);
    }
    if (mediaType === "audio") {
      draft.media.reference_audios = appendLines(draft.media.reference_audios, uploaded);
    }
    syncDraftUploads(node, draft);
  } catch (error) {
    alert(error.message);
  }
}

function countLines(value) {
  return splitLines(value).length;
}

function mediaEntries(draft) {
  const entries = {
    image: [],
    video: [],
    audio: [],
  };
  if (draft.media.first_frame_url) {
    entries.image.push({ kind: "first_frame_url", label: "首帧图片", url: draft.media.first_frame_url });
  }
  if (draft.media.last_frame_url) {
    entries.image.push({ kind: "last_frame_url", label: "尾帧图片", url: draft.media.last_frame_url });
  }
  splitLines(draft.media.reference_images).forEach((url) => {
    entries.image.push({ kind: "reference_images", label: "参考图片", url });
  });
  splitLines(draft.media.reference_videos).forEach((url) => {
    entries.video.push({ kind: "reference_videos", label: "参考视频", url });
  });
  splitLines(draft.media.reference_audios).forEach((url) => {
    entries.audio.push({ kind: "reference_audios", label: "参考音频", url });
  });
  return entries;
}

function displayNameFromUrl(url) {
  try {
    const parsed = new URL(url);
    return parsed.pathname.split("/").filter(Boolean).at(-1) || url;
  } catch {
    return url;
  }
}

function buildPreviewNode(item) {
  const wrap = document.createElement("div");
  wrap.className = "uploaded-preview";

  if (item.kind === "reference_images" || item.kind === "first_frame_url" || item.kind === "last_frame_url") {
    const img = document.createElement("img");
    img.src = item.url;
    img.alt = item.label;
    wrap.addEventListener("click", () => openPreview("image", item.url, item.label));
    wrap.appendChild(img);
    return wrap;
  }

  if (item.kind === "reference_videos") {
    const video = document.createElement("video");
    video.src = item.url;
    video.muted = true;
    video.playsInline = true;
    video.preload = "metadata";
    video.addEventListener("loadeddata", () => {
      try {
        video.currentTime = Math.min(0.1, video.duration || 0);
      } catch {}
    });
    wrap.addEventListener("click", () => openPreview("video", item.url, item.label));
    wrap.appendChild(video);
    return wrap;
  }

  const placeholder = document.createElement("div");
  placeholder.className = "uploaded-preview-placeholder";
  placeholder.textContent = "音频";
  wrap.appendChild(placeholder);
  return wrap;
}

function openPreview(type, url, label) {
  previewContentEl.innerHTML = "";
  if (type === "image") {
    const img = document.createElement("img");
    img.src = url;
    img.alt = label || "预览图";
    previewContentEl.appendChild(img);
  } else if (type === "video") {
    const video = document.createElement("video");
    video.src = url;
    video.controls = true;
    video.preload = "metadata";
    previewContentEl.appendChild(video);
  }
  previewModalEl.classList.remove("hidden");
  previewModalEl.setAttribute("aria-hidden", "false");
}

function closePreview() {
  previewModalEl.classList.add("hidden");
  previewModalEl.setAttribute("aria-hidden", "true");
  previewContentEl.innerHTML = "";
}

async function removeUploadedItem(draft, node, item) {
  try {
    await deleteUploadedFile(item.url);
    if (item.kind === "first_frame_url") {
      draft.media.first_frame_url = "";
    } else if (item.kind === "last_frame_url") {
      draft.media.last_frame_url = "";
    } else {
      draft.media[item.kind] = removeLine(draft.media[item.kind], item.url);
    }
    syncDraftUploads(node, draft);
  } catch (error) {
    alert(error.message);
  }
}

function renderUploadedList(node, draft) {
  const entries = mediaEntries(draft);
  const groups = [
    ["image", ".draft-image-list"],
    ["video", ".draft-video-list"],
    ["audio", ".draft-audio-list"],
  ];
  groups.forEach(([bucket, selector]) => {
    const root = node.querySelector(selector);
    root.innerHTML = "";
    const items = entries[bucket];
    if (!items.length) {
      const empty = document.createElement("div");
      empty.className = "uploaded-empty";
      empty.textContent = "暂无";
      root.appendChild(empty);
      return;
    }
    items.forEach((item) => {
      const row = document.createElement("div");
      row.className = "uploaded-item";
      const meta = document.createElement("div");
      meta.className = "uploaded-item-meta";
      const name = document.createElement("div");
      name.className = "uploaded-item-name";
      name.textContent = `${item.label}：${displayNameFromUrl(item.url)}`;
      const url = document.createElement("div");
      url.className = "uploaded-item-url";
      url.textContent = item.url;
      meta.append(name, url);
      const btn = document.createElement("button");
      btn.className = "btn btn-tiny";
      btn.textContent = "移除";
      btn.addEventListener("click", async () => {
        await removeUploadedItem(draft, node, item);
      });
      row.append(buildPreviewNode(item), meta, btn);
      root.appendChild(row);
    });
  });
}

function pathBasename(value) {
  const text = String(value || "").trim();
  if (!text) return "";
  return text.split(/[\\/]/).filter(Boolean).at(-1) || text;
}

function loadTaskColumnWidths() {
  try {
    const raw = localStorage.getItem(TASK_COLUMN_STORAGE_KEY);
    if (!raw) return { ...DEFAULT_TASK_COLUMN_WIDTHS };
    const parsed = JSON.parse(raw);
    return { ...DEFAULT_TASK_COLUMN_WIDTHS, ...(parsed || {}) };
  } catch {
    return { ...DEFAULT_TASK_COLUMN_WIDTHS };
  }
}

function saveTaskColumnWidths(widths) {
  localStorage.setItem(TASK_COLUMN_STORAGE_KEY, JSON.stringify(widths));
}

function applyTaskColumnWidths(widths = loadTaskColumnWidths()) {
  if (!taskTableColgroupEl) return;
  taskTableColgroupEl.querySelectorAll("col[data-col-key]").forEach((col) => {
    const key = col.dataset.colKey;
    const width = widths[key];
    if (!width) return;
    col.style.width = `${width}px`;
  });
}

function initTaskColumnResize() {
  const widths = loadTaskColumnWidths();
  applyTaskColumnWidths(widths);
  document.querySelectorAll(".col-resizer[data-resize-key]").forEach((handle) => {
    handle.addEventListener("mousedown", (event) => {
      event.preventDefault();
      const key = handle.dataset.resizeKey;
      const th = handle.parentElement;
      const startX = event.clientX;
      const startWidth = th.getBoundingClientRect().width;
      const minWidth = key === "status" ? 110 : key === "actions" ? 84 : 120;

      function onMove(moveEvent) {
        const nextWidth = Math.max(minWidth, Math.round(startWidth + moveEvent.clientX - startX));
        widths[key] = nextWidth;
        applyTaskColumnWidths(widths);
      }

      function onUp() {
        saveTaskColumnWidths(widths);
        document.removeEventListener("mousemove", onMove);
        document.removeEventListener("mouseup", onUp);
        document.body.classList.remove("col-resizing");
      }

      document.body.classList.add("col-resizing");
      document.addEventListener("mousemove", onMove);
      document.addEventListener("mouseup", onUp);
    });
  });
}

function syncDraftMediaSummary(node, draft) {
  const imageCount =
    countLines(draft.media.reference_images) +
    countLines(draft.media.first_frame_url) +
    countLines(draft.media.last_frame_url);
  const videoCount = countLines(draft.media.reference_videos);
  const audioCount = countLines(draft.media.reference_audios);
  node.querySelector(".draft-image-status").textContent = imageCount ? `图片：已上传 ${imageCount} 个` : "图片：未上传";
  node.querySelector(".draft-video-status").textContent = videoCount ? `视频：已上传 ${videoCount} 个` : "视频：未上传";
  node.querySelector(".draft-audio-status").textContent = audioCount ? `音频：已上传 ${audioCount} 个` : "音频：未上传";
}

function syncDraftUploads(node, draft) {
  syncDraftMediaSummary(node, draft);
  renderUploadedList(node, draft);
}

function updateMediaVisibility(node, mode) {
  node.querySelectorAll(".upload-field").forEach((el) => {
    const enabled =
      (mode === "first_frame" && el.classList.contains("mode-first-frame")) ||
      (mode === "first_last_frame" && el.classList.contains("mode-first-last-frame")) ||
      (mode === "reference" && el.classList.contains("mode-reference"));
    el.classList.toggle("hidden", !enabled);
  });
  const summaryEl = node.querySelector(".upload-summary");
  summaryEl.classList.toggle("hidden", mode === "text");
  node.querySelector(".uploaded-items").classList.toggle("hidden", mode === "text");
}

function textHasValue(value) {
  return String(value || "").trim().length > 0;
}

function draftHasSubmittableInput(draft) {
  const mode = draft.options.input_mode || "text";
  if (mode === "text") return textHasValue(draft.prompt);
  if (mode === "first_frame") return textHasValue(draft.media.first_frame_url) || textHasValue(draft.prompt);
  if (mode === "first_last_frame") {
    return textHasValue(draft.media.first_frame_url) || textHasValue(draft.media.last_frame_url) || textHasValue(draft.prompt);
  }
  return (
    textHasValue(draft.prompt) ||
    textHasValue(draft.media.reference_images) ||
    textHasValue(draft.media.reference_videos) ||
    textHasValue(draft.media.reference_audios)
  );
}

function taskStatusClass(status) {
  return `status-pill status-${status || "queued"}`;
}

function formatUnixSeconds(value) {
  if (!value) return "-";
  const date = new Date(Number(value) * 1000);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleString("zh-CN", { hour12: false });
}

function taskActionButton(label, onClick, disabled = false) {
  const btn = document.createElement("button");
  btn.className = "btn btn-tiny";
  btn.textContent = label;
  btn.disabled = disabled;
  btn.addEventListener("click", onClick);
  return btn;
}

function renderTasks() {
  taskTableBodyEl.innerHTML = "";
  if (!state.tasks.length) {
    const row = document.createElement("tr");
    row.innerHTML = `<td colspan="8"><div class="empty">还没有任务，先从上面提交一批。</div></td>`;
    taskTableBodyEl.appendChild(row);
    return;
  }

  state.tasks.forEach((task) => {
    const row = document.createElement("tr");
    const content = (task.result || {}).content || {};
    const selectedCell = document.createElement("td");
    selectedCell.className = "small";
    selectedCell.innerHTML = `<input type="checkbox" data-task-id="${task.id}" class="task-select" />`;

    const taskCell = document.createElement("td");
    const orderCreatedAt = task.result?.created_at || task.created_at;
    const orderUpdatedAt = task.result?.updated_at || task.updated_at;
    taskCell.innerHTML = `
      <div class="task-name">${escapeHtml(task.name || task.remote_task_id || task.id)}</div>
      <div class="task-meta">下单时间: ${escapeHtml(formatUnixSeconds(orderCreatedAt))}</div>
      <div class="task-meta">最近更新: ${escapeHtml(formatUnixSeconds(orderUpdatedAt))}</div>
      <div class="task-meta">本地ID: ${escapeHtml(task.id)}</div>
      <div class="task-meta">远端ID: ${escapeHtml(task.remote_task_id || "-")}</div>
    `;

    const statusCell = document.createElement("td");
    statusCell.innerHTML = `
      <div class="${taskStatusClass(task.status)}">${escapeHtml(task.status || "-")}</div>
      ${task.error ? `<div class="task-meta">${escapeHtml(task.error)}</div>` : ""}
    `;

    const promptCell = document.createElement("td");
    promptCell.innerHTML = `<div class="task-prompt">${escapeHtml(task.prompt || "")}</div>`;

    const paramsCell = document.createElement("td");
    paramsCell.innerHTML = `
      <div class="task-params">model: ${escapeHtml(task.payload?.model || "-")}</div>
      <div class="task-params">ratio: ${escapeHtml(task.payload?.ratio || "-")}</div>
      <div class="task-params">resolution: ${escapeHtml(task.payload?.resolution || "-")}</div>
      <div class="task-params">duration: ${escapeHtml(String(task.payload?.duration || "-"))}</div>
      <div class="task-params">audio: ${task.payload?.generate_audio ? "on" : "off"}</div>
    `;

    const usageCell = document.createElement("td");
    const tokenText =
      task.usage_total_tokens != null
        ? `${Number(task.usage_total_tokens).toLocaleString()} tokens`
        : "暂无 token";
    const settings = state.settings || {};
    const estimated =
      task.estimated_cost != null
        ? `约 ${task.estimated_cost} ${escapeHtml(settings.currency || "CNY")}`
        : settings.price_per_million_tokens != null
          ? "暂无成本估算"
          : "未配置单价";
    usageCell.innerHTML = `
      <div class="task-usage">${tokenText}</div>
      <div class="task-usage">${estimated}</div>
    `;

    const returnCell = document.createElement("td");
    const downloadedFile = pathBasename(task.downloaded_video_path);
    returnCell.innerHTML = `
      <div class="task-links">${content.video_url ? `<a class="link" target="_blank" href="${content.video_url}">打开视频链接</a>` : "暂无视频链接"}</div>
      ${
        task.downloaded_video_path
          ? `<div class="task-links"><a class="link task-local-link" href="file:///${task.downloaded_video_path.replaceAll("\\", "/")}" title="${escapeHtml(task.downloaded_video_path)}">${escapeHtml(downloadedFile || "本地文件")}</a></div>`
          : ""
      }
    `;

    const actionsCell = document.createElement("td");
    actionsCell.className = "task-actions";
    actionsCell.appendChild(
      taskActionButton("刷新", async () => {
        await refreshTasks([task.id]);
      })
    );
    actionsCell.appendChild(
      taskActionButton(
        "下载",
        async () => {
          try {
            await fetchJSON(`/api/download?task_id=${encodeURIComponent(task.id)}`);
            await loadTasks();
          } catch (error) {
            alert(error.message);
          }
        },
        !content.video_url
      )
    );
    actionsCell.appendChild(
      taskActionButton("复制提示词", async () => {
        await navigator.clipboard.writeText(task.prompt || "");
      })
    );

    row.append(selectedCell, taskCell, statusCell, promptCell, paramsCell, usageCell, returnCell, actionsCell);
    taskTableBodyEl.appendChild(row);
  });
}

async function loadTasks() {
  const data = await fetchJSON("/api/tasks");
  state.tasks = data.tasks || [];
  renderTasks();
}

async function refreshTasks(taskIds = []) {
  await fetchJSON("/api/tasks/refresh", {
    method: "POST",
    body: JSON.stringify({ task_ids: taskIds }),
  });
  await loadTasks();
}

function collectSelectedTaskIds() {
  return Array.from(document.querySelectorAll(".task-select:checked")).map((el) => el.dataset.taskId);
}

async function submitDrafts() {
  const drafts = state.drafts
    .map((draft) => ({
      name: draft.name,
      prompt: draft.prompt,
      options: draft.options,
      media: draft.media,
    }))
    .filter(draftHasSubmittableInput);

  if (!drafts.length) {
    alert("至少要有一条可提交的草稿，或补充参考素材 URL。");
    return;
  }

  try {
    await fetchJSON("/api/tasks", {
      method: "POST",
      body: JSON.stringify({ drafts }),
    });
    await loadTasks();
  } catch (error) {
    alert(error.message);
  }
}

async function saveSettings() {
  const payload = {
    price_per_million_tokens: document.getElementById("price-per-million").value,
    currency: document.getElementById("price-currency").value.trim() || "CNY",
    price_note: document.getElementById("price-note").value.trim(),
  };
  state.settings = await fetchJSON("/api/settings", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  renderSettings();
  await loadTasks();
}

function importPrompts() {
  const lines = bulkPromptsEl.value
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
  if (!lines.length) {
    alert("请先在导入框里每行填一个提示词。");
    return;
  }

  state.drafts.push(
    ...lines.map((line) => ({
      ...defaultDraft(),
      prompt: line,
      name: line.slice(0, 24),
    }))
  );
  renderDrafts();
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function init() {
  state.drafts = [defaultDraft()];
  renderDrafts();
  renderTasks();

  document.getElementById("preview-close-btn").addEventListener("click", closePreview);
  previewModalEl.addEventListener("click", (e) => {
    if (e.target.dataset.closePreview === "true") closePreview();
  });

  document.getElementById("add-draft-btn").addEventListener("click", () => {
    state.drafts.push(defaultDraft());
    renderDrafts();
  });
  document.getElementById("submit-drafts-btn").addEventListener("click", submitDrafts);
  document.getElementById("save-settings-btn").addEventListener("click", async () => {
    try {
      await saveSettings();
    } catch (error) {
      alert(error.message);
    }
  });
  document.getElementById("import-prompts-btn").addEventListener("click", importPrompts);
  document.getElementById("refresh-all-btn").addEventListener("click", async () => {
    await refreshTasks();
  });
  document.getElementById("delete-selected-btn").addEventListener("click", async () => {
    const taskIds = collectSelectedTaskIds();
    if (!taskIds.length) {
      alert("先选中要删除的任务。");
      return;
    }
    await fetchJSON("/api/tasks/delete", {
      method: "POST",
      body: JSON.stringify({ task_ids: taskIds }),
    });
    await loadTasks();
  });
  document.getElementById("select-all-tasks").addEventListener("change", (e) => {
    document.querySelectorAll(".task-select").forEach((el) => {
      el.checked = e.target.checked;
    });
  });

  renderConfig(await fetchJSON("/api/config"));
  initTaskColumnResize();
  await loadTasks();
  setInterval(loadTasks, 15000);
}

init().catch((error) => {
  alert(error.message);
});
