const OUTPUT_BASE = "/output";

const state = {
  missions: [],
  missionEntries: [],
  mission: null,
  selectedEventIndex: 0,
  selectedFileIndex: 0,
};

const els = {
  missionSelect: document.getElementById("mission-select"),
  missionSummary: document.getElementById("mission-summary"),
  summaryEvents: document.getElementById("summary-events"),
  summaryFiles: document.getElementById("summary-files"),
  summaryChanges: document.getElementById("summary-changes"),
  summaryGenerated: document.getElementById("summary-generated"),
  loadError: document.getElementById("load-error"),
  appMain: document.querySelector(".app-main"),
  eventCount: document.getElementById("event-count"),
  timeline: document.getElementById("timeline"),
  eventTitle: document.getElementById("event-title"),
  eventPosition: document.getElementById("event-position"),
  prevEvent: document.getElementById("prev-event"),
  nextEvent: document.getElementById("next-event"),
  fileTabs: document.getElementById("file-tabs"),
  diffStats: document.getElementById("diff-stats"),
  diffView: document.querySelector("#diff-view code"),
};

function showError(message) {
  els.loadError.hidden = false;
  els.loadError.textContent = message;
  els.appMain.hidden = true;
}

function clearError() {
  els.loadError.hidden = true;
  els.loadError.textContent = "";
}

async function fetchJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Failed to load ${url} (${response.status})`);
  }
  return response.json();
}

/**
 * Format an ISO-8601 UTC timestamp for display without local timezone conversion.
 * Parses the stored UTC wall-clock components directly (never uses toLocaleString).
 */
function formatTimestamp(iso) {
  if (!iso) {
    return "";
  }
  const match = iso.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})Z?$/);
  if (match) {
    const [, year, month, day, hour, minute, second] = match;
    return `${year}-${month}-${day} ${hour}:${minute}:${second} UTC`;
  }
  return iso;
}

function escapeHtml(text) {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function prefixForType(type) {
  if (type === "add") return "+";
  if (type === "rem") return "-";
  return " ";
}

function renderDiffLines(diff) {
  if (!diff || diff.length === 0) {
    return '<div class="diff-line ctx"><span class="diff-ln"></span><span class="diff-prefix"></span><span class="diff-text">No line changes recorded.</span></div>';
  }

  return diff
    .map((line) => {
      const type = line.type || "ctx";
      return (
        `<div class="diff-line ${type}">` +
        `<span class="diff-ln">${line.ln ?? ""}</span>` +
        `<span class="diff-prefix">${prefixForType(type)}</span>` +
        `<span class="diff-text">${escapeHtml(line.text ?? "")}</span>` +
        `</div>`
      );
    })
    .join("");
}

function currentEvent() {
  if (!state.mission?.events?.length) {
    return null;
  }
  return state.mission.events[state.selectedEventIndex];
}

function currentFile() {
  const event = currentEvent();
  if (!event?.files?.length) {
    return null;
  }
  return event.files[state.selectedFileIndex];
}

function updateMissionSummary() {
  const mission = state.mission;
  if (!mission) {
    els.missionSummary.hidden = true;
    return;
  }

  const summary = mission.summary || {};
  els.summaryEvents.textContent = `${summary.events ?? 0} events`;
  els.summaryFiles.textContent = `${summary.files_modified ?? 0} files modified`;
  els.summaryChanges.textContent = `${summary.total_changes ?? 0} line changes`;
  els.summaryGenerated.textContent = mission.generated_at
    ? `Generated ${formatTimestamp(mission.generated_at)}`
    : "";
  els.missionSummary.hidden = false;
}

function renderTimeline() {
  const events = state.mission?.events || [];
  els.eventCount.textContent = String(events.length);
  els.timeline.innerHTML = "";

  events.forEach((event, index) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "timeline-item";
    if (index === state.selectedEventIndex) {
      button.classList.add("is-selected");
    }

    const fileNames = event.files.map((file) => file.name).join(", ");
    const stats = event.stats || { add: 0, rem: 0 };

    button.innerHTML =
      `<span class="timeline-time">${formatTimestamp(event.timestamp)}</span>` +
      `<span class="timeline-meta">` +
      `<span>${event.files.length} file${event.files.length === 1 ? "" : "s"}</span>` +
      `<span class="stat-add">+${stats.add}</span>` +
      `<span class="stat-rem">-${stats.rem}</span>` +
      `</span>` +
      `<span class="timeline-files">${escapeHtml(fileNames)}</span>`;

    button.addEventListener("click", () => selectEvent(index));
    item.appendChild(button);
    els.timeline.appendChild(item);
  });
}

function renderFileTabs() {
  const event = currentEvent();
  const files = event?.files || [];

  els.fileTabs.innerHTML = "";
  if (files.length <= 1) {
    els.fileTabs.hidden = true;
    return;
  }

  els.fileTabs.hidden = false;
  files.forEach((file, index) => {
    const tab = document.createElement("button");
    tab.type = "button";
    tab.className = "file-tab";
    tab.role = "tab";
    tab.textContent = file.name;
    tab.setAttribute("aria-selected", String(index === state.selectedFileIndex));
    if (index === state.selectedFileIndex) {
      tab.classList.add("is-active");
    }
    tab.addEventListener("click", () => selectFile(index));
    els.fileTabs.appendChild(tab);
  });
}

function renderDiffPanel() {
  const event = currentEvent();
  const file = currentFile();
  const eventTotal = state.mission?.events?.length || 0;

  if (!event || !file) {
    els.eventTitle.textContent = "No events";
    els.eventPosition.textContent = "";
    els.diffStats.hidden = true;
    els.diffView.innerHTML = "";
    els.prevEvent.disabled = true;
    els.nextEvent.disabled = true;
    return;
  }

  els.eventTitle.textContent = `${file.name} — ${formatTimestamp(event.timestamp)}`;
  els.eventPosition.textContent = `${state.selectedEventIndex + 1} / ${eventTotal}`;
  els.prevEvent.disabled = state.selectedEventIndex <= 0;
  els.nextEvent.disabled = state.selectedEventIndex >= eventTotal - 1;

  const stats = file.stats || { add: 0, rem: 0 };
  els.diffStats.hidden = false;
  els.diffStats.innerHTML =
    `Type: <code>${escapeHtml(file.type || "unknown")}</code> · ` +
    `<span class="stat-add">+${stats.add} added</span> · ` +
    `<span class="stat-rem">-${stats.rem} removed</span>`;

  els.diffView.innerHTML = renderDiffLines(file.diff);
}

function render() {
  updateMissionSummary();
  renderTimeline();
  renderFileTabs();
  renderDiffPanel();
  els.appMain.hidden = false;
}

function selectEvent(index) {
  const max = (state.mission?.events?.length || 1) - 1;
  state.selectedEventIndex = Math.max(0, Math.min(index, max));
  state.selectedFileIndex = 0;
  render();

  const selected = els.timeline.querySelector(".is-selected");
  selected?.scrollIntoView({ block: "nearest" });
}

function selectFile(index) {
  const event = currentEvent();
  const max = (event?.files?.length || 1) - 1;
  state.selectedFileIndex = Math.max(0, Math.min(index, max));
  renderFileTabs();
  renderDiffPanel();
}

function viewerUrlForMission(missionId) {
  const entry = state.missionEntries.find((item) => item.id === missionId);
  if (entry?.products?.viewer) {
    return `${OUTPUT_BASE}/${entry.products.viewer}`;
  }
  return `${OUTPUT_BASE}/${missionId}/mission.json`;
}

async function loadMission(missionId) {
  state.mission = await fetchJson(viewerUrlForMission(missionId));
  state.selectedEventIndex = 0;
  state.selectedFileIndex = 0;
  render();
}

function populateMissionSelect() {
  els.missionSelect.innerHTML = "";
  state.missions.forEach((missionId) => {
    const option = document.createElement("option");
    option.value = missionId;
    option.textContent = missionId;
    els.missionSelect.appendChild(option);
  });
}

function missionEntriesFromManifest(manifest) {
  const missions = manifest.missions || [];
  if (missions.length === 0) {
    return [];
  }
  if (typeof missions[0] === "string") {
    return missions.map((id) => ({ id, products: { viewer: `${id}/mission.json` } }));
  }
  return missions;
}

async function init() {
  try {
    const manifest = await fetchJson(`${OUTPUT_BASE}/missions.json`);
    state.missionEntries = missionEntriesFromManifest(manifest);
    state.missions = state.missionEntries.map((entry) => entry.id).filter(Boolean);

    if (state.missions.length === 0) {
      showError(
        "No missions found in output/missions.json. Run glider_diff.py first to generate mission JSON."
      );
      return;
    }

    clearError();
    populateMissionSelect();

    const params = new URLSearchParams(window.location.search);
    const requested = params.get("mission");
    const initialMission = state.missions.includes(requested)
      ? requested
      : state.missions[0];

    els.missionSelect.value = initialMission;
    await loadMission(initialMission);

    els.missionSelect.addEventListener("change", async (event) => {
      try {
        clearError();
        await loadMission(event.target.value);
        const url = new URL(window.location.href);
        url.searchParams.set("mission", event.target.value);
        window.history.replaceState({}, "", url);
      } catch (error) {
        showError(error.message);
      }
    });
  } catch (error) {
    const isFileProtocol = window.location.protocol === "file:";
    const hint = isFileProtocol
      ? "The viewer cannot load JSON from disk via file://. From the project root, run: python -m http.server — then open http://localhost:8000/viewer/"
      : "Ensure output/missions.json exists and the static server is running from the project root.";
    showError(`${error.message}. ${hint}`);
  }
}

els.prevEvent.addEventListener("click", () => selectEvent(state.selectedEventIndex - 1));
els.nextEvent.addEventListener("click", () => selectEvent(state.selectedEventIndex + 1));

document.addEventListener("keydown", (event) => {
  if (event.target.matches("select, input, textarea")) {
    return;
  }
  if (event.key === "ArrowUp") {
    event.preventDefault();
    selectEvent(state.selectedEventIndex - 1);
  } else if (event.key === "ArrowDown") {
    event.preventDefault();
    selectEvent(state.selectedEventIndex + 1);
  } else if (event.key === "ArrowLeft") {
    event.preventDefault();
    selectFile(state.selectedFileIndex - 1);
  } else if (event.key === "ArrowRight") {
    event.preventDefault();
    selectFile(state.selectedFileIndex + 1);
  }
});

init();
