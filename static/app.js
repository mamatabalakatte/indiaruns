// State management
let currentState = {
    currentPage: 1,
    limit: 20,
    search: "",
    honeypotFilter: "all",
    stats: null,
    rankingResults: []
};

// Charts instances
let charts = {
    experience: null,
    notice: null,
    modes: null
};

// Initialize app
document.addEventListener("DOMContentLoaded", () => {
    lucide.createIcons();
    initTabs();
    initSliders();
    initExplorer();
    initModal();
    
    // Fetch stats and initial candidates
    fetchStats();
    fetchCandidates();
    
    // Bind rank and export buttons
    document.getElementById("btn-run-ranking").addEventListener("click", runRanking);
    document.getElementById("btn-export-csv").addEventListener("click", exportCSV);
});

// Tab navigation
function initTabs() {
    const tabs = document.querySelectorAll(".tab-btn");
    tabs.forEach(tab => {
        tab.addEventListener("click", () => {
            tabs.forEach(t => t.classList.remove("active"));
            tab.classList.add("active");
            
            const target = tab.getAttribute("data-tab");
            document.querySelectorAll(".tab-content").forEach(tc => tc.classList.remove("active"));
            document.getElementById(target).classList.add("active");
        });
    });
}

// Weight Sliders UI
function initSliders() {
    const sliders = ["role", "skills", "experience", "company-type", "behavior"];
    sliders.forEach(s => {
        const input = document.getElementById(`w-${s}`);
        const display = document.getElementById(`val-${s}`);
        input.addEventListener("input", () => {
            display.innerText = `${input.value}%`;
            updateTotalWeightMsg();
        });
    });
}

function updateTotalWeightMsg() {
    const sum = getWeightsSum();
    const msg = document.getElementById("weight-total-msg");
    if (sum !== 100) {
        msg.innerText = `Weights sum to ${sum}%. System will auto-normalize to 100% internally.`;
        msg.style.color = "var(--warning)";
    } else {
        msg.innerText = "Weights sum to 100%. Perfectly balanced.";
        msg.style.color = "var(--text-secondary)";
    }
}

function getWeightsSum() {
    return ["role", "skills", "experience", "company-type", "behavior"]
        .reduce((acc, s) => acc + parseInt(document.getElementById(`w-${s}`).value), 0);
}

// Fetch general stats
async function fetchStats() {
    try {
        const response = await fetch("/api/stats");
        const stats = await response.json();
        currentState.stats = stats;
        
        // Update header bubbles
        document.getElementById("hdr-total-candidates").innerText = stats.total_pool_size.toLocaleString();
        document.getElementById("hdr-honeypots").innerText = `${stats.honeypot_count} (${((stats.honeypot_count / stats.total_pool_size) * 100).toFixed(2)}%)`;
        
        // Update analytics panel metrics
        document.getElementById("stat-total").innerText = stats.total_pool_size.toLocaleString();
        document.getElementById("stat-honeypots").innerText = stats.honeypot_count.toLocaleString();
        document.getElementById("stat-clean").innerText = stats.clean_count.toLocaleString();
        document.getElementById("stat-hp-rate").innerText = `${((stats.honeypot_count / stats.total_pool_size) * 100).toFixed(2)}%`;
        
        // Render charts
        renderCharts(stats);
    } catch (e) {
        console.error("Failed to fetch stats", e);
    }
}

// Render Charts using Chart.js
function renderCharts(stats) {
    // Experience Chart
    const ctxExp = document.getElementById("chart-experience").getContext("2d");
    if (charts.experience) charts.experience.destroy();
    charts.experience = new Chart(ctxExp, {
        type: "bar",
        data: {
            labels: Object.keys(stats.experience_stats),
            datasets: [{
                label: "Candidates",
                data: Object.values(stats.experience_stats),
                backgroundColor: "rgba(139, 92, 246, 0.4)",
                borderColor: "rgba(139, 92, 246, 1)",
                borderWidth: 1.5,
                borderRadius: 4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                y: { grid: { color: "rgba(255, 255, 255, 0.05)" }, ticks: { color: "#9CA3AF" } },
                x: { grid: { display: false }, ticks: { color: "#9CA3AF" } }
            }
        }
    });

    // Notice Period Chart
    const ctxNotice = document.getElementById("chart-notice").getContext("2d");
    if (charts.notice) charts.notice.destroy();
    charts.notice = new Chart(ctxNotice, {
        type: "doughnut",
        data: {
            labels: Object.keys(stats.notice_period_stats),
            datasets: [{
                data: Object.values(stats.notice_period_stats),
                backgroundColor: [
                    "rgba(16, 185, 129, 0.5)",
                    "rgba(245, 158, 11, 0.5)",
                    "rgba(239, 68, 68, 0.5)"
                ],
                borderColor: [
                    "rgba(16, 185, 129, 1)",
                    "rgba(245, 158, 11, 1)",
                    "rgba(239, 68, 68, 1)"
                ],
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: "right", ticks: { color: "#9CA3AF" } }
            }
        }
    });

    // Modes Chart
    const ctxModes = document.getElementById("chart-modes").getContext("2d");
    if (charts.modes) charts.modes.destroy();
    charts.modes = new Chart(ctxModes, {
        type: "polarArea",
        data: {
            labels: Object.keys(stats.work_mode_stats),
            datasets: [{
                data: Object.values(stats.work_mode_stats),
                backgroundColor: [
                    "rgba(139, 92, 246, 0.3)",
                    "rgba(99, 102, 241, 0.3)",
                    "rgba(212, 175, 55, 0.3)",
                    "rgba(16, 185, 129, 0.3)"
                ],
                borderColor: [
                    "rgba(139, 92, 246, 1)",
                    "rgba(99, 102, 241, 1)",
                    "rgba(212, 175, 55, 1)",
                    "rgba(16, 185, 129, 1)"
                ],
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: "right", ticks: { color: "#9CA3AF" } }
            },
            scales: {
                r: { grid: { color: "rgba(255, 255, 255, 0.05)" }, angleLines: { color: "rgba(255, 255, 255, 0.05)" } }
            }
        }
    });
}

// Candidate Explorer search and pagination
function initExplorer() {
    const searchInput = document.getElementById("explorer-search");
    const honeypotSelect = document.getElementById("explorer-honeypot");
    
    // Debounce search
    let timeout = null;
    searchInput.addEventListener("input", () => {
        clearTimeout(timeout);
        timeout = setTimeout(() => {
            currentState.search = searchInput.value;
            currentState.currentPage = 1;
            fetchCandidates();
        }, 300);
    });

    honeypotSelect.addEventListener("change", () => {
        currentState.honeypotFilter = honeypotSelect.value;
        currentState.currentPage = 1;
        fetchCandidates();
    });

    document.getElementById("btn-prev-page").addEventListener("click", () => {
        if (currentState.currentPage > 1) {
            currentState.currentPage--;
            fetchCandidates();
        }
    });

    document.getElementById("btn-next-page").addEventListener("click", () => {
        currentState.currentPage++;
        fetchCandidates();
    });
}

async function fetchCandidates() {
    try {
        const url = `/api/candidates?page=${currentState.currentPage}&limit=${currentState.limit}&search=${encodeURIComponent(currentState.search)}&honeypot_filter=${currentState.honeypotFilter}`;
        const response = await fetch(url);
        const data = await response.json();
        
        const tbody = document.getElementById("explorer-table-body");
        tbody.innerHTML = "";
        
        if (data.candidates.length === 0) {
            tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; padding: 40px; color: var(--text-muted);">No candidates match the filter parameters.</td></tr>`;
            document.getElementById("pag-info").innerText = "Showing 0-0 of 0";
            return;
        }

        data.candidates.forEach(c => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td class="td-id">${c.candidate_id}</td>
                <td class="td-name">${c.name}</td>
                <td>
                    <div class="td-headline">${c.headline}</div>
                    <div style="font-size:0.75rem; color:var(--text-muted); margin-top:2px;">
                        ${c.skills.map(s => `<span style="background:rgba(255,255,255,0.03); padding:2px 6px; border-radius:4px; margin-right:4px;">${s}</span>`).join("")}
                    </div>
                </td>
                <td>${c.location}, ${c.country}</td>
                <td>${c.years_of_experience.toFixed(1)}y</td>
                <td>
                    ${c.is_honeypot 
                        ? `<span class="badge hp-flag" title="${c.honeypot_reason}">TRAP FLAG</span>` 
                        : `<span class="badge clean-flag">Verified Clean</span>`
                    }
                </td>
                <td>
                    <button class="btn-icon btn-inspect" data-id="${c.candidate_id}"><i data-lucide="eye"></i></button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        // Setup click handler for inspect buttons
        tbody.querySelectorAll(".btn-inspect").forEach(btn => {
            btn.addEventListener("click", () => {
                const cid = btn.getAttribute("data-id");
                showCandidateDetails(cid);
            });
        });

        // Update pagination UI
        const start = (data.page - 1) * data.limit + 1;
        const end = Math.min(start + data.candidates.length - 1, data.total);
        document.getElementById("pag-info").innerText = `Showing ${start}-${end} of ${data.total}`;
        document.getElementById("current-page").innerText = data.page;
        
        document.getElementById("btn-prev-page").disabled = (data.page === 1);
        // If we reached the end
        document.getElementById("btn-next-page").disabled = (end >= data.total);

        lucide.createIcons();
    } catch (e) {
        console.error("Failed to fetch candidates list", e);
    }
}

// Run custom ranker
async function runRanking() {
    const btn = document.getElementById("btn-run-ranking");
    btn.innerHTML = `<i data-lucide="loader" class="anim-spin"></i> Processing...`;
    lucide.createIcons();

    // Get current weights
    const weights = {
        role: parseInt(document.getElementById("w-role").value),
        skills: parseInt(document.getElementById("w-skills").value),
        experience: parseInt(document.getElementById("w-experience").value),
        company_type: parseInt(document.getElementById("w-company-type").value),
        behavior: parseInt(document.getElementById("w-behavior").value)
    };

    try {
        const response = await fetch("/api/rank", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(weights)
        });
        const data = await response.json();
        
        if (data.success) {
            currentState.rankingResults = data.top_100;
            renderLeaderboard(data.top_100);
            
            // Switch tab to Leaderboard
            document.querySelector("[data-tab='tab-leaderboard']").click();
            
            // Set timestamp
            const now = new Date();
            document.getElementById("ranking-timestamp").innerText = `Sorted by custom weights at ${now.toLocaleTimeString()}`;
        }
    } catch (e) {
        console.error("Ranking pipeline error", e);
        alert("Ranking failed. See backend logs.");
    } finally {
        btn.innerHTML = `<i data-lucide="play"></i> Run Ranker Pipeline`;
        lucide.createIcons();
    }
}

// Render Top 100 cards
function renderLeaderboard(top100) {
    const container = document.getElementById("leaderboard-list");
    container.innerHTML = "";
    
    if (top100.length === 0) {
        container.innerHTML = `<div class="empty-state"><h3>No Results</h3></div>`;
        return;
    }

    top100.forEach((r, idx) => {
        const rankClass = idx === 0 ? "rank-1" : idx === 1 ? "rank-2" : idx === 2 ? "rank-3" : "";
        const card = document.createElement("div");
        card.className = `candidate-card ${rankClass}`;
        card.innerHTML = `
            <div class="rank-badge-box">
                <div class="rank-badge">${r.rank}</div>
            </div>
            <div class="card-info">
                <h3>${r.name} <span style="font-size:0.75rem; font-weight:normal; color:var(--text-muted);">${r.candidate_id}</span></h3>
                <div class="subtitle">${r.current_title} @ ${r.current_company}</div>
                <div class="reasoning">"${r.reasoning}"</div>
            </div>
            <div class="scores-breakdown">
                <div class="score-mini"><span>Role</span><span>${r.role_score}%</span></div>
                <div class="score-mini"><span>Skills</span><span>${r.skills_score}%</span></div>
                <div class="score-mini"><span>Engage</span><span>${r.behavior_score}%</span></div>
            </div>
            <div class="score-main">
                <div class="score-num">${r.score}</div>
                <div class="score-lbl">score</div>
            </div>
        `;
        card.addEventListener("click", () => {
            showCandidateDetails(r.candidate_id, r.rank);
        });
        container.appendChild(card);
    });
}

// Export CSV & run validator
async function exportCSV() {
    const idInput = document.getElementById("participant-id");
    const valBox = document.getElementById("validation-box");
    const valTitle = document.getElementById("validation-title");
    const valMsg = document.getElementById("validation-msg");
    const valIcon = document.getElementById("validation-icon");
    const btn = document.getElementById("btn-export-csv");

    const pId = idInput.value.trim();
    if (!pId) {
        alert("Please enter a valid Participant/Team ID!");
        return;
    }

    btn.innerHTML = `<i data-lucide="loader" class="anim-spin"></i> Exporting...`;
    lucide.createIcons();

    try {
        const response = await fetch("/api/export", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ participant_id: pId })
        });
        const data = await response.json();
        
        valBox.classList.remove("hidden");
        
        if (data.success) {
            valBox.className = "validation-status success";
            valTitle.innerText = "Format Validated!";
            valMsg.innerHTML = `${data.message}<br>File saved: <strong>${data.filename}</strong>`;
            valIcon.setAttribute("data-lucide", "check-circle");
        } else {
            valBox.className = "validation-status failed";
            valTitle.innerText = "Validation Failed!";
            const errorList = data.errors.map(e => `<li>${e}</li>`).join("");
            valMsg.innerHTML = `${data.message}<br><ul style="padding-left:16px; margin-top:6px;">${errorList}</ul>`;
            valIcon.setAttribute("data-lucide", "alert-triangle");
        }
        
        lucide.createIcons();
    } catch (e) {
        console.error("Export error", e);
        alert("Export failed.");
    } finally {
        btn.innerHTML = `<i data-lucide="download"></i> Export Ranked CSV`;
        lucide.createIcons();
    }
}

// Candidate Profile Detail Modal
function initModal() {
    const modal = document.getElementById("candidate-modal");
    const closeBtn = document.getElementById("modal-close-btn");
    
    closeBtn.addEventListener("click", () => {
        modal.classList.add("hidden");
    });
    
    modal.addEventListener("click", (e) => {
        if (e.target === modal) {
            modal.classList.add("hidden");
        }
    });
}

async function showCandidateDetails(cid, rank = null) {
    try {
        const response = await fetch(`/api/candidates/${cid}`);
        const c = await response.json();
        
        // Show rank badge
        const rBadge = document.getElementById("modal-rank");
        if (rank) {
            rBadge.innerText = `#${rank}`;
            rBadge.style.display = "flex";
        } else {
            rBadge.style.display = "none";
        }

        // Title and header details
        document.getElementById("modal-name").innerText = c.profile.anonymized_name;
        document.getElementById("modal-headline").innerText = c.profile.headline;
        document.getElementById("modal-summary").innerText = c.profile.summary;

        // Populate career timeline
        const timeline = document.getElementById("modal-timeline");
        timeline.innerHTML = "";
        
        c.career_history.forEach(j => {
            const item = document.createElement("div");
            item.className = "timeline-item";
            item.innerHTML = `
                <div class="timeline-header">
                    <span class="timeline-title">${j.title}</span>
                    <span class="timeline-company">${j.company} (${j.company_size} • ${j.industry})</span>
                </div>
                <div style="font-size:0.75rem; color:var(--text-muted); margin-bottom:4px;">
                    ${j.start_date} to ${j.end_date || "Current"} (${j.duration_months} months)
                </div>
                <p class="timeline-desc">${j.description}</p>
            `;
            timeline.appendChild(item);
        });

        // Skills cloud tags
        const skillsContainer = document.getElementById("modal-skills");
        skillsContainer.innerHTML = "";
        c.skills.forEach(s => {
            const span = document.createElement("span");
            span.className = `skill-tag ${s.proficiency}`;
            span.innerHTML = `${s.name} <span class="dur">${s.duration_months}m</span>`;
            skillsContainer.appendChild(span);
        });

        // Populate Redrob Behavioral signals
        const sig = c.redrob_signals;
        document.getElementById("modal-sig-response").innerText = `${(sig.recruiter_response_rate * 100).toFixed(0)}%`;
        document.getElementById("modal-sig-notice").innerText = `${sig.notice_period_days} days`;
        document.getElementById("modal-sig-active").innerText = sig.last_active_date;
        document.getElementById("modal-sig-github").innerText = sig.github_activity_score === -1 ? "N/A" : `${sig.github_activity_score}/100`;
        document.getElementById("modal-sig-salary").innerText = `${sig.expected_salary_range_inr_lpa.min}-${sig.expected_salary_range_inr_lpa.max} LPA`;
        document.getElementById("modal-sig-workmode").innerText = sig.preferred_work_mode;

        // Flags block
        const flagsBlock = document.getElementById("modal-flags-block");
        const flagMsg = document.getElementById("modal-flag-msg");
        
        if (c.is_honeypot) {
            flagMsg.className = "flag-msg trap";
            flagMsg.innerHTML = `<i data-lucide="shield-alert" style="display:inline-block; vertical-align:middle; width:16px; height:16px; margin-right:4px;"></i> Disqualified Honeypot Trap: ${c.honeypot_reason}`;
        } else {
            flagMsg.className = "flag-msg clean";
            flagMsg.innerHTML = `<i data-lucide="check-circle" style="display:inline-block; vertical-align:middle; width:16px; height:16px; margin-right:4px;"></i> Profile Verified: Genuine Candidate Data`;
        }

        // Show Modal
        document.getElementById("candidate-modal").classList.remove("hidden");
        
        lucide.createIcons();
    } catch (e) {
        console.error("Failed to fetch candidate details", e);
    }
}
