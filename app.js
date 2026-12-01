const DATA_URL = "data.json";
let allPlayers = [];
let lastUpdate = null;
let isDemo = false;

const el = (id) => document.getElementById(id);
const number = (value) => Number.isFinite(Number(value)) ? Number(value) : 0;
const initials = (name) => String(name || "?").trim().split(/\s+/).slice(0,2).map(x => x[0] || "").join("").toUpperCase();

async function loadData() {
  const notice = el("dataNotice");
  try {
    const response = await fetch(`${DATA_URL}?v=${Date.now()}`, { cache: "no-store" });
    if (!response.ok) throw new Error(`data.json gaf HTTP ${response.status}`);
    const data = await response.json();
    const rawPlayers = Array.isArray(data.speelsters) ? data.speelsters : [];

    // Demo/testrecords mogen nooit als echte statistieken in de ranglijst verschijnen.
    const demoPlayers = rawPlayers.filter(p => String(p.id || "").toLowerCase().startsWith("demo"));
    allPlayers = rawPlayers.filter(p => !String(p.id || "").toLowerCase().startsWith("demo"));
    isDemo = demoPlayers.length > 0;
    lastUpdate = data.laatste_update || null;

    if (isDemo) {
      notice.hidden = false;
      notice.textContent = "Voorbeeldgegevens werden herkend en bewust niet opgenomen in de statistieken. Zodra gevalideerde speelstersgegevens beschikbaar zijn, verschijnen die hier.";
    } else if (lastUpdate) {
      notice.hidden = false;
      notice.textContent = `Gegevensbestand laatst bijgewerkt: ${lastUpdate}. De herkomst en volledigheid van de cijfers moeten nog worden gevalideerd.`;
    } else {
      notice.hidden = true;
    }
    render();
  } catch (error) {
    notice.hidden = false;
    notice.textContent = `De gegevens konden niet worden geladen (${error.message}). Controleer of data.json naast index.html staat.`;
    allPlayers = [];
    render();
  }
}

function getFilteredPlayers() {
  const league = el("leagueFilter").value;
  const query = el("searchInput").value.trim().toLocaleLowerCase("nl");
  return allPlayers.filter(p => {
    const leagueMatch = league === "all" || p.reeks === league;
    const searchMatch = !query || [p.naam, p.club, p.reeks].some(v => String(v || "").toLocaleLowerCase("nl").includes(query));
    return leagueMatch && searchMatch;
  }).sort((a,b) => number(b.doelpunten)-number(a.doelpunten) || number(b.gemiddelde)-number(a.gemiddelde) || String(a.naam).localeCompare(String(b.naam), "nl"));
}

function render() {
  const season = el("seasonFilter").value;
  // De huidige scraper verzamelt alleen gegevens voor het lopende seizoen.
  const selectedPlayers = season === "2026-2027" ? getFilteredPlayers() : [];
  const totalGoals = selectedPlayers.reduce((sum,p) => sum + number(p.doelpunten), 0);
  const appearances = selectedPlayers.reduce((sum,p) => sum + number(p.wedstrijden), 0);
  const avg = appearances ? (totalGoals / appearances).toFixed(2) : "0.00";
  el("playerCount").textContent = selectedPlayers.length;
  el("goalCount").textContent = totalGoals;
  el("matchCount").textContent = appearances;
  el("goalAverage").textContent = avg;
  el("tableCount").textContent = `${selectedPlayers.length} speelster(s)`;
  renderTable(selectedPlayers);
  renderTopScorer(selectedPlayers);
}

function renderTable(players) {
  const body = el("playersTable");
  if (!players.length) {
    const season = el("seasonFilter").value;
    const title = season === "2025-2026" ? "Historische gegevens nog niet beschikbaar" : "Nog geen gevalideerde speelstersgegevens";
    const detail = season === "2025-2026" ? "Voeg gegevens van seizoen 2025–2026 toe aan de dataset om dit seizoen te raadplegen." : "Voorbeeldgegevens worden niet getoond als echte statistieken. Zodra een toegelaten en gecontroleerde gegevensbron is aangesloten, verschijnen hier de speelsters en hun cijfers.";
    body.innerHTML = `<tr><td colspan="6"><div class="empty-state"><strong>${title}</strong>${detail}</div></td></tr>`;
    return;
  }
  body.innerHTML = players.map((p,i) => `<tr>
    <td class="rank">${String(i+1).padStart(2,"0")}</td>
    <td class="player-name">${escapeHtml(p.naam || "Onbekend")}</td>
    <td class="club-name">${escapeHtml(p.club || "—")}</td>
    <td>${number(p.wedstrijden)}</td>
    <td class="goal-cell">${number(p.doelpunten)}</td>
    <td>${number(p.gemiddelde).toFixed(2)}</td>
  </tr>`).join("");
}

function renderTopScorer(players) {
  const target = el("topScorer");
  if (!players.length) {
    target.className = "top-scorer-empty";
    target.textContent = "Nog geen gevalideerde topschuttersgegevens beschikbaar.";
    return;
  }
  const p = players[0];
  target.className = "";
  target.innerHTML = `<div class="scorer-person"><div class="scorer-avatar">${escapeHtml(initials(p.naam))}</div><div><strong>${escapeHtml(p.naam || "Onbekend")}</strong><small>${escapeHtml(p.club || "Club onbekend")} · ${escapeHtml(p.reeks || "Reeks onbekend")}</small></div></div><div class="scorer-goals">${number(p.doelpunten)} <small>doelpunten</small></div>`;
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
}

["seasonFilter","leagueFilter"].forEach(id => el(id).addEventListener("change", render));
el("searchInput").addEventListener("input", render);
loadData();
