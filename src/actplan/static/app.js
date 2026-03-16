/* Activity Planner — Client-side JS */

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

// --- State management ---
let selectedFile = null;
let jobId = null;
let startTime = null;
let timerInterval = null;
let autoScroll = true;
let generatedPresentations = [];

// --- Persist past-weeks notes in localStorage ---
const pastWeeksEl = $("#past-weeks");
const saved = localStorage.getItem("actplan_past_weeks");
if (saved) pastWeeksEl.value = saved;
pastWeeksEl.addEventListener("input", () => {
  localStorage.setItem("actplan_past_weeks", pastWeeksEl.value);
});

// --- Upload screen ---
const dropZone = $("#drop-zone");
const fileInput = $("#file-input");
const goBtn = $("#go-btn");
const fileNameEl = $("#file-name");

dropZone.addEventListener("click", () => fileInput.click());
dropZone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropZone.classList.add("dragover");
});
dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragover"));
dropZone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropZone.classList.remove("dragover");
  const file = e.dataTransfer.files[0];
  if (file && isAllowed(file.name)) setFile(file);
});
fileInput.addEventListener("change", () => {
  if (fileInput.files[0]) setFile(fileInput.files[0]);
});

function setFile(file) {
  selectedFile = file;
  dropZone.classList.add("has-file");
  dropZone.querySelector(".drop-icon").textContent = "✅";
  dropZone.querySelector(".drop-text").textContent = file.name;
  dropZone.querySelector(".drop-hint").textContent = `${(file.size / 1024 / 1024).toFixed(1)} MB`;
  goBtn.disabled = false;
}

goBtn.addEventListener("click", startPipeline);

async function startPipeline() {
  if (!selectedFile) return;
  goBtn.disabled = true;
  goBtn.textContent = "Uploading...";

  const formData = new FormData();
  formData.append("file", selectedFile);
  formData.append("past_weeks", pastWeeksEl.value);
  formData.append("priority_dimension",
    document.querySelector('input[name="priority"]:checked')?.value || "balanced"
  );

  try {
    const resp = await fetch("/upload", { method: "POST", body: formData });
    const data = await resp.json();
    if (data.error) {
      alert(data.error);
      goBtn.disabled = false;
      goBtn.textContent = "Generate Run Sheet";
      return;
    }
    jobId = data.job_id;
    switchScreen("debate");
    startTimer();
    connectSSE();
  } catch (err) {
    alert("Upload failed: " + err.message);
    goBtn.disabled = false;
    goBtn.textContent = "Generate Run Sheet";
  }
}

// --- Screen transitions ---
function switchScreen(name) {
  $$(".screen").forEach((s) => s.classList.remove("active"));
  $(`#${name}-screen`).classList.add("active");
}

// --- Timer ---
function startTimer() {
  startTime = Date.now();
  timerInterval = setInterval(updateTimer, 1000);
}

function updateTimer() {
  const elapsed = Math.floor((Date.now() - startTime) / 1000);
  const min = Math.floor(elapsed / 60);
  const sec = elapsed % 60;
  $("#timer").textContent = `${min}:${sec.toString().padStart(2, "0")}`;
}

function elapsedStr() {
  if (!startTime) return "";
  const elapsed = Math.floor((Date.now() - startTime) / 1000);
  const min = Math.floor(elapsed / 60);
  const sec = elapsed % 60;
  return `${min}:${sec.toString().padStart(2, "0")}`;
}

// --- SSE ---
function connectSSE() {
  const feed = $("#debate-feed");
  const source = new EventSource(`/stream/${jobId}`);

  // Track user scroll
  feed.addEventListener("scroll", () => {
    const atBottom = feed.scrollHeight - feed.scrollTop - feed.clientHeight < 80;
    autoScroll = atBottom;
  });

  function scrollToBottom() {
    if (autoScroll) {
      requestAnimationFrame(() => {
        feed.scrollTop = feed.scrollHeight;
      });
    }
  }

  source.addEventListener("phase_start", (e) => {
    const d = JSON.parse(e.data);
    setPhase(d.phase, d.name);
    feed.insertAdjacentHTML("beforeend", `
      <div class="phase-card">
        <div class="phase-num">Phase ${d.phase} of 7</div>
        <div class="phase-name">${esc(d.name)}</div>
        <div class="phase-desc">${esc(d.description)}</div>
      </div>
    `);
    scrollToBottom();
  });

  source.addEventListener("analysis_complete", (e) => {
    const d = JSON.parse(e.data);
    feed.insertAdjacentHTML("beforeend", `
      <div class="event-card" style="--agent-color:#2563eb" data-color>
        <div class="card-header">
          <span class="card-icon">🔍</span>
          <span class="card-agent">Content Analysis Complete</span>
          <span class="card-time">${elapsedStr()}</span>
        </div>
        <div class="card-body">
          <p style="font-weight:700;margin-bottom:0.5rem">${esc(d.title)}</p>
          <p style="font-size:0.88rem;color:#4b5563;margin-bottom:0.5rem">${esc(d.core_themes.join(" • "))}</p>
          <p style="font-size:0.85rem"><strong>${d.num_concepts} key concepts:</strong> ${esc(d.concepts.join(", "))}</p>
          ${d.do_not_replicate && d.do_not_replicate.length ? `<p style="font-size:0.82rem;margin-top:0.4rem;color:#991b1b"><strong>Do not replicate (${d.do_not_replicate.length}):</strong> ${d.do_not_replicate.map(e => esc(e.example)).join("; ")}</p>` : ""}
          ${d.provocations.length ? `<p style="font-size:0.85rem;margin-top:0.4rem;color:#6b7280"><em>"${esc(d.provocations[0])}"</em></p>` : ""}
        </div>
      </div>
    `);
    scrollToBottom();
  });

  source.addEventListener("agent_start", (e) => {
    const d = JSON.parse(e.data);
    // We don't render a card for agent_start, just update sidebar
  });

  source.addEventListener("agent_proposal", (e) => {
    const d = JSON.parse(e.data);
    const proposalsHtml = d.proposals.map((p) => `
      <div class="proposal">
        <div class="proposal-title">${esc(p.title)}</div>
        <div class="proposal-brief">${esc(p.brief)}</div>
        <div class="proposal-tags">
          ${p.cross_table ? '<span class="tag tag-cross">Cross-table</span>' : ""}
          <span class="tag tag-energy-${p.energy}">${esc(p.energy)} energy</span>
          <span class="tag">${esc(p.cognitive_mode)}</span>
        </div>
      </div>
    `).join("");

    feed.insertAdjacentHTML("beforeend", `
      <div class="event-card" style="--agent-color:${d.color}" data-color>
        <div class="card-header">
          <span class="card-icon">${d.icon}</span>
          <span class="card-agent">${esc(d.agent)}</span>
          <span class="card-time">${elapsedStr()}</span>
        </div>
        <div class="card-body">${proposalsHtml}</div>
      </div>
    `);
    scrollToBottom();
  });

  source.addEventListener("agent_critique", (e) => {
    const d = JSON.parse(e.data);

    // Build ratings bars
    const ratingsHtml = Object.entries(d.ratings)
      .sort((a, b) => b[1] - a[1])
      .map(([title, score]) => {
        const cls = score >= 7 ? "high" : score >= 5 ? "mid" : "low";
        const harsh = score <= 3;
        return `
          <div class="rating-row">
            <span class="rating-title" title="${esc(title)}">${esc(title)}</span>
            <div class="rating-bar-bg">
              <div class="rating-bar-fill ${cls}${harsh ? " harsh" : ""}" style="width:${score * 10}%"></div>
            </div>
            <span class="rating-number ${cls}">${score}</span>
          </div>
        `;
      }).join("");

    // Build concerns
    const concernsHtml = (d.key_concerns || []).map((c) => {
      const badge = c.severity === "serious" ? "🔴" : c.severity === "moderate" ? "🟡" : "🟢";
      return `
        <li class="concern-item">
          <span class="severity-badge">${badge}</span>
          <span>${esc(c.text)}${c.target ? ` <em style="color:#9ca3af">(${esc(c.target)})</em>` : ""}</span>
        </li>
      `;
    }).join("");

    // Check for harsh ratings
    const harshRatings = Object.entries(d.ratings).filter(([, s]) => s <= 3);
    const harshHtml = harshRatings.map(([title, score]) => {
      const concerns = (d.key_concerns || []).filter((c) => c.target === title && c.severity === "serious");
      if (concerns.length === 0) return "";
      return `
        <div class="harsh-callout">
          <strong>${esc(d.agent)} gives "${esc(title)}" a ${score}/10:</strong> ${esc(concerns[0].text)}
        </div>
      `;
    }).join("");

    feed.insertAdjacentHTML("beforeend", `
      <div class="event-card" style="--agent-color:${d.color}" data-color>
        <div class="card-header">
          <span class="card-icon">${d.icon}</span>
          <span class="card-agent">${esc(d.agent)}</span>
          <span class="card-time">${elapsedStr()}</span>
        </div>
        <div class="card-body">
          <div class="critique-ratings">${ratingsHtml}</div>
          <div class="top-pick">🏆 My pick: ${esc(d.top_pick)}</div>
          ${concernsHtml ? `<ul class="concern-list">${concernsHtml}</ul>` : ""}
          ${harshHtml}
        </div>
      </div>
    `);
    scrollToBottom();
  });

  source.addEventListener("scoreboard_update", (e) => {
    const d = JSON.parse(e.data);
    const sb = $("#scoreboard");
    sb.hidden = false;
    const entries = $("#scoreboard-entries");
    entries.innerHTML = d.rankings.map((r) => {
      const cls = r.leader ? "leader" : r.mean_rating < 5.0 ? "eliminated" : "";
      const barColor = r.mean_rating >= 7 ? "#059669" : r.mean_rating >= 5 ? "#d97706" : "#dc2626";
      const pct = r.mean_rating * 10;
      return `
        <div class="score-entry ${cls}">
          <span class="score-value">${r.mean_rating}</span>
          <div class="score-bar">
            <div class="score-bar-fill" style="width:${pct}%;background:${barColor}"></div>
          </div>
          <span>${esc(r.title)}</span>
          <span style="font-size:0.7rem;color:#6b7280">(${r.num_critics})</span>
        </div>
      `;
    }).join("");
  });

  source.addEventListener("agent_revision", (e) => {
    const d = JSON.parse(e.data);
    const changesHtml = (d.changes || []).map((c) =>
      `<li class="change-item">${esc(c)}</li>`
    ).join("");

    const titleChanged = d.original_title !== d.revised_title;
    feed.insertAdjacentHTML("beforeend", `
      <div class="event-card" style="--agent-color:#059669" data-color>
        <div class="card-header">
          <span class="card-icon">🔄</span>
          <span class="card-agent">Revision${titleChanged ? `: ${esc(d.original_title)} → ${esc(d.revised_title)}` : `: ${esc(d.revised_title)}`}</span>
          <span class="card-time">${elapsedStr()}</span>
        </div>
        <div class="card-body">
          <ul class="change-list">${changesHtml}</ul>
        </div>
      </div>
    `);
    scrollToBottom();
  });

  source.addEventListener("selection", (e) => {
    const d = JSON.parse(e.data);
    feed.insertAdjacentHTML("beforeend", `
      <div class="event-card selection-card">
        <div class="card-header">
          <span class="card-icon">🎯</span>
          <span class="card-agent">Final Selection</span>
          <span class="card-time">${elapsedStr()}</span>
        </div>
        <div class="card-body">
          <div class="selected-pair">
            <div class="selected-activity">
              <div class="num">Activity 1</div>
              <div class="title">${esc(d.activity_1)}</div>
            </div>
            <div class="selected-activity">
              <div class="num">Activity 2</div>
              <div class="title">${esc(d.activity_2)}</div>
            </div>
          </div>
          <p style="font-size:0.88rem">${esc(d.rationale)}</p>
        </div>
      </div>
    `);
    scrollToBottom();
  });

  source.addEventListener("runsheet_ready", (e) => {
    // Run sheet is ready — presentations may still be generating
  });

  source.addEventListener("presentation_ready", (e) => {
    const d = JSON.parse(e.data);
    generatedPresentations.push(d);
    const stageInfo = d.num_stages > 1 ? ` (${d.num_stages} stages)` : "";
    feed.insertAdjacentHTML("beforeend", `
      <div class="event-card" style="--agent-color:#6366f1" data-color>
        <div class="card-header">
          <span class="card-icon">📺</span>
          <span class="card-agent">Presentation: ${esc(d.activity_title)}</span>
          <span class="card-time">${elapsedStr()}</span>
        </div>
        <div class="card-body">
          <p style="font-size:0.88rem">Screen page generated${stageInfo}</p>
          ${d.stage_labels ? `<p style="font-size:0.82rem;color:#6b7280">Stages: ${d.stage_labels.map(l => esc(l)).join(" → ")}</p>` : ""}
        </div>
      </div>
    `);
    scrollToBottom();
  });

  source.addEventListener("presentation_skipped", (e) => {
    const d = JSON.parse(e.data);
    feed.insertAdjacentHTML("beforeend", `
      <div class="event-card" style="--agent-color:#9ca3af" data-color>
        <div class="card-header">
          <span class="card-icon">📺</span>
          <span class="card-agent">${esc(d.activity_title)}</span>
          <span class="card-time">${elapsedStr()}</span>
        </div>
        <div class="card-body">
          <p style="font-size:0.85rem;color:#6b7280">No screen page needed — activity runs on conversation and movement</p>
        </div>
      </div>
    `);
    scrollToBottom();
  });

  source.addEventListener("done", (e) => {
    const d = JSON.parse(e.data);
    source.close();
    clearInterval(timerInterval);

    // Transition to result
    setTimeout(() => {
      switchScreen("result");
      $("#runsheet-frame").src = `/runsheet/${jobId}`;

      if (generatedPresentations.length > 0) {
        // Show presentation buttons
        const presActions = $("#presentation-actions");
        presActions.hidden = false;
        const presButtons = $("#pres-buttons");
        presButtons.innerHTML = generatedPresentations.map(p => `
          <a class="btn btn-secondary" href="/presentation/${jobId}/${p.activity_num}" target="_blank">
            Preview: ${esc(p.activity_title)}
          </a>
        `).join("");

        // Main download becomes ZIP with all files
        $("#download-btn").href = `/download/all/${jobId}`;
        $("#download-btn").textContent = "Download All (ZIP)";
      } else {
        $("#download-btn").href = `/download/${jobId}`;
      }
    }, 1500);
  });

  source.addEventListener("error", (e) => {
    try {
      const d = JSON.parse(e.data);
      feed.insertAdjacentHTML("beforeend", `
        <div class="event-card" style="--agent-color:#dc2626" data-color>
          <div class="card-header">
            <span class="card-icon">❌</span>
            <span class="card-agent">Error</span>
          </div>
          <div class="card-body">
            <p style="color:#dc2626">${esc(d.error || "Unknown error")}</p>
          </div>
        </div>
      `);
    } catch {
      // SSE connection error — browser will retry
    }
  });

  source.addEventListener("heartbeat", () => {
    // Keep-alive, nothing to render
  });
}

// --- Phase sidebar ---
function setPhase(num, name) {
  $("#phase-label").textContent = `Phase ${num} of 7: ${name}`;
  $$(".phase-step").forEach((el) => {
    const p = parseInt(el.dataset.phase);
    el.classList.remove("active", "complete");
    if (p < num) el.classList.add("complete");
    else if (p === num) el.classList.add("active");
  });
}

// --- Result screen ---
$("#print-btn")?.addEventListener("click", () => {
  const frame = $("#runsheet-frame");
  frame.contentWindow.print();
});

$("#restart-btn")?.addEventListener("click", () => {
  location.reload();
});

// --- Util ---
const ALLOWED_EXT = [".pdf", ".txt", ".md", ".markdown", ".text"];
function isAllowed(name) {
  const ext = "." + name.split(".").pop().toLowerCase();
  return ALLOWED_EXT.includes(ext);
}

function esc(str) {
  if (!str) return "";
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}
