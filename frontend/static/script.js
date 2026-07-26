// ---------- Config ----------
const API_BASE = ""; // same-origin

// ---------- Elements ----------
const form = document.getElementById("search-form");
const input = document.getElementById("topic-input");
const submitBtn = document.getElementById("submit-btn");
const statusBar = document.getElementById("status-bar");
const results = document.getElementById("results");
const topicsContainer = document.getElementById("topics-container");
const emptyState = document.getElementById("empty-state");
const historyList = document.getElementById("history-list");
const userInfo = document.getElementById("user-info");

const modalOverlay = document.getElementById("modal-overlay");
const modalClose = document.getElementById("modal-close");
const modalHeader = document.getElementById("modal-header");
const modalContent = document.getElementById("modal-content");

let currentMainTopic = "";

// ---------- Status helpers ----------
function setStatus(message, isError = false) {
  if (!message) {
    statusBar.classList.add("hidden");
    return;
  }
  statusBar.textContent = message;
  statusBar.classList.toggle("error", isError);
  statusBar.classList.remove("hidden");
}

function setLoadingSubmit(isLoading) {
  submitBtn.disabled = isLoading;
  submitBtn.innerHTML = isLoading
    ? `<span class="spinner"></span> Charting…`
    : `<span>Chart it</span>`;
}

// ---------- History Management ----------
async function loadHistory() {
  try {
    const res = await fetch(`${API_BASE}/api/history`);
    if (!res.ok) return;
    const data = await res.json();
    
    if (data.user_email && userInfo) {
      userInfo.textContent = data.user_email;
    }

    renderHistorySidebar(data.history || []);
  } catch (err) {
    console.warn("Could not fetch learning history:", err);
  }
}

function renderHistorySidebar(historyItems) {
  if (!historyList) return;
  historyList.innerHTML = "";

  if (!historyItems.length) {
    historyList.innerHTML = `<li class="history-empty">No past topics found.</li>`;
    return;
  }

  historyItems.forEach((item) => {
    const topicName = item.main_topic;
    const li = document.createElement("li");
    li.className = "history-item";
    if (topicName === currentMainTopic) {
      li.classList.add("active");
    }

    li.innerHTML = `
      <span class="history-item-icon">❖</span>
      <span>${escapeHtml(topicName)}</span>
    `;

    li.addEventListener("click", () => {
      selectHistoryTopic(topicName);
    });

    historyList.appendChild(li);
  });
}

async function selectHistoryTopic(mainTopic) {
  currentMainTopic = mainTopic;
  input.value = mainTopic;

  // Highlight active history item in sidebar
  document.querySelectorAll(".history-item").forEach((el) => {
    if (el.textContent.includes(mainTopic)) {
      el.classList.add("active");
    } else {
      el.classList.remove("active");
    }
  });

  setStatus(`Loading stored roadmap for "${mainTopic}"…`);
  results.classList.add("hidden");
  emptyState.classList.add("hidden");

  try {
    const res = await fetch(`${API_BASE}/api/history/${encodeURIComponent(mainTopic)}`);
    if (!res.ok) throw new Error("Failed to load topic from database.");
    const data = await res.json();

    if (data.roadmap) {
      const topics = normalizeTopics(data.roadmap);
      renderTopics(topics);
      setStatus("");
    } else if (data.error) {
      throw new Error(data.error);
    }
  } catch (err) {
    setStatus(`Couldn't load topic history: ${err.message}`, true);
  }
}

// ---------- Normalize backend response shapes ----------
function normalizeTopics(raw) {
  if (!raw) return [];

  // Shape: { topics: [ { topic, sub_topics }, ... ] }
  if (raw.topics && Array.isArray(raw.topics)) {
    return normalizeTopics(raw.topics);
  }

  // Shape: [ { topic, sub_topics }, ... ]  (or subtopics / subTopics variants)
  if (Array.isArray(raw)) {
    return raw.map((item) => {
      if (typeof item === "string") {
        return { topic: item, subTopics: [] };
      }
      const topicName = item.topic || item.name || item.title || "Untitled topic";
      const subs =
        item.sub_topics || item.subtopics || item.subTopics || item.sub_topic || [];
      return {
        topic: topicName,
        subTopics: Array.isArray(subs) ? subs : [subs].filter(Boolean),
      };
    });
  }

  // Shape: { "Topic A": ["sub1", "sub2"], "Topic B": [...] }
  if (typeof raw === "object") {
    return Object.entries(raw).map(([topic, subs]) => ({
      topic,
      subTopics: Array.isArray(subs) ? subs : [subs].filter(Boolean),
    }));
  }

  return [];
}

// ---------- Rendering ----------
function letterFor(index) {
  return String.fromCharCode(65 + (index % 26));
}

function renderTopics(topics) {
  topicsContainer.innerHTML = "";

  if (!topics.length) {
    emptyState.classList.remove("hidden");
    results.classList.add("hidden");
    return;
  }

  emptyState.classList.add("hidden");
  results.classList.remove("hidden");

  topics.forEach((topicObj, idx) => {
    const block = document.createElement("div");
    block.className = "topic-block";

    const tab = document.createElement("div");
    tab.className = "topic-tab";
    tab.innerHTML = `<span class="tab-letter">${letterFor(idx)}</span> ${escapeHtml(topicObj.topic)}`;
    block.appendChild(tab);

    const grid = document.createElement("div");
    grid.className = "subtopic-grid";

    if (!topicObj.subTopics.length) {
      const note = document.createElement("p");
      note.style.color = "var(--ink-soft)";
      note.style.fontStyle = "italic";
      note.textContent = "No subtopics listed.";
      grid.appendChild(note);
    }

    topicObj.subTopics.forEach((sub) => {
      grid.appendChild(buildSubtopicCard(topicObj.topic, sub));
    });

    block.appendChild(grid);
    topicsContainer.appendChild(block);
  });
}

function buildSubtopicCard(topic, subTopic) {
  const card = document.createElement("div");
  card.className = "subtopic-card";
  card.tabIndex = 0;

  card.innerHTML = `
    <span class="subtopic-label">Subtopic</span>
    <p class="subtopic-name">${escapeHtml(subTopic)}</p>
    <div class="card-actions">
      <button type="button" class="btn-videos">Get videos</button>
      <button type="button" class="btn-notes">Get notes</button>
    </div>
  `;

  card.querySelector(".btn-videos").addEventListener("click", (e) => {
    e.stopPropagation();
    fetchVideos(topic, subTopic);
  });

  card.querySelector(".btn-notes").addEventListener("click", (e) => {
    e.stopPropagation();
    fetchNotes(topic, subTopic);
  });

  return card;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = String(str);
  return div.innerHTML;
}

// ---------- API calls ----------
async function postJSON(path, body) {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const errBody = await res.json();
      detail = errBody.detail || detail;
    } catch (_) {}
    throw new Error(detail);
  }
  return res.json();
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const mainTopic = input.value.trim();
  if (!mainTopic) return;

  currentMainTopic = mainTopic;
  setLoadingSubmit(true);
  setStatus(`Mapping out "${mainTopic}"…`);
  results.classList.add("hidden");
  emptyState.classList.add("hidden");

  try {
    const data = await postJSON("/main", {
      main_topic: mainTopic,
      topic: "",
      sub_topic: "",
    });
    const topics = normalizeTopics(data);
    renderTopics(topics);
    setStatus("");
    await loadHistory();
  } catch (err) {
    setStatus(`Couldn't chart that topic: ${err.message}`, true);
  } finally {
    setLoadingSubmit(false);
  }
});

async function fetchVideos(topic, subTopic) {
  openModal("Videos", `<p class="modal-loading"><span class="spinner"></span> Finding videos for “${escapeHtml(subTopic)}”…</p>`);
  try {
    const data = await postJSON("/videos", {
      main_topic: currentMainTopic,
      topic,
      sub_topic: subTopic,
    });
    renderVideos(subTopic, data);
  } catch (err) {
    modalContent.innerHTML = `<p class="modal-error">Couldn't load videos: ${escapeHtml(err.message)}</p>`;
  }
}

async function fetchNotes(topic, subTopic) {
  openModal("Notes", `<p class="modal-loading"><span class="spinner"></span> Generating notes for “${escapeHtml(subTopic)}”…</p>`);
  try {
    const data = await postJSON("/notes", {
      main_topic: currentMainTopic,
      topic,
      sub_topic: subTopic,
    });
    renderNotes(subTopic, data);
  } catch (err) {
    modalContent.innerHTML = `<p class="modal-error">Couldn't generate notes: ${escapeHtml(err.message)}</p>`;
  }
}

// ---------- Modal rendering ----------
function openModal(kind, initialHtml) {
  modalHeader.textContent = kind;
  modalContent.innerHTML = initialHtml;
  modalOverlay.classList.remove("hidden");
}

function closeModal() {
  modalOverlay.classList.add("hidden");
  modalContent.innerHTML = "";
}

modalClose.addEventListener("click", closeModal);
modalOverlay.addEventListener("click", (e) => {
  if (e.target === modalOverlay) closeModal();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeModal();
});

// videos response renderer
function renderVideos(subTopic, data) {
  const list = Array.isArray(data) ? data : data.videos || [];

  if (!list.length) {
    modalContent.innerHTML = `<h2>${escapeHtml(subTopic)}</h2><p>No videos found.</p>`;
    return;
  }

  const items = list
    .map((v) => {
      if (typeof v === "string") {
        return `
          <div class="video-item">
            <div class="video-meta">
              <a href="${escapeHtml(v)}" target="_blank" rel="noopener">${escapeHtml(v)}</a>
            </div>
          </div>`;
      }
      const title = v.title || v.name || "Untitled video";
      const url = v.url || v.link || "#";
      const thumb = v.thumbnail || v.thumb || "";
      const channel = v.channel || v.author || "";
      const reason = v.reason ? `<p class="video-reason"><em>${escapeHtml(v.reason)}</em></p>` : "";
      return `
        <div class="video-item">
          ${thumb ? `<img src="${escapeHtml(thumb)}" alt="" loading="lazy" />` : ""}
          <div class="video-meta">
            <a href="${escapeHtml(url)}" target="_blank" rel="noopener">${escapeHtml(title)}</a>
            ${channel ? `<p>${escapeHtml(channel)}</p>` : ""}
            ${reason}
          </div>
        </div>`;
    })
    .join("");

  modalContent.innerHTML = `<h2>${escapeHtml(subTopic)}</h2>${items}`;
}

// notes response renderer
function renderNotes(subTopic, data) {
  let path = null;
  let text = null;

  if (typeof data === "string") {
    if (data.length < 300 && /[\\/]/.test(data)) {
      path = data;
    } else {
      text = data;
    }
  } else if (data && typeof data === "object") {
    path = data.notes_path || data.path || null;
    text = data.notes || data.content || data.text || null;
  }

  let html = `<h2>${escapeHtml(subTopic)}</h2>`;
  if (text) {
    html += `<div class="notes-body">${escapeHtml(text)}</div>`;
  }
  if (path) {
    html += `<p style="margin-top:${text ? "1rem" : "0"}">Saved to:</p><div class="notes-path">${escapeHtml(path)}</div>`;
  }
  if (!text && !path) {
    html += `<div class="notes-path">${escapeHtml(JSON.stringify(data, null, 2))}</div>`;
  }

  modalContent.innerHTML = html;
}

// Initialize history on load
document.addEventListener("DOMContentLoaded", () => {
  loadHistory();
});