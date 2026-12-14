const $ = (id) => document.getElementById(id);
let trafficChart = null;
let prbChart = null;

const number = (value) => Number(value || 0).toLocaleString("en-IN");
const dateLabel = (value) => {
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? String(value) : d.toLocaleString([], {month:"short", day:"2-digit", hour:"2-digit", minute:"2-digit"});
};

async function getJSON(path) {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) throw new Error(`${path} returned HTTP ${response.status}`);
  return response.json();
}

function showError(message) {
  $("errorBanner").textContent = message;
  $("errorBanner").classList.remove("hidden");
  $("connectionText").textContent = "API error";
}

function renderOverview(data) {
  $("totalCells").textContent = number(data.total_cells);
  $("cellsWithReadings").textContent = number(data.cells_with_readings);
  $("totalTraffic").textContent = Number(data.total_traffic_gb || 0).toLocaleString("en-IN", {maximumFractionDigits:3});
  $("totalIncidents").textContent = number(data.total_incidents);
  $("unplannedIncidents").textContent = number(data.unplanned_incidents);
  $("sleepingCount").textContent = number(data.sleeping_cell_suspects);
  $("navIncidentCount").textContent = number(data.total_incidents);
  $("lastUpdated").textContent = `Updated ${new Date().toLocaleTimeString()}`;
  renderPRB(data.prb_averages || {});
}

function renderPRB(values) {
  const labels = Object.keys(values);
  const numbers = labels.map(k => Number(values[k]));
  const ctx = $("prbChart");
  if (prbChart) prbChart.destroy();
  prbChart = new Chart(ctx, {
    type: "doughnut",
    data: { labels, datasets: [{ data: numbers, backgroundColor: ["#55a6ff","#a78bfa","#f6a64b"], borderColor:"#111c2e", borderWidth:4, hoverOffset:5 }] },
    options: { responsive:true, maintainAspectRatio:false, cutout:"70%", plugins:{ legend:{display:false}, tooltip:{callbacks:{label:(c)=>`${c.label}: ${c.raw}%`}} } }
  });
  $("vendorLegend").innerHTML = labels.map((label,i)=>`<span><i style="background:${["#55a6ff","#a78bfa","#f6a64b"][i%3]}"></i>${label} <b>${numbers[i].toFixed(2)}%</b></span>`).join("");
}

function renderTraffic(items) {
  // Group the full interval feed into chronological 30-minute buckets.
  const buckets = new Map();
  for (const item of items) {
    const time = new Date(item.time);
    if (Number.isNaN(time.getTime())) continue;
    const bucketTime = Math.floor(time.getTime() / (30*60*1000)) * (30*60*1000);
    buckets.set(bucketTime, (buckets.get(bucketTime) || 0) + Number(item.traffic_bytes || 0));
  }
  const sorted = [...buckets.entries()].sort((a,b)=>a[0]-b[0]);
  const labels = sorted.map(([time]) => dateLabel(time));
  const values = sorted.map(([,bytes]) => bytes / 1_000_000_000);
  const ctx = $("trafficChart");
  if (trafficChart) trafficChart.destroy();
  trafficChart = new Chart(ctx, {
    type:"line",
    data:{labels,datasets:[{label:"Traffic GB",data:values,borderColor:"#55a6ff",backgroundColor:"rgba(85,166,255,.12)",fill:true,tension:.35,pointRadius:0,pointHoverRadius:4,borderWidth:2}]},
    options:{responsive:true,maintainAspectRatio:false,interaction:{intersect:false,mode:"index"},plugins:{legend:{display:false}},scales:{x:{ticks:{color:"#71849e",maxTicksLimit:7,maxRotation:0},grid:{display:false}},y:{beginAtZero:true,ticks:{color:"#71849e",callback:v=>`${v.toFixed(2)} GB`},grid:{color:"rgba(143,161,186,.10)"}}}}
  });
}

function renderIncidents(items) {
  const rows = [...items].sort((a,b)=>String(b.start).localeCompare(String(a.start))).slice(0,8);
  $("incidentRows").innerHTML = rows.length ? rows.map(item => {
    const cls = item.classification === "Planned" ? "planned" : "unplanned";
    const cellText = Array.isArray(item.cell_ids) ? item.cell_ids.join(", ") : (item.cell_id || "—");
    return `<tr><td><strong>${escapeHTML(item.site_id || "—")}</strong><br><span style="color:#71849e">${escapeHTML(cellText)}</span></td><td>${dateLabel(item.start)}</td><td>${number(item.duration_minutes)} min</td><td><span class="classification ${cls}">${escapeHTML(item.classification || "Unknown")}</span></td></tr>`;
  }).join("") : `<tr><td colspan="4" class="empty">No incidents returned by the API.</td></tr>`;
}

function renderSleeping(items) {
  $("sleepingBadge").textContent = number(items.length);
  $("sleepingList").innerHTML = items.length ? items.slice(0,8).map(item => `
    <div class="sleeping-item">
      <div><strong>${escapeHTML(item.cell_id || "Unknown cell")}</strong><small>${escapeHTML(item.site_id || "Site unavailable")} · ${escapeHTML(item.vendor || "Vendor unavailable")}</small></div>
      <span class="risk-tag">${Number(item.traffic_ratio_percent || 0).toFixed(1)}% baseline</span>
    </div>`).join("") : `<div class="empty">No sleeping-cell suspects found.</div>`;
}

function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
}

async function loadDashboard() {
  $("refreshBtn").disabled = true;
  $("connectionText").textContent = "Refreshing";
  $("errorBanner").classList.add("hidden");
  try {
    const [overview, incidents, sleeping, traffic] = await Promise.all([
      getJSON("/api/overview"),
      getJSON("/api/incidents"),
      getJSON("/api/sleeping-cells"),
      getJSON("/api/traffic")
    ]);
    renderOverview(overview);
    renderIncidents(incidents);
    renderSleeping(sleeping);
    renderTraffic(traffic);
    $("connectionText").textContent = "API connected";
  } catch (error) {
    showError(`Could not load dashboard data: ${error.message}. Check that Flask is running.`);
  } finally {
    $("refreshBtn").disabled = false;
  }
}

$("refreshBtn").addEventListener("click", loadDashboard);
loadDashboard();
