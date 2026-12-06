const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const iconFiles = {
  home: "house",
  download: "download",
  history: "history",
  playlist: "list-video",
  settings: "settings",
  sun: "sun",
  moon: "moon",
  link: "link-2",
  paste: "clipboard-paste",
  plus: "plus",
  chevron: "chevron-down",
  pause: "pause",
  play: "play",
  close: "x",
  trash: "trash-2",
  folder: "folder",
  search: "search",
  clock: "clock-3",
  info: "info",
  check: "check",
  audio: "music-2",
  video: "clapperboard",
  grid: "layout-grid",
  speed: "gauge",
  file: "file-text",
  sparkle: "sparkles",
  minimize: "minus",
  maximize: "square",
  open: "folder-open",
};
const icon = (name, cls = "") =>
  `<span class="ui-icon ${cls}" style="--icon-image:url('icons/${iconFiles[name] || "circle-help"}.svg')" aria-hidden="true"></span>`;
const state = {
  settings: {
    dark: true,
    automatic: true,
    notifications: true,
    videoFolder: "",
    audioFolder: "",
    ffmpegLocation: "",
  },
  queue: [],
  history: [],
  playlist: null,
  busy: false,
  inspecting: false,
  ready: false,
  view: "home",
  filter: "Todos",
  category: "Todas",
  mode: "Vídeo",
  quality: "Melhor qualidade",
  playlistSelection: new Set(),
};

function setupSelect(id, options, selected, onChange) {
  const box = document.getElementById(id);
  box.dataset.value = selected;
  box.innerHTML = `<button class="select-trigger" type="button" aria-haspopup="listbox" aria-expanded="false"><span class="select-label">${escapeHtml(selected)}</span>${icon("chevron", "select-caret")}</button><div class="select-menu" role="listbox">${options.map((value) => `<button class="select-option ${value === selected ? "selected" : ""}" type="button" role="option" aria-selected="${value === selected}" data-value="${escapeAttr(value)}"><span>${escapeHtml(value)}</span>${value === selected ? icon("check", "option-check") : ""}</button>`).join("")}</div>`;
  const trigger = $(".select-trigger", box);
  trigger.onclick = () => {
    $$(".select.open").forEach((other) => {
      if (other !== box) closeSelect(other);
    });
    box.classList.toggle("open");
    trigger.setAttribute("aria-expanded", box.classList.contains("open"));
  };
  $$(".select-option", box).forEach(
    (option) =>
      (option.onclick = () => {
        const value = option.dataset.value;
        box.dataset.value = value;
        $(".select-label", box).textContent = value;
        box.classList.remove("open");
        trigger.setAttribute("aria-expanded", "false");
        onChange(value);
        setupSelect(id, options, value, onChange);
      }),
  );
}
function closeSelect(box) {
  box.classList.remove("open");
  $(".select-trigger", box)?.setAttribute("aria-expanded", "false");
}
document.addEventListener("pointerdown", (e) => {
  if (!e.target.closest(".select")) $$(".select.open").forEach(closeSelect);
});
function escapeHtml(s = "") {
  return String(s).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
}
function escapeAttr(s = "") {
  return escapeHtml(s).replace(/`/g, "&#96;");
}
function humanSize(bytes) {
  if (!bytes) return "—";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0,
    n = bytes;
  while (n >= 1024 && i < 3) {
    n /= 1024;
    i++;
  }
  return `${n.toFixed(i ? 1 : 0)} ${units[i]}`;
}
function speedText(value) {
  return value ? `${(value / 1048576).toFixed(1)} MB/s` : "— MB/s";
}
function etaText(value) {
  if (value === null || value === undefined) return "Calculando…";
  let n = Math.max(0, Math.floor(value)),
    m = Math.floor(n / 60),
    s = n % 60,
    h = Math.floor(m / 60);
  return h ? `${h}h ${m % 60}m` : m ? `${m}m ${s}s` : `${s}s`;
}
function activeItems() {
  return state.queue.filter((j) =>
    isActive(j),
  );
}
function isActive(job) {
  return !["Na fila", "Concluído", "Falhou", "Cancelado"].includes(job.status);
}
function renderAnalysis() {
  $("#analysisStatus").hidden = !state.inspecting;
  $("#addButton").disabled = state.inspecting || !state.ready;
  $("#addButton").innerHTML = state.inspecting ? '<span class="spinner"></span>Analisando…' : `${icon("download")}${state.settings.automatic ? "Baixar" : "Adicionar à fila"}`;
}
function selectedItems() {
  let items = [...state.queue];
  if (state.view === "playlists")
    items = items.filter((j) => j.category === "playlist" || j.playlistTitle);
  else if (state.view === "history") {
    const merged = new Map(
      [
        ...state.history,
        ...items.filter((j) =>
          ["Concluído", "Falhou", "Cancelado"].includes(j.status),
        ),
      ].map((j) => [j.id, j]),
    );
    items = [...merged.values()].sort(
      (a, b) => (b.finishedAt || 0) - (a.finishedAt || 0),
    );
  } else if (state.view === "downloads")
    items = items.filter((j) =>
      isActive(j) || j.status === "Na fila",
    );
  if (state.category !== "Todas")
    items = items.filter((j) =>
      state.category === "Vídeos"
        ? j.category === "video"
        : state.category === "Áudios"
          ? j.category === "audio"
          : j.category === "playlist" || j.playlistTitle,
    );
  if (state.filter === "Baixando")
    items = items.filter((j) => isActive(j) && j.status !== "Pausado");
  if (state.filter === "Pausados")
    items = items.filter((j) => j.status === "Pausado");
  if (state.filter === "Concluídos")
    items = items.filter((j) => j.status === "Concluído");
  if (state.filter === "Falhas")
    items = items.filter((j) => ["Falhou", "Cancelado"].includes(j.status));
  return items;
}
function renderNav() {
  const nav = [
    ["home", "Início", "home"],
    ["downloads", "Downloads", "download"],
    ["history", "Histórico", "history"],
    ["playlists", "Playlists", "playlist"],
  ];
  $("#mainNav").innerHTML = nav
    .map(
      ([id, name, ic]) =>
        `<button class="nav-button ${state.view === id ? "active" : ""}" data-view="${id}">${icon(ic)}${name}</button>`,
    )
    .join("");
  $$(".nav-button").forEach(
    (b) =>
      (b.onclick = () => {
        state.view = b.dataset.view;
        state.filter = "Todos";
        render();
      }),
  );
}
function renderFilters() {
  const values = ["Todos", "Baixando", "Pausados", "Concluídos", "Falhas"];
  $("#filterTabs").innerHTML = values
    .map(
      (v) =>
        `<button class="filter-tab ${state.filter === v ? "active" : ""}" data-filter="${v}">${v}</button>`,
    )
    .join("");
  $$(".filter-tab").forEach(
    (b) =>
      (b.onclick = () => {
        state.filter = b.dataset.filter;
        render();
      }),
  );
  setupSelect(
    "categorySelect",
    ["Todas", "Vídeos", "Áudios", "Playlists"],
    state.category,
    (v) => {
      state.category = v;
      render();
    },
  );
}
function renderRow(job, index) {
  const pct = Math.max(0, Math.min(100, Number(job.progress) || 0));
  const inProgress = isActive(job);
  const indeterminate = inProgress && job.status !== "Pausado" && (job.indeterminate || job.status === "Preparando");
  const canRemove = !inProgress && state.view !== "history";
  const stats =
    job.status === "Baixando"
      ? `${etaText(job.eta)} restantes · ${speedText(job.speed)}`
      : job.status === "Concluído"
        ? humanSize(job.size)
        : job.status === "Pausado"
          ? "Download pausado"
          : job.status === "Falhou"
            ? escapeHtml(job.error || "Tente novamente ou confira o link.")
            : job.status === "Preparando"
              ? "Preparando download…"
              : inProgress ? escapeHtml(job.status) + "…" : job.status === "Cancelado" ? "Download cancelado" : "Aguardando início";
  const source = job.final || job.folder || "";
  const statusColor =
    job.status === "Concluído"
      ? ' style="color:var(--green);background:var(--green-soft)"'
      : job.status === "Falhou"
        ? ' style="color:var(--danger)"'
        : "";
  return `<article class="queue-row" style="animation-delay:${Math.min(index, 8) * 35}ms"><div class="thumbnail-wrap ${job.thumbnail ? "" : "no-thumb"}">${job.thumbnail ? `<img src="${escapeAttr(job.thumbnail)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.style.opacity='0'">` : icon(job.category === "audio" ? "audio" : job.category === "playlist" ? "playlist" : "video")}<span class="duration-chip">${job.playlistTitle || job.category === "playlist" ? "Playlist" : job.mode === "Áudio" ? "Áudio" : ""}</span></div><div class="job-info"><div class="job-title-row"><div class="job-title" title="${escapeAttr(job.title)}">${escapeHtml(job.title)}</div><span class="status-pill"${statusColor}>${escapeHtml(job.status)}</span></div><div class="job-meta"><span>${icon(job.mode === "Áudio" ? "audio" : "video")} ${escapeHtml(job.format || "")}</span><span class="meta-chip">${escapeHtml(job.quality || "")}</span><span>${icon("file")} ${job.size ? humanSize(job.size) : job.total ? humanSize(job.total) : "Tamanho estimado indisponível"}</span></div><button class="job-open-link" data-reveal="${escapeAttr(source)}" title="${escapeAttr(source)}">${icon("open")}<span>${job.status === "Concluído" ? escapeHtml(job.final) : "Abrir pasta de destino"}</span></button></div><div class="job-progress"><div class="progress-line"><div class="progress-track ${indeterminate ? "indeterminate" : ""}" role="progressbar" aria-label="${escapeAttr(job.status)}" ${indeterminate ? "" : `aria-valuenow="${Math.round(pct)}" aria-valuemin="0" aria-valuemax="100"`}><div class="progress-fill" style="width:${pct}%"></div></div><span>${indeterminate ? "…" : `${Math.round(pct)}%`}</span></div><div class="progress-stats"><span>${icon("clock")} ${stats}</span><span>${job.downloaded ? humanSize(job.downloaded) : ""}</span></div></div><div class="job-controls">${["Baixando", "Pausado"].includes(job.status) ? `<button class="icon-button" data-pause title="${job.status === "Pausado" ? "Retomar" : "Pausar"}">${icon(job.status === "Pausado" ? "play" : "pause")}</button>` : ""}${["Falhou", "Cancelado"].includes(job.status) && state.view !== "history" ? `<button class="icon-button" data-retry="${escapeAttr(job.id)}" title="Tentar novamente">${icon("play")}</button>` : ""}${canRemove ? `<button class="icon-button" data-remove="${escapeAttr(job.id)}" title="Remover da fila">${icon("trash")}</button>` : ""}</div></article>`;
}
function renderQueue() {
  const visible = selectedItems();
  const pending = state.queue.filter((j) => j.status === "Na fila").length;
  $("#appShell").dataset.page = state.view;
  $("#pageIntro").hidden = state.view === "home";
  $("#pageIntroIcon").innerHTML = icon(
    state.view === "history"
      ? "history"
      : state.view === "playlists"
        ? "playlist"
        : "download",
  );
  const pageTitles = {
    downloads: ["Downloads", "Acompanhe o que está baixando ou aguardando."],
    history: ["Histórico", "Seus downloads concluídos e os que falharam."],
    playlists: ["Playlists", "Itens de playlists ficam reunidos nesta tela."],
  };
  if (state.view !== "home") {
    $("#pageTitle").textContent = pageTitles[state.view][0];
    $("#pageDescription").textContent = pageTitles[state.view][1];
  }
  $("#queueCount").textContent =
    `${visible.length} ${visible.length === 1 ? "item" : "itens"}`;
  $("#queueSubtitle").textContent =
    state.view === "history"
      ? "Resultados anteriores, concluídos ou com falha"
      : state.view === "playlists"
        ? "Downloads organizados por playlist"
        : "Itens ativos e aguardando início";
  $("#queueFooterCount").textContent =
    state.view === "history"
      ? `${visible.length} registros no histórico`
      : `${visible.length} ${visible.length === 1 ? "item" : "itens"} nesta tela`;
  $("#autoStatus").textContent = state.settings.automatic
    ? "Automático · inicia ao adicionar"
    : "Manual · inicie quando estiver pronto";
  $("#pauseButton").innerHTML =
    `${icon(state.queue.some((j) => j.status === "Pausado") ? "play" : "pause")}${state.queue.some((j) => j.status === "Pausado") ? "Retomar" : "Pausar"}`;
  $("#pauseButton").style.display = state.queue.some(j => ["Baixando", "Pausado"].includes(j.status)) ? "inline-flex" : "none";
  $("#cancelButton").innerHTML = `${icon("close")}Cancelar`;
  $("#cancelButton").style.display = state.busy ? "inline-flex" : "none";
  $("#startButton").innerHTML =
    `${icon("download")}Baixar fila${pending ? ` (${pending})` : ""}`;
  $("#startButton").style.display =
    !state.settings.automatic && pending ? "inline-flex" : "none";
  $("#clearFinished").innerHTML = `${icon("trash")} Limpar concluídos`;
  $("#clearFinished").style.display = state.queue.some((j) =>
    ["Concluído", "Falhou", "Cancelado"].includes(j.status),
  )
    ? "inline-flex"
    : "none";
  if (visible.length)
    $("#queueList").innerHTML = visible.map(renderRow).join("");
  else {
    const empty = {
      home: [
        "Sua fila está vazia",
        "Cole um link acima para adicionar um vídeo, áudio ou playlist.",
      ],
      downloads: [
        "Nenhum download ativo",
        "Novos downloads e itens aguardando aparecerão aqui.",
      ],
      history: [
        "Seu histórico está vazio",
        "Os downloads concluídos ou com falha aparecerão aqui.",
      ],
      playlists: [
        "Nenhuma playlist nesta fila",
        "Adicione uma playlist ou selecione faixas de uma playlist.",
      ],
    }[state.view];
    $("#queueList").innerHTML =
      `<div class="empty-state"><div class="empty-symbol">${icon(state.view === "history" ? "history" : state.view === "playlists" ? "playlist" : "plus")}</div><strong>${empty[0]}</strong><span>${empty[1]}</span></div>`;
  }
  $$("[data-remove]").forEach(
    (b) => (b.onclick = () => send("remove", { id: b.dataset.remove })),
  );
  $$("[data-retry]").forEach(b => b.onclick = () => send("retry", {id: b.dataset.retry}));
  $$("[data-pause]").forEach((b) => (b.onclick = () => send("pause")));
  $$("[data-reveal]").forEach(
    (a) =>
      (a.onclick = (e) => {
        e.preventDefault();
        if (a.dataset.reveal) window.luma.reveal(a.dataset.reveal);
      }),
  );
  $("#startButton").onclick = () => send("startQueue");
  $("#pauseButton").onclick = () => send("pause");
  $("#cancelButton").onclick = () => send("cancel");
  $("#clearFinished").onclick = () => send("clearFinished");
}
function renderSidebar() {
  const active = activeItems();
  $("#activeCounter").textContent =
    `${active.length}/${Math.max(1, state.queue.length)}`;
  $("#activeDownload").innerHTML = active.length
    ? active
        .slice(0, 2)
        .map(
          (j) =>
            `<div class="active-card"><img src="${escapeAttr(j.thumbnail || "")}" referrerpolicy="no-referrer" onerror="this.style.opacity='0'"><div><div class="active-title">${escapeHtml(j.title)}</div><div class="active-details">${escapeHtml(j.status)}${j.indeterminate ? "…" : ` · ${Math.round(j.progress || 0)}%`}${j.status === "Baixando" ? ` · ${speedText(j.speed)} · ${etaText(j.eta)}` : ""}</div><div class="active-progress"><span style="width:${Math.min(100, j.progress || 0)}%"></span></div></div></div>`,
        )
        .join("")
    : `<div class="empty-mini">Adicione um link para acompanhar seu progresso.</div>`;
  // Preserve focused/clicked destination controls while progress events arrive.
  const quickKey = JSON.stringify([state.mode, state.quality, state.settings.audioFolder, state.settings.videoFolder]);
  if ($("#quickContent").dataset.key !== quickKey) {
  $("#quickContent").dataset.key = quickKey;
  $("#quickContent").innerHTML =
    `<button class="quick-entry" id="quickMode"><small>Formato</small><strong>${icon(state.mode === "Áudio" ? "audio" : "video")}<span>${escapeHtml(state.mode)} · ${escapeHtml(state.quality)}</span>${icon("chevron")}</strong></button><button class="quick-entry" id="quickFolder"><small>Pasta de destino</small><strong>${icon("folder")}<span>${escapeHtml(state.mode === "Áudio" ? state.settings.audioFolder : state.settings.videoFolder)}</span>${icon("chevron")}</strong></button>`;
  $("#quickMode").onclick = () => {
    state.view = "home";
    render();
    $("#modeSelect .select-trigger").click();
  };
  $("#quickFolder").onclick = () => chooseDestination(state.mode === "Áudio" ? "audio" : "video");
  }
  $("#statusText").innerHTML =
    `<i class="ok-dot"></i> ${!state.ready ? "Conectando ao mecanismo…" : state.inspecting ? "Analisando link…" : state.busy ? "Processando downloads…" : "Pronto para receber links"}`;
}
function renderPlaylistModal() {
  const data = state.playlist;
  if (!data) {
    $("#playlistModal").close();
    return;
  }
  state.playlistSelection.clear();
  $("#playlistTitle").textContent = data.title || "Playlist detectada";
  $("#playlistSubtitle").textContent =
    `${data.entries?.length || data.count || 0} vídeos · selecione tudo ou escolha individualmente.`;
  $("#playlistList").innerHTML = (data.entries || [])
    .map(
      (entry, index) =>
        `<label class="playlist-row" data-title="${escapeAttr(entry.title.toLowerCase())}"><input type="checkbox" value="${index}"><img src="${escapeAttr(entry.thumbnail || "")}" referrerpolicy="no-referrer" loading="lazy" onerror="this.style.opacity='0'"><span><strong>${escapeHtml(entry.title)}</strong><small>${entry.duration ? durationText(entry.duration) : "Vídeo"} · ${escapeHtml(data.format || "")}</small></span><span class="row-index">${String(index + 1).padStart(2, "0")}</span></label>`,
    )
    .join("");
  $("#selectionCount").textContent = "0 selecionados";
  $$("#playlistList input").forEach((c) => (c.onchange = updateSelection));
  $("#selectAll").onclick = () => {
    $$("#playlistList input").forEach((c) => (c.checked = true));
    updateSelection();
  };
  $("#confirmPlaylist").onclick = () => {
    const chosen = [...state.playlistSelection];
    if (!chosen.length) {
      toast("Selecione pelo menos um vídeo.", "", true);
      return;
    }
    send("selectPlaylist", { indexes: chosen });
    state.playlist = null;
    $("#playlistModal").close();
  };
  $("#wholePlaylist").onclick = () => {
    send("selectPlaylist", { indexes: [-1] });
    state.playlist = null;
    $("#playlistModal").close();
  };
  $("#playlistSearch").value = "";
  $("#playlistSearch").oninput = () => {
    const term = $("#playlistSearch").value.toLowerCase();
    $$(".playlist-row").forEach(
      (row) => (row.hidden = !row.dataset.title.includes(term)),
    );
  };
  $("#playlistModal").showModal();
}
function updateSelection() {
  state.playlistSelection = new Set(
    $$("#playlistList input:checked").map((x) => Number(x.value)),
  );
  $("#selectionCount").textContent =
    `${state.playlistSelection.size} selecionado${state.playlistSelection.size === 1 ? "" : "s"}`;
  $("#confirmPlaylist").textContent = state.playlistSelection.size
    ? `Adicionar ${state.playlistSelection.size} à fila`
    : "Adicionar selecionados";
}
function durationText(sec) {
  sec = Number(sec) || 0;
  let m = Math.floor(sec / 60),
    s = Math.floor(sec % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}
function renderSettings() {
  const s = state.settings;
  $("#videoFolderPath").textContent = s.videoFolder || "Pasta não definida";
  $("#audioFolderPath").textContent = s.audioFolder || "Pasta não definida";
  $("#ffmpegPath").textContent = s.ffmpegLocation || "Incluído no aplicativo";
  setToggle("automaticToggle", s.automatic);
  setToggle("notificationsToggle", s.notifications);
  setToggle("darkToggle", s.dark);
}
function setToggle(id, value) {
  const b = $("#" + id);
  b.setAttribute("aria-checked", String(!!value));
}
function toggleSetting(id, key) {
  const value = !state.settings[key];
  state.settings[key] = value;
  send("setSetting", { key, value });
  renderSettings();
  renderTheme();
  renderQueue();
}
function renderTheme() {
  const dark = !!state.settings.dark;
  $("#appShell").dataset.theme = dark ? "dark" : "light";
  $("#themeToggle").innerHTML = icon(dark ? "sun" : "moon");
  $("#themeToggle").title = dark ? "Modo claro" : "Modo escuro";
  $("#themeToggle").onclick = () => toggleSetting("dark", "dark");
}
function render() {
  renderTheme();
  renderNav();
  renderFilters();
  renderQueue();
  renderSidebar();
  renderSettings();
  setupSelect("modeSelect", ["Vídeo", "Áudio"], state.mode, (v) => {
    state.mode = v;
    const opts = qualityOptions();
    state.quality = opts.includes(state.quality) ? state.quality : opts[0];
    render();
  });
  setupSelect("qualitySelect", qualityOptions(), state.quality, (v) => {
    state.quality = v;
    renderSidebar();
  });
  renderAnalysis();
  $("#pasteButton").innerHTML = `${icon("paste")}Colar link`;
  $("#linkIcon").innerHTML = icon("link");
  $("#settingsOpen").innerHTML = icon("settings");
  $("#minimize").innerHTML = icon("minimize");
  $("#maximize").innerHTML = icon("maximize");
  $("#close").innerHTML = icon("close");
  $$(".close-modal").forEach((button) => (button.innerHTML = icon("close")));
  $("#quickIcon").innerHTML = icon("settings");
  $("#aboutIcon").innerHTML = icon("sparkle");
  $("#infoIcon").innerHTML = icon("info");
  $("#folderIcon").innerHTML = icon("folder");
  $("#audioIcon").innerHTML = icon("audio");
  $("#ffmpegIcon").innerHTML = icon("file");
  $("#searchIcon").innerHTML = icon("search");
  $("#heroHint").textContent =
    "Adição manual ativa: pressione “Baixar fila” quando estiver pronto.";
  $("#heroHint").classList.toggle("visible", !state.settings.automatic);
}
function qualityOptions() {
  return state.mode === "Áudio"
    ? ["MP3", "M4A", "Áudio original"]
    : ["Melhor qualidade", "1080p", "720p", "480p"];
}
function send(command, payload = {}) {
  window.luma.send(command, payload);
}
function toast(title, detail = "", error = false) {
  const el = document.createElement("div");
  el.className = `toast${error ? " error" : ""}`;
  el.innerHTML = `<strong>${escapeHtml(title)}</strong>${detail ? `<span>${escapeHtml(detail)}</span>` : ""}`;
  $("#toastRegion").append(el);
  setTimeout(() => el.remove(), 4300);
}
async function chooseDestination(kind) {
  const path = await window.luma.chooseFolder(kind);
  if (path) send("setFolder", {kind, path});
}
function addLink(value) {
  if (state.inspecting || !state.ready) return;
  const url = (value || $("#linkInput").value).trim();
  if (!url) {
    $("#linkInput").focus();
    return;
  }
  if (!/^https?:\/\//i.test(url)) {
    toast(
      "Link inválido",
      "Cole um endereço iniciado por http:// ou https://",
      true,
    );
    return;
  }
  state.inspecting = true;
  renderAnalysis();
  send("inspect", { url, mode: state.mode, quality: state.quality, sessionConsent: $("#sessionConsent").checked, browser: $("#sessionBrowser").value });
  $("#sessionConsent").checked = false;
  $("#sessionBrowser").disabled = true;
  $("#linkInput").focus();
  toast(
    "Link adicionado para análise",
    state.settings.automatic ? "O download começará após a análise." : "Após a análise, clique em Baixar fila.",
  );
}
function bind() {
  $("#sessionConsent").onchange = () => { $("#sessionBrowser").disabled = !$("#sessionConsent").checked; };
  document.addEventListener("keydown", e => { if (e.key === "Escape") $$(".select.open").forEach(closeSelect); });
  $("#addButton").onclick = () => addLink();
  $("#linkInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      addLink();
    }
  });
  $("#pasteButton").onclick = async () => {
    try {
      const text = await navigator.clipboard.readText();
      if (text) {
        $("#linkInput").value = text;

      } else $("#linkInput").focus();
    } catch {
      $("#linkInput").focus();
      toast(
        "Cole o link com Ctrl+V",
        "Clique no campo de link e use o atalho.",
      );
    }
  };
  $("#clearLink").onclick = () => {
    $("#linkInput").value = "";
    $("#linkInput").focus();
  };
  $("#settingsOpen").onclick = $("#quickSettings").onclick = () =>
    $("#settingsModal").showModal();
  $("#minimize").onclick = () => window.luma.minimize();
  $("#maximize").onclick = () => window.luma.maximize();
  $("#close").onclick = () => window.luma.close();
  $("#settingsOpen").innerHTML = icon("settings");
  $("#themeToggle").onclick = () => toggleSetting("dark", "dark");
  $("#chooseVideoFolder").onclick = async () => {
    const p = await window.luma.chooseFolder("video");
    if (p) send("setFolder", { kind: "video", path: p });
  };
  $("#chooseAudioFolder").onclick = async () => {
    const p = await window.luma.chooseFolder("audio");
    if (p) send("setFolder", { kind: "audio", path: p });
  };
  $("#chooseFfmpeg").onclick = async () => {
    const p = await window.luma.chooseFile();
    if (p) {
      state.settings.ffmpegLocation = p;
      send("setSetting", { key: "ffmpegLocation", value: p });
      renderSettings();
    }
  };
  $("#ffmpegHelp").onclick = () => send("openFfmpeg");
  $("#ffmpegOfficial").onclick = () => send("openFfmpeg");
  $("#automaticToggle").onclick = () => toggleSetting("automatic", "automatic");
  $("#notificationsToggle").onclick = () =>
    toggleSetting("notifications", "notifications");
  $("#darkToggle").onclick = () => toggleSetting("dark", "dark");
  $("#quickSettings").onclick = () => $("#settingsModal").showModal();
}
window.luma.onBackend((payload) => {
  switch (payload.event) {
    case "snapshot":
      state.ready = true;
      state.inspecting = !!payload.inspecting;
      state.settings = { ...state.settings, ...payload.settings };
      state.queue = payload.queue || [];
      state.history = payload.history || [];
      state.playlist = payload.playlist || null;
      state.busy = !!payload.busy;
      render();
      if (state.playlist) renderPlaylistModal();
      break;
    case "queue":
      state.inspecting = !!payload.inspecting;
      renderAnalysis();
      state.queue = payload.queue || state.queue;
      state.history = payload.history || state.history;
      state.busy = !!payload.busy;
      renderQueue();
      renderSidebar();
      break;
    case "settings":
      state.settings = { ...state.settings, ...payload.settings };
      renderSettings();
      renderAnalysis();
      renderTheme();
      renderQueue();
      renderSidebar();
      break;
    case "playlist":
      state.playlist = payload.playlist;
      if (state.playlist) renderPlaylistModal();
      else if ($("#playlistModal").open) $("#playlistModal").close();
      break;
    case "error":
      if (payload.kind === "backend") { state.ready = false; state.inspecting = false; renderAnalysis(); }
      showError(payload);
      break;
    case "completed":
      toast("Download concluído", payload.path);
      break;
  }
});
function showError(payload) {
  const ff = payload.kind === "ffmpeg";
  $("#errorEyebrow").textContent = ff
    ? "FFMPEG NECESSÁRIO"
    : "NÃO FOI POSSÍVEL CONCLUIR";
  $("#errorTitle").textContent = ff
    ? "Instale ou localize o FFmpeg"
    : "Ocorreu um problema";
  $("#errorMessage").textContent = payload.message || "Tente novamente.";
  $("#ffmpegHelpPanel").classList.toggle("visible", ff);
  $("#errorModal").showModal();
}
bind();
render();
