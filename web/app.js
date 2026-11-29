const TOKEN = (document.querySelector('meta[name="stemsep-token"]') || {}).content || "";
const $ = (id) => document.getElementById(id);

const state = {
  config: null,
  inputPath: null,
  inputName: null,
  duration: 0,
  mode: "guitar",
  preset: "calidad",
  jobId: null,
  es: null,
  poll: null,
  busy: false,
};

function apiUrl(path) {
  const url = new URL(path, location.origin);
  if (TOKEN) url.searchParams.set("token", TOKEN);
  return url.toString();
}

async function getJSON(path) {
  const res = await fetch(apiUrl(path), { headers: { "X-Token": TOKEN } });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch (_) {}
    throw new Error(detail);
  }
  return res.json();
}

async function postJSON(path, body) {
  const res = await fetch(apiUrl(path), {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Token": TOKEN },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch (_) {}
    throw new Error(detail);
  }
  return res.json();
}

function fmtDur(sec) {
  if (!isFinite(sec) || sec <= 0) return "0:00";
  const m = Math.floor(sec / 60);
  const s = Math.round(sec % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

function fmtEta(sec) {
  if (sec == null || !isFinite(sec)) return "—";
  if (sec < 60) return `${Math.max(1, Math.round(sec))} s`;
  return `${Math.floor(sec / 60)}:${String(Math.round(sec % 60)).padStart(2, "0")}`;
}

function fmtSize(bytes) {
  if (!bytes) return "";
  const mb = bytes / (1024 * 1024);
  return mb >= 1024 ? `${(mb / 1024).toFixed(1)} GB` : `${mb.toFixed(1)} MB`;
}

function numOrNull(id) {
  const raw = $(id).value.trim();
  if (raw === "") return null;
  const n = Number(raw);
  return Number.isFinite(n) ? n : null;
}

function showError(message) {
  const box = $("errorBox");
  box.textContent = message || "Error";
  box.classList.remove("hidden");
}

function clearError() {
  $("errorBox").classList.add("hidden");
  $("errorBox").textContent = "";
}

function currentOptions() {
  const band = $("cascadeBand").value.trim();
  return {
    preset: state.preset,
    quality: $("quality").value,
    pcm: $("pcm").value,
    device: $("device").value,
    no_tta: $("noTta").checked,
    guitar_input: $("guitarInput").value,
    compose: $("compose").value,
    cascade: Number($("cascade").value || 0),
    cascade_gain: Number($("cascadeGain").value || 0.5),
    cascade_band: band || null,
    guitar_overlap: numOrNull("guitarOverlap"),
    guitar_batch: numOrNull("guitarBatch"),
    stage1_overlap: numOrNull("stage1Overlap"),
    stage1_batch: numOrNull("stage1Batch"),
    stage1_shifts: numOrNull("stage1Shifts"),
  };
}

function skipsStage1(opts) {
  return state.mode === "guitar" && opts.compose === "subtract" && opts.guitar_input === "mix";
}

function updateEstimate() {
  if (!state.duration) {
    $("estimateText").textContent = "—";
    $("estimateSub").textContent = "Elegí un archivo";
    return;
  }
  const opts = currentOptions();
  const q = opts.quality || "high";
  const factors = state.config.factors;
  let factor;
  if (skipsStage1(opts)) {
    factor = factors[`guitar_${q}`] || factors.guitar_high;
  } else if (state.mode === "guitar") {
    factor = factors.guitar_ensemble;
  } else {
    factor = factors[`full_${q}`] || factors.full_high;
  }
  factor += 0.06 * opts.cascade;
  const secs = Math.max(15, state.duration * factor);
  $("estimateText").textContent = `≈ ${fmtEta(secs)}`;
  $("estimateSub").textContent = skipsStage1(opts)
    ? `sin stage 1 · ${q}`
    : `${state.mode === "full" ? "todos los stems" : "con stage 1"} · ${q}`;
}

function setMode(mode) {
  state.mode = mode;
  document.querySelectorAll("#modeGroup .seg").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === mode);
  });
  $("fullOnly").classList.toggle("hidden", mode !== "full");
  $("modeHint").textContent = mode === "full"
    ? "Corre SCNet: agrega vocals, drums, bass y other además de guitar/noguitar."
    : "Rápido: guitarra + no guitarra + full. No genera los otros stems.";
  updateEstimate();
}

function applyPreset(name) {
  const preset = state.config.presets[name];
  if (!preset) return;
  state.preset = name;
  $("quality").value = preset.quality;
  $("noTta").checked = !!preset.no_tta;
  $("cascade").value = preset.cascade;
  $("compose").value = preset.compose;
  $("guitarInput").value = preset.guitar_input;
  document.querySelectorAll("#presetGroup .chip").forEach((chip) => {
    chip.classList.toggle("active", chip.dataset.preset === name);
  });
  updateEstimate();
}

function setInput(path, name, info) {
  state.inputPath = path;
  state.inputName = name;
  state.duration = info ? info.duration_s : 0;
  $("fileName").textContent = name || "archivo";
  if (info) {
    $("fileMeta").textContent =
      `${fmtDur(info.duration_s)} · ${info.samplerate} Hz · ${info.channels} ch · ${info.subtype || info.format}`;
  } else {
    $("fileMeta").textContent = "";
  }
  $("fileInfo").classList.remove("hidden");
  $("startBtn").disabled = state.busy || !state.inputPath;
  clearError();
  updateEstimate();
}

async function probe(path, name) {
  const info = await getJSON(`/api/probe?path=${encodeURIComponent(path)}`);
  setInput(path, name || info.name, info);
}

async function uploadFile(file) {
  if (!/\.(wav|mp3)$/i.test(file.name)) {
    showError("Formato no soportado. Usá WAV o MP3.");
    return;
  }
  clearError();
  $("fileName").textContent = `Subiendo ${file.name}…`;
  $("fileInfo").classList.remove("hidden");
  const form = new FormData();
  form.append("file", file, file.name);
  const res = await fetch(apiUrl("/api/upload"), { method: "POST", body: form });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch (_) {}
    throw new Error(detail);
  }
  const data = await res.json();
  await probe(data.path, data.name);
}

async function pickFile() {
  if (window.pywebview && window.pywebview.api && window.pywebview.api.pick_file) {
    const path = await window.pywebview.api.pick_file();
    if (path) await probe(path);
    return;
  }
  $("fileInput").click();
}

async function pickFolder() {
  if (window.pywebview && window.pywebview.api && window.pywebview.api.pick_folder) {
    const path = await window.pywebview.api.pick_folder();
    if (path) {
      $("outDir").value = path;
    }
    return;
  }
  showError("En el navegador no hay diálogo de carpetas: escribí la ruta a mano.");
}

function setBusy(busy) {
  state.busy = busy;
  $("startBtn").disabled = busy || !state.inputPath;
  $("startBtn").textContent = busy ? "Procesando…" : "Separar";
}

function showProgress() {
  $("progressPanel").classList.remove("hidden");
}

function setResultsEnabled(enabled) {
  $("openFolderBtn").disabled = !enabled;
  const zip = $("zipLink");
  zip.classList.toggle("disabled", !enabled);
  zip.setAttribute("aria-disabled", enabled ? "false" : "true");
  zip.tabIndex = enabled ? 0 : -1;
  if (!enabled) zip.href = "#";
}

function resetResults() {
  state.jobId = null;
  $("resultsList").innerHTML = "";
  $("resultsEmpty").classList.remove("hidden");
  $("resultsTitle").textContent = "Resultados";
  setResultsEnabled(false);
}

function renderJob(job) {
  const p = job.progress || {};
  let stage = p.stage || "";
  if (job.status === "queued") {
    stage = "En cola";
  }
  if (stage) $("stageLabel").textContent = stage;
  $("progressMsg").textContent = p.message || (job.status === "queued" ? `Posición ${job.queue_position} en la cola` : "Procesando…");
  const pct = Math.max(0, Math.min(100, Number(p.pct || 0)));
  $("barFill").style.width = `${pct}%`;
  $("pctText").textContent = `${pct.toFixed(0)}%`;
  $("elapsedText").textContent = `${Math.round(p.elapsed_s || 0)} s`;
  $("etaText").textContent = p.eta_s != null ? `ETA ${fmtEta(p.eta_s)}` : "ETA —";
  $("cancelBtn").disabled = !["queued", "running"].includes(job.status);
}

function closeEvents() {
  if (state.es) { state.es.close(); state.es = null; }
  if (state.poll) { clearInterval(state.poll); state.poll = null; }
}

function startPolling(jobId) {
  if (state.poll) clearInterval(state.poll);
  state.poll = setInterval(async () => {
    try {
      const job = await getJSON(`/api/jobs/${jobId}`);
      renderJob(job);
      if (["done", "error", "cancelled"].includes(job.status)) {
        closeEvents();
        finalize(job);
      }
    } catch (err) {
      closeEvents();
      showError(err.message);
      setBusy(false);
      $("cancelBtn").disabled = true;
      setResultsEnabled(false);
    }
  }, 1200);
}

function openEvents(jobId) {
  closeEvents();
  const es = new EventSource(apiUrl(`/api/jobs/${jobId}/events`));
  state.es = es;
  es.onmessage = (ev) => {
    const job = JSON.parse(ev.data);
    renderJob(job);
    if (["done", "error", "cancelled"].includes(job.status)) {
      closeEvents();
      finalize(job);
    }
  };
  es.onerror = () => {
    es.close();
    state.es = null;
    startPolling(jobId);
  };
}

function fileHref(name) {
  return apiUrl(`/api/jobs/${state.jobId}/file/${encodeURIComponent(name)}`);
}

function renderResults(result) {
  const list = $("resultsList");
  list.innerHTML = "";
  const outputs = (result && result.outputs) || [];
  for (const item of outputs) {
    const row = document.createElement("div");
    row.className = "result-item";
    const left = document.createElement("div");
    const title = document.createElement("div");
    title.className = "name";
    title.textContent = item.name;
    const meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = `${fmtSize(item.size)}`;
    left.appendChild(title);
    left.appendChild(meta);
    if (/\.(wav|mp3)$/i.test(item.name)) {
      const audio = document.createElement("audio");
      audio.controls = true;
      audio.preload = "none";
      audio.src = fileHref(item.name);
      left.appendChild(audio);
    }
    const actions = document.createElement("div");
    actions.className = "result-actions";
    const link = document.createElement("a");
    link.href = fileHref(item.name);
    link.download = item.name;
    link.textContent = "Descargar";
    actions.appendChild(link);
    row.appendChild(left);
    row.appendChild(actions);
    list.appendChild(row);
  }
  $("resultsEmpty").classList.add("hidden");
  $("resultsTitle").textContent = "Listo";
  setResultsEnabled(true);
}

function finalize(job) {
  setBusy(false);
  $("cancelBtn").disabled = true;
  if (job.status === "done") {
    renderResults(job.result);
    $("zipLink").href = apiUrl(`/api/jobs/${job.id}/zip`);
    $("stageLabel").textContent = "Completado";
    $("progressMsg").textContent = "Completado";
    $("barFill").style.width = "100%";
    $("pctText").textContent = "100%";
    $("etaText").textContent = "ETA —";
  } else if (job.status === "cancelled") {
    setResultsEnabled(false);
    $("stageLabel").textContent = "Cancelado";
    $("progressMsg").textContent = "Cancelado";
  } else {
    setResultsEnabled(false);
    $("stageLabel").textContent = "Error";
    $("progressMsg").textContent = "Error";
    showError(job.error || "El job falló");
  }
}

async function startJob() {
  if (!state.inputPath) return;
  const outDir = $("outDir").value.trim();
  if (!outDir) {
    showError("Elegí una carpeta de salida.");
    return;
  }
  clearError();
  resetResults();
  showProgress();
  setBusy(true);
  $("cancelBtn").disabled = false;
  $("stageLabel").textContent = "En cola";
  $("progressMsg").textContent = "Enviando job…";
  $("barFill").style.width = "0%";
  $("pctText").textContent = "0%";
  $("elapsedText").textContent = "0 s";
  $("etaText").textContent = "ETA —";
  try {
    const data = await postJSON("/api/jobs", {
      input_path: state.inputPath,
      output_dir: outDir,
      mode: state.mode,
      options: currentOptions(),
    });
    state.jobId = data.job.id;
    renderJob(data.job);
    openEvents(state.jobId);
  } catch (err) {
    setBusy(false);
    $("cancelBtn").disabled = true;
    showError(err.message);
  }
}

async function cancelJob() {
  if (!state.jobId) return;
  try { await postJSON(`/api/jobs/${state.jobId}/cancel`, {}); } catch (err) { showError(err.message); }
}

async function openFolder() {
  if (!state.jobId) return;
  const job = await getJSON(`/api/jobs/${state.jobId}`);
  const data = await postJSON("/api/open-folder", { path: job.output_dir });
  if (!data.ok) showError("No se pudo abrir la carpeta");
}

function bind() {
  $("browseBtn").addEventListener("click", (e) => { e.stopPropagation(); pickFile(); });
  $("dropzone").addEventListener("click", pickFile);
  $("dropzone").addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pickFile(); }
  });
  $("fileInput").addEventListener("change", async (e) => {
    const file = e.target.files && e.target.files[0];
    if (file) { try { await uploadFile(file); } catch (err) { showError(err.message); } }
    e.target.value = "";
  });
  const dz = $("dropzone");
  ["dragenter", "dragover"].forEach((ev) => dz.addEventListener(ev, (e) => {
    e.preventDefault(); dz.classList.add("dragover");
  }));
  ["dragleave", "drop"].forEach((ev) => dz.addEventListener(ev, (e) => {
    e.preventDefault(); dz.classList.remove("dragover");
  }));
  dz.addEventListener("drop", async (e) => {
    const file = e.dataTransfer.files && e.dataTransfer.files[0];
    if (!file) return;
    try { await uploadFile(file); } catch (err) { showError(err.message); }
  });
  $("clearFile").addEventListener("click", () => {
    state.inputPath = null; state.duration = 0;
    $("fileInfo").classList.add("hidden");
    $("startBtn").disabled = true;
    updateEstimate();
  });
  $("pickDirBtn").addEventListener("click", pickFolder);
  document.querySelectorAll("#modeGroup .seg").forEach((btn) => {
    btn.addEventListener("click", () => setMode(btn.dataset.mode));
  });
  document.querySelectorAll("#presetGroup .chip").forEach((chip) => {
    chip.addEventListener("click", () => applyPreset(chip.dataset.preset));
  });
  ["quality", "pcm", "device", "guitarInput", "compose", "cascade", "cascadeGain", "noTta"].forEach((id) => {
    $(id).addEventListener("change", updateEstimate);
  });
  $("startBtn").addEventListener("click", startJob);
  $("cancelBtn").addEventListener("click", cancelJob);
  $("openFolderBtn").addEventListener("click", openFolder);
  window.addEventListener("beforeunload", closeEvents);
  window.addEventListener("pywebviewready", () => {
    document.body.classList.add("desktop");
  });
}

async function main() {
  bind();
  resetResults();
  $("cancelBtn").disabled = true;
  try {
    state.config = await getJSON("/api/config");
    $("outDir").value = state.config.last_output_dir || state.config.default_output_dir;
    $("deviceBadge").textContent = (state.config.defaults.device || "cuda").toUpperCase();
    $("dataBadge").textContent = state.config.data_dir;
    applyPreset("calidad");
    setMode("guitar");
  } catch (err) {
    showError(`No se pudo cargar la configuración: ${err.message}`);
  }
}

main();
