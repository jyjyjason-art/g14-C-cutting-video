const statusEl = document.getElementById("status");
const textEl = document.getElementById("text");
const filenameEl = document.getElementById("filename");
const generateBtn = document.getElementById("generateBtn");
const refreshBtn = document.getElementById("refreshBtn");
const outputFilesEl = document.getElementById("outputFiles");
const inputFilesEl = document.getElementById("inputFiles");

function setStatus(message, type = "") {
  statusEl.textContent = message;
  statusEl.className = `status ${type}`.trim();
}

function escapeHtml(str) {
  return str
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

async function loadOutputs() {
  const res = await fetch("/api/files");
  const data = await res.json();
  if (!data.files.length) {
    outputFilesEl.innerHTML = `<div class="empty">还没有输出文件</div>`;
    return;
  }
  outputFilesEl.innerHTML = data.files
    .map(
      (file) => `
        <div class="audio-row">
          <div class="file-name">${escapeHtml(file.name)}</div>
          <div class="subtle">${Math.round(file.size / 1024)} KB</div>
          <audio controls src="${file.url}"></audio>
        </div>
      `
    )
    .join("");
}

async function loadInputFiles() {
  const res = await fetch("/api/input-files");
  const data = await res.json();
  if (!data.files.length) {
    inputFilesEl.innerHTML = `<div class="empty">in 目录里还没有 txt 或 md 文案</div>`;
    return;
  }
  inputFilesEl.innerHTML = data.files
    .map(
      (file) => `
        <div class="file-row">
          <div>
            <div class="file-name">${escapeHtml(file.name)}</div>
            <div class="subtle">点击后直接按文件名生成到 out/</div>
          </div>
          <button class="ghost" data-input="${escapeHtml(file.name)}">从这个文件生成</button>
        </div>
      `
    )
    .join("");

  inputFilesEl.querySelectorAll("button[data-input]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const inputName = btn.getAttribute("data-input");
      setStatus(`正在生成 ${inputName} ...`);
      btn.disabled = true;
      try {
        const res = await fetch("/api/synthesize-from-input", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ input_name: inputName }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "生成失败");
        setStatus(`生成成功：${data.file.name}`, "success");
        await loadOutputs();
      } catch (err) {
        setStatus(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    });
  });
}

generateBtn.addEventListener("click", async () => {
  const text = textEl.value.trim();
  const filename = filenameEl.value.trim();
  if (!text) {
    setStatus("请先输入文案内容", "error");
    return;
  }
  if (!filename) {
    setStatus("请先输入输出文件名", "error");
    return;
  }

  generateBtn.disabled = true;
  setStatus("正在生成音频...");
  try {
    const res = await fetch("/api/synthesize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, filename }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "生成失败");
    setStatus(`生成成功：${data.file.name}`, "success");
    await loadOutputs();
  } catch (err) {
    setStatus(err.message, "error");
  } finally {
    generateBtn.disabled = false;
  }
});

refreshBtn.addEventListener("click", loadOutputs);

loadOutputs();
loadInputFiles();
