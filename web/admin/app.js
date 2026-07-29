let hourlyChart = null;
let opsHourlyChart = null;
let refreshTimer = null;
let clockTimer = null;
let floorCustomersModal = null;
let currentProfileParams = {};

function todayISO() {
  return new Date().toISOString().slice(0, 10);
}

function shiftDate(iso, days) {
  const d = new Date(iso + "T12:00:00");
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

function applyDatePreset(preset, fromEl, toEl, { singleDay = false } = {}) {
  const today = todayISO();
  let from = today;
  let to = today;
  if (preset === "yesterday") {
    from = to = shiftDate(today, -1);
  } else if (preset === "last7") {
    from = shiftDate(today, -6);
    to = today;
  } else if (preset === "last30") {
    from = shiftDate(today, -29);
    to = today;
  } else if (preset === "all") {
    from = "";
    to = "";
  } else if (preset === "custom") {
    return;
  }
  if (singleDay) {
    to = from;
  }
  if (fromEl) fromEl.value = from;
  if (toEl) toEl.value = to;
}

function initTimeFilters() {
  const from = document.getElementById("filterDateFrom");
  const to = document.getElementById("filterDateTo");
  applyDatePreset("today", from, to);
  applyDatePreset("today", document.getElementById("filterOrderDateFrom"), document.getElementById("filterOrderDateTo"));
}

function getHeaderDateRange() {
  const from = document.getElementById("filterDateFrom").value;
  const to = document.getElementById("filterDateTo").value || from;
  return { from, to, singleDate: from === to ? from : from };
}

function getMonitorDate() {
  return document.getElementById("filterDateFrom").value || todayISO();
}

function getOrderDateRange() {
  const preset = document.getElementById("filterDatePresetOrders").value;
  if (preset === "all") return { from: "", to: "" };
  const from = document.getElementById("filterOrderDateFrom").value;
  const to = document.getElementById("filterOrderDateTo").value || from;
  return { from, to };
}

function formatDateLabel(dateStr) {
  if (!dateStr) return "全部";
  const today = todayISO();
  if (dateStr === today) return "今日";
  if (dateStr === shiftDate(today, -1)) return "昨日";
  return dateStr;
}

function buildDateQuery(params, from, to) {
  if (from) params.set("date_from", from);
  if (to) params.set("date_to", to);
}

function updateTimeFilterUI(tab = document.querySelector(".tab.active")?.dataset.tab) {
  const bar = document.getElementById("headerTimeFilter");
  const label = document.getElementById("timeFilterLabel");
  const hint = document.getElementById("timeFilterHint");
  if (!bar) return;

  if (tab === "monitor" || tab === "ops") {
    bar.classList.add("single-mode");
    bar.classList.remove("range-mode");
    label.textContent = "查看日期";
    const from = document.getElementById("filterDateFrom").value;
    const to = document.getElementById("filterDateTo").value;
    hint.textContent = from && to && from !== to ? "按开始日期展示" : "";
  } else if (tab === "orders" || tab === "ledger") {
    bar.classList.add("range-mode");
    bar.classList.remove("single-mode");
    label.textContent = tab === "ledger" ? "起租区间" : "同步区间";
    hint.textContent = tab === "orders" ? "与下方订单筛选联动" : "与台账起租筛选联动";
  } else {
    bar.classList.add("single-mode");
    bar.classList.remove("range-mode");
    label.textContent = "查看日期";
    hint.textContent = "";
  }
}

function syncHeaderToTabFilters(tab) {
  if (tab === "orders") {
    const from = document.getElementById("filterDateFrom").value;
    const to = document.getElementById("filterDateTo").value || from;
    document.getElementById("filterOrderDateFrom").value = from;
    document.getElementById("filterOrderDateTo").value = to;
    document.getElementById("filterDatePresetOrders").value =
      document.getElementById("filterDatePreset").value === "custom" ? "custom" : document.getElementById("filterDatePreset").value;
  }
  if (tab === "ledger") {
    const from = document.getElementById("filterDateFrom").value;
    const to = document.getElementById("filterDateTo").value || from;
    document.getElementById("ledgerLeaseFrom").value = from;
    document.getElementById("ledgerLeaseTo").value = to;
  }
}

function syncTabFiltersToHeader(tab) {
  if (tab === "orders") {
    document.getElementById("filterDateFrom").value = document.getElementById("filterOrderDateFrom").value;
    document.getElementById("filterDateTo").value = document.getElementById("filterOrderDateTo").value;
  }
  if (tab === "ledger") {
    document.getElementById("filterDateFrom").value = document.getElementById("ledgerLeaseFrom").value;
    document.getElementById("filterDateTo").value = document.getElementById("ledgerLeaseTo").value;
  }
}

const TAB_TITLES = {
  monitor: "实时监控",
  orders: "扫码预约订单",
  resources: "即将到期客户",
  ledger: "工位台账",
  ops: "运营大盘",
};

const statusBadge = {
  available: "bg-success-lt",
  booked: "bg-warning-lt",
  occupied: "bg-danger-lt",
  offline: "bg-secondary-lt",
  已预约: "bg-azure-lt",
  使用中: "bg-orange-lt",
  已完成: "bg-secondary-lt",
  已取消: "bg-secondary-lt",
  租期中: "bg-orange-lt",
  未起租: "bg-azure-lt",
  待交付: "bg-warning-lt",
  已到期: "bg-secondary-lt",
  信息不全: "bg-secondary-lt",
};

const urgencyBadge = {
  critical: "bg-danger-lt",
  warning: "bg-warning-lt",
  info: "bg-azure-lt",
};

const urgencyLabel = {
  critical: "30天内",
  warning: "60天内",
  info: "90天内",
};

function renderExpiringRow(c, compact = false) {
  const name = (c.customer_name || "").replace(/"/g, "&quot;");
  const note = (c.follow_up_note || "").replace(/"/g, "&quot;");
  const dayClass = c.urgency === "critical" ? "text-danger" : c.urgency === "warning" ? "text-warning" : "";
  if (compact) {
    return `
    <tr class="drill-row" data-drill="profile" data-lease-id="${c.id}" data-customer-id="${c.customer_id || ""}" data-customer-name="${name}">
      <td><span class="badge ${urgencyBadge[c.urgency] || "bg-secondary-lt"}">${urgencyLabel[c.urgency] || c.urgency}</span></td>
      <td class="fw-medium">${c.customer_name || "-"}</td>
      <td>${c.company_name || "-"}</td>
      <td>${c.floor_id || "-"}<div class="meta-line"><code>${c.seat_code || "-"}</code></div></td>
      <td class="text-secondary">${c.lease_end_date || c.lease_end || "-"}</td>
      <td><strong class="${dayClass}">${c.days_left}</strong> 天</td>
      <td><span class="meta-line">${c.package_name || "-"}</span></td>
      <td>${drillBtn({ "lease-id": c.id, "customer-id": c.customer_id, "customer-name": c.customer_name })}</td>
    </tr>`;
  }
  return `
    <tr class="drill-row" data-drill="profile" data-lease-id="${c.id}" data-customer-id="${c.customer_id || ""}" data-customer-name="${name}">
      <td><span class="badge ${urgencyBadge[c.urgency] || "bg-secondary-lt"}">${urgencyLabel[c.urgency] || c.urgency}</span></td>
      <td class="fw-medium">${c.customer_name || "-"}</td>
      <td>${c.company_name || "-"}</td>
      <td><code class="text-primary">${c.seat_code || "-"}</code></td>
      <td>${c.floor_id || "-"}</td>
      <td class="text-secondary">${c.lease_end_date || c.lease_end || "-"}</td>
      <td><strong class="${dayClass}">${c.days_left}</strong> 天</td>
      <td>
        <div class="meta-line">${c.package_name || "-"}</div>
        <div class="meta-line">${c.advisor || "-"}</div>
      </td>
      <td><span class="note-preview" title="${note}">${c.follow_up_note || "-"}</span></td>
      <td>${drillBtn({ "lease-id": c.id, "customer-id": c.customer_id, "customer-name": c.customer_name })}</td>
    </tr>`;
}

const kpiThemes = ["blue", "green", "orange", "purple", "cyan"];
const kpiIcons = ["ti-building", "ti-users", "ti-chart-pie", "ti-ticket", "ti-clock"];
const opsKpiThemes = ["blue", "green", "orange", "purple", "cyan", "indigo", "red", "yellow"];
const opsKpiIcons = ["ti-building", "ti-users", "ti-chart-pie", "ti-armchair", "ti-clock-hour-4", "ti-ticket", "ti-calendar-event", "ti-alert-triangle"];

function showToast(message, type = "success") {
  const box = document.getElementById("toastBox");
  const id = `toast-${Date.now()}`;
  const bg = type === "success" ? "bg-success" : type === "error" ? "bg-danger" : "bg-primary";
  box.insertAdjacentHTML("beforeend", `
    <div id="${id}" class="toast show align-items-center text-white ${bg} border-0" role="alert">
      <div class="d-flex">
        <div class="toast-body">${message}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
      </div>
    </div>
  `);
  setTimeout(() => document.getElementById(id)?.remove(), 3200);
}

function setRefreshLoading(loading) {
  const btn = document.getElementById("refreshBtn");
  btn.disabled = loading;
  btn.innerHTML = loading
    ? '<span class="spinner-border spinner-border-sm me-1"></span>刷新中…'
    : '<i class="ti ti-refresh me-1"></i>刷新数据';
}

function formatDuration(minutes) {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h && m) return `${h}h${m}m`;
  if (h) return `${h} 小时`;
  return `${m} 分钟`;
}

function loadLevel(pct) {
  if (pct >= 75) return "high";
  if (pct >= 40) return "mid";
  return "low";
}

function initials(name) {
  return (name || "?").slice(0, 1);
}

function renderSeatMap(avail, booked, occupied, offline, maxCells = 24) {
  const cells = [];
  for (let i = 0; i < avail; i++) cells.push("avail");
  for (let i = 0; i < booked; i++) cells.push("booked");
  for (let i = 0; i < occupied; i++) cells.push("occupied");
  for (let i = 0; i < offline; i++) cells.push("offline");
  if (!cells.length) return "";
  const shown = cells.slice(0, maxCells);
  const extra = cells.length - shown.length;
  return `
    <div class="seat-map">
      ${shown.map((s) => `<div class="seat-cell ${s}" title="${s}"></div>`).join("")}
      ${extra > 0 ? `<div class="seat-cell offline" title="+${extra}"></div>` : ""}
    </div>
  `;
}

function renderRing(pct, size = 52) {
  const r = (size - 6) / 2;
  const c = 2 * Math.PI * r;
  const offset = c - (pct / 100) * c;
  const color = pct >= 75 ? "#ef4444" : pct >= 40 ? "#f59e0b" : "#10b981";
  return `
    <svg class="ops-ring" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
      <circle cx="${size/2}" cy="${size/2}" r="${r}" fill="none" stroke="#e2e8f0" stroke-width="5"/>
      <circle cx="${size/2}" cy="${size/2}" r="${r}" fill="none" stroke="${color}" stroke-width="5"
        stroke-dasharray="${c}" stroke-dashoffset="${offset}" stroke-linecap="round"
        transform="rotate(-90 ${size/2} ${size/2})"/>
      <text x="${size/2}" y="${size/2 + 1}" text-anchor="middle" dominant-baseline="middle"
        font-size="11" font-weight="800" fill="#1e293b">${pct}%</text>
    </svg>
  `;
}

function makeChartGradient(ctx, c1, c2) {
  const g = ctx.createLinearGradient(0, 0, 0, 280);
  g.addColorStop(0, c1);
  g.addColorStop(1, c2);
  return g;
}

function renderKpiCard(k, theme, icon) {
  return `
    <div class="col-sm-6 col-lg">
      <div class="kpi-card ${theme}">
        <div class="d-flex align-items-center gap-3">
          <span class="kpi-icon ${theme}"><i class="ti ${icon}"></i></span>
          <div>
            <div class="kpi-label">${k.label}</div>
            <div class="kpi-value">${k.value}</div>
            <div class="meta-line">${k.note}</div>
          </div>
        </div>
      </div>
    </div>
  `;
}

function updateClock() {
  const now = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  const str = `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
  const el = document.getElementById("liveClock");
  if (el) el.textContent = str;
}

async function api(path, options = {}) {
  const res = await fetch(path, options);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "request failed");
  return data;
}

function drillBtn(attrs) {
  const parts = Object.entries(attrs)
    .filter(([, v]) => v)
    .map(([k, v]) => `data-${k}="${String(v).replace(/"/g, "&quot;")}"`)
    .join(" ");
  return `<button type="button" class="btn btn-sm btn-outline-primary btn-drill" data-drill="profile" ${parts}><i class="ti ti-eye me-1"></i>详情</button>`;
}

function closeCustomerDrawer() {
  document.getElementById("customerDrawer").classList.remove("open");
  document.getElementById("customerDrawer").setAttribute("aria-hidden", "true");
}

async function openCustomerProfile(params = {}) {
  currentProfileParams = { ...params };
  const drawer = document.getElementById("customerDrawer");
  const body = document.getElementById("customerDrawerBody");
  drawer.classList.add("open");
  drawer.setAttribute("aria-hidden", "false");
  body.innerHTML = '<div class="drawer-loading"><span class="spinner-border spinner-border-sm"></span> 加载中…</div>';

  try {
    await fetchCustomerProfile(currentProfileParams);
  } catch (err) {
    body.innerHTML = `<div class="empty-state"><i class="ti ti-alert-circle"></i>${err.message}</div>`;
  }
}

async function fetchCustomerProfile(params, dateFrom = "", dateTo = "") {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => { if (v) qs.set(k, v); });
  if (dateFrom) qs.set("date_from", dateFrom);
  if (dateTo) qs.set("date_to", dateTo);
  const profile = await api(`/api/admin/customer-profile?${qs}`);
  renderCustomerDrawer(profile, params, dateFrom, dateTo);
}

function renderCustomerDrawer(p, params, dateFrom = "", dateTo = "") {
  const displayName = p.customer_name || p.customer_id || "未知客户";
  document.getElementById("drawerTitle").textContent = displayName;
  const needs = p.service_needs || {};
  const scopes = needs.business_scopes || [];
  const packages = needs.packages || [];
  const advisors = needs.advisors || [];
  const followUps = needs.follow_up_notes || [];

  const scopeTags = scopes.map((s) => `<span class="needs-tag highlight"><i class="ti ti-briefcase"></i>${s}</span>`).join("");
  const packageTags = packages.map((pkg) => `<span class="needs-tag"><i class="ti ti-package"></i>${pkg}</span>`).join("");
  const advisorTags = advisors.map((a) => `<span class="needs-tag"><i class="ti ti-user-check"></i>${a}</span>`).join("");

  const scanRows = (p.scan_bookings || []).map((b) => `
    <tr>
      <td><code>${b.id}</code><div class="meta-line">${b.created_at || ""}</div></td>
      <td><span class="badge ${statusBadge[b.status] || "bg-secondary-lt"}">${b.status}</span></td>
      <td>${b.company_name || "-"}<div class="meta-line text-primary fw-medium">${b.business_scope || "-"}</div></td>
      <td>${b.floor_id}<div class="meta-line">${b.slot || ""}</div></td>
    </tr>
  `).join("");

  const leaseRows = (p.ledger_leases || []).map((l) => `
    <tr>
      <td><code>${l.seat_code || "-"}</code><div class="meta-line">${l.floor_id || ""}</div></td>
      <td><span class="badge ${statusBadge[l.lease_status] || "bg-secondary-lt"}">${l.lease_status || "-"}</span></td>
      <td>${l.package_name || "-"}</td>
      <td>${l.advisor || "-"}</td>
    </tr>
    ${l.follow_up_note ? `<tr><td colspan="4"><div class="follow-up-note"><strong>跟进备注：</strong>${l.follow_up_note}</div></td></tr>` : ""}
  `).join("");

  const seatRows = (p.seat_assignments || []).slice(0, 8).map((s) => `
    <tr>
      <td><code>${s.id}</code></td>
      <td>${s.floor_id}</td>
      <td>${s.zone || "-"}</td>
      <td><span class="badge ${statusBadge[s.lease_status] || "bg-secondary-lt"}">${s.lease_status || s.status}</span></td>
    </tr>
  `).join("");

  const rangeLabel = p.date_from && p.date_to
    ? (p.date_from === p.date_to ? formatDateLabel(p.date_from) : `${p.date_from} ~ ${p.date_to}`)
    : "全部时间";

  document.getElementById("customerDrawerBody").innerHTML = `
    <div class="drawer-time-filter">
      <span class="meta-line fw-medium"><i class="ti ti-calendar me-1"></i>扫码记录时间</span>
      <select id="drawerDatePreset" class="form-select form-select-sm">
        <option value="all" ${!dateFrom && !dateTo ? "selected" : ""}>全部</option>
        <option value="today">今天</option>
        <option value="last7">近 7 天</option>
        <option value="last30">近 30 天</option>
        <option value="custom">自定义</option>
      </select>
      <input type="date" id="drawerDateFrom" class="form-control form-control-sm" value="${dateFrom || p.date_from || ""}" />
      <span class="time-filter-sep">至</span>
      <input type="date" id="drawerDateTo" class="form-control form-control-sm" value="${dateTo || p.date_to || ""}" />
      <button type="button" id="drawerApplyDate" class="btn btn-sm btn-galaxy">筛选</button>
      <span class="meta-line ms-auto">当前：${rangeLabel}</span>
    </div>

    <div class="drawer-section">
      <div class="drawer-meta-grid">
        <div class="drawer-meta-item"><div class="label">手机</div><div class="value">${p.phone || "—"}</div></div>
        <div class="drawer-meta-item"><div class="label">客户 ID</div><div class="value">${p.customer_id || "—"}</div></div>
        <div class="drawer-meta-item" style="grid-column: 1 / -1">
          <div class="label">公司名称</div>
          <div class="value">${(p.company_names || []).join(" · ") || "—"}</div>
        </div>
      </div>
    </div>

    <div class="drawer-section">
      <div class="drawer-section-title"><i class="ti ti-target"></i>客户需求 · C 端填写</div>
      <div class="service-needs-box">
        <div class="needs-summary">${needs.summary || "暂无服务需求记录"}</div>
        <div class="needs-tags">
          ${scopeTags || '<span class="needs-tag">暂无扫码填写主营业务</span>'}
          ${packageTags}
          ${advisorTags}
        </div>
        ${followUps.length && !leaseRows.includes("跟进备注") ? followUps.map((n) => `<div class="follow-up-note mt-2"><strong>跟进备注：</strong>${n}</div>`).join("") : ""}
      </div>
    </div>

    <div class="drawer-section">
      <div class="drawer-section-title"><i class="ti ti-qrcode"></i>扫码预约记录 (${(p.scan_bookings || []).length})</div>
      ${scanRows
        ? `<table class="drawer-mini-table"><thead><tr><th>订单</th><th>状态</th><th>公司 / 主营业务</th><th>楼层时段</th></tr></thead><tbody>${scanRows}</tbody></table>`
        : '<div class="meta-line">暂无扫码预约</div>'}
    </div>

    <div class="drawer-section">
      <div class="drawer-section-title"><i class="ti ti-file-invoice"></i>台账租约 (${(p.ledger_leases || []).length})</div>
      ${leaseRows
        ? `<table class="drawer-mini-table"><thead><tr><th>工位</th><th>租约</th><th>套餐</th><th>顾问</th></tr></thead><tbody>${leaseRows}</tbody></table>`
        : '<div class="meta-line">暂无台账关联（可能为纯扫码客户）</div>'}
    </div>

    ${seatRows ? `
    <div class="drawer-section">
      <div class="drawer-section-title"><i class="ti ti-armchair"></i>工位分配 (${(p.seat_assignments || []).length})</div>
      <table class="drawer-mini-table"><thead><tr><th>工位</th><th>楼层</th><th>区域</th><th>状态</th></tr></thead><tbody>${seatRows}</tbody></table>
    </div>` : ""}
  `;

  document.getElementById("drawerApplyDate")?.addEventListener("click", async () => {
    const from = document.getElementById("drawerDateFrom").value;
    const to = document.getElementById("drawerDateTo").value || from;
    document.getElementById("customerDrawerBody").insertAdjacentHTML("afterbegin", '<div class="drawer-loading py-2"><span class="spinner-border spinner-border-sm"></span></div>');
    try {
      await fetchCustomerProfile(params, from, to);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("drawerDatePreset")?.addEventListener("change", async (e) => {
    const preset = e.target.value;
    if (preset === "all") {
      document.getElementById("drawerDateFrom").value = "";
      document.getElementById("drawerDateTo").value = "";
      await fetchCustomerProfile(params, "", "");
      return;
    }
    applyDatePreset(preset, document.getElementById("drawerDateFrom"), document.getElementById("drawerDateTo"));
    const from = document.getElementById("drawerDateFrom").value;
    const to = document.getElementById("drawerDateTo").value || from;
    await fetchCustomerProfile(params, from, to);
  });
}

let currentFloorId = "";

async function loadFloorCustomersList() {
  if (!currentFloorId) return;
  const keyword = document.getElementById("floorCustomersSearch")?.value.trim() || "";
  const leaseStatus = document.getElementById("floorCustomersStatus")?.value || "";
  const params = new URLSearchParams({ floor_id: currentFloorId });
  if (keyword) params.set("q", keyword);
  if (leaseStatus) params.set("lease_status", leaseStatus);
  document.getElementById("floorCustomersBody").innerHTML = '<tr><td colspan="7" class="text-center py-4"><span class="spinner-border spinner-border-sm"></span></td></tr>';
  try {
    const data = await api(`/api/admin/floor-customers?${params}`);
    document.getElementById("floorCustomersBody").innerHTML = data.items.length ? data.items.map((c) => `
      <tr class="drill-row" data-drill="profile" data-customer-id="${c.customer_id || ""}" data-customer-name="${(c.customer_name || "").replace(/"/g, "&quot;")}">
        <td class="fw-medium">${c.customer_name || "-"}</td>
        <td>${c.company_name || "-"}</td>
        <td>
          <div>${c.package_name || "-"}</div>
          <div class="meta-line">${c.advisor || "-"}</div>
        </td>
        <td><code>${c.seat_code || "-"}</code></td>
        <td><span class="badge ${statusBadge[c.lease_status] || "bg-secondary-lt"}">${c.lease_status || "-"}</span></td>
        <td><span class="note-preview" title="${(c.follow_up_note || "").replace(/"/g, "&quot;")}">${c.follow_up_note || "-"}</span></td>
        <td>${drillBtn({ "customer-id": c.customer_id, "customer-name": c.customer_name })}</td>
      </tr>
    `).join("") : '<tr><td colspan="7" class="empty-state"><i class="ti ti-inbox"></i>无匹配客户</td></tr>';
  } catch (err) {
    document.getElementById("floorCustomersBody").innerHTML = `<tr><td colspan="7" class="text-danger py-3">${err.message}</td></tr>`;
  }
}

async function openFloorCustomers(floorId) {
  currentFloorId = floorId;
  if (!floorCustomersModal) {
    floorCustomersModal = new bootstrap.Modal(document.getElementById("floorCustomersModal"));
  }
  const floorLabel = floorId.replace("F", "") + "F";
  document.getElementById("floorCustomersTitle").textContent = `${floorLabel} · 签约客户列表`;
  if (document.getElementById("floorCustomersSearch")) document.getElementById("floorCustomersSearch").value = "";
  if (document.getElementById("floorCustomersStatus")) document.getElementById("floorCustomersStatus").value = "";
  floorCustomersModal.show();
  await loadFloorCustomersList();
}

function handleDrillClick(e) {
  const floorBtn = e.target.closest("[data-drill='floor']");
  if (floorBtn) {
    openFloorCustomers(floorBtn.dataset.floorId);
    return;
  }

  const profileEl = e.target.closest("[data-drill='profile']");
  if (!profileEl || e.target.closest("button[data-action]")) return;

  const params = {
    booking_id: profileEl.dataset.bookingId,
    lease_id: profileEl.dataset.leaseId,
    phone: profileEl.dataset.phone,
    customer_id: profileEl.dataset.customerId,
    customer_name: profileEl.dataset.customerName,
  };
  if (Object.values(params).some(Boolean)) {
    openCustomerProfile(params);
  }
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
  document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${name}`));
  document.getElementById("pageTitle").textContent = TAB_TITLES[name] || "工位管理台";
  syncTabFiltersToHeader(name);
  updateTimeFilterUI(name);
}

async function loadMonitor() {
  const viewDate = getMonitorDate();
  const dateLabel = formatDateLabel(viewDate);
  const params = new URLSearchParams({ date: viewDate });
  const eventParams = new URLSearchParams();
  buildDateQuery(eventParams, viewDate, viewDate);

  const [dashboard, events] = await Promise.all([
    api(`/api/admin/dashboard?${params}`),
    api(`/api/admin/events?${eventParams}`),
  ]);

  const onsiteLabel = dashboard.is_today ? "今日到场" : `${dateLabel}到场`;
  const ordersLabel = dashboard.is_today ? "今日扫码预约" : `${dateLabel}扫码预约`;

  const kpis = [
    { label: "总可用工位", value: dashboard.physical_capacity || dashboard.total_capacity, note: "不含3/11层暂未投用" },
    { label: "目前可用", value: dashboard.available_seats ?? 79, note: `已占用 ${dashboard.in_use_seats ?? (166 - (dashboard.available_seats ?? 79))} 席` },
    { label: "签约客户", value: dashboard.customer_total || 0, note: "去重客户 ID，非同时在场" },
    { label: onsiteLabel, value: dashboard.total_onsite, note: dashboard.is_today ? "扫码签到使用中" : "当日已完成/使用中" },
    { label: ordersLabel, value: dashboard.today_orders, note: "含已预约与已完成" },
  ];

  document.getElementById("kpiRow").innerHTML = kpis.map((k, i) =>
    renderKpiCard(k, kpiThemes[i], kpiIcons[i])
  ).join("");

  document.getElementById("floorCards").innerHTML = dashboard.floors.map((floor) => {
    if (floor.inactive) {
      const floorNum = floor.id ? floor.id.replace("F", "") : "?";
      return `
      <div class="floor-card floor-inactive">
        <div class="floor-card-header">
          <div class="d-flex align-items-center gap-3">
            <div>
              <div class="floor-badge">${floorNum}F</div>
              <strong>${floor.name}</strong>
              <div class="meta-line">${floor.energy_mode}</div>
            </div>
          </div>
          <span class="badge bg-secondary-lt">${floor.status}</span>
        </div>
        <div class="meta-line mt-2">物理工位 ${floor.physical_capacity || floor.capacity || 0} 个 · 不计入可用工位池</div>
      </div>`;
    }
    const physical = floor.physical_capacity || floor.capacity || 0;
    const pct = physical ? Math.round((floor.onsite / physical) * 100) : 0;
    const floorNum = floor.id ? floor.id.replace("F", "") : "?";
    return `
      <div class="floor-card">
        <div class="floor-card-header">
          <div class="d-flex align-items-center gap-3">
            ${renderRing(pct, 48)}
            <div>
              <div class="floor-badge">${floorNum}F</div>
              <strong>${floor.name}</strong>
              <div class="meta-line">${floor.energy_mode}</div>
            </div>
          </div>
          <span class="badge bg-primary-lt">${floor.status}</span>
        </div>
        <div class="progress-galaxy mb-2">
          <div class="bar ${loadLevel(pct)}" style="width:${pct}%"></div>
        </div>
        <div class="d-flex justify-content-between meta-line">
          <span>${dateLabel}到场 ${floor.onsite}/${physical}</span>
          <span class="fw-bold text-dark">${pct}%</span>
        </div>
        <div class="meta-line mt-1">
          ${floor.inactive ? `<span class="text-secondary">台账签约 ${floor.customer_count || 0} 人（不计入可用工位）</span>` : `
          签约客户
          <button type="button" class="drill-link" data-drill="floor" data-floor-id="${floor.id}">
            <strong>${floor.customer_count || floor.lease_active || 0}</strong> 人
          </button>
          · 待交付/未起租 ${(floor.lease_pending || 0)}`}
        </div>
      </div>
    `;
  }).join("");

  document.getElementById("eventFeed").innerHTML = events.length ? events.map((e) => `
    <div class="list-group-item ${e.event_type} drill-row" data-drill="profile" data-booking-id="${e.booking_id || ""}" data-customer-name="${e.customer_name || ""}" style="cursor:pointer">
      <div class="d-flex align-items-center gap-3">
        <div class="event-avatar ${e.event_type}">${initials(e.customer_name)}</div>
        <div class="flex-fill">
          <div class="d-flex justify-content-between align-items-start">
            <div>
              <span class="badge ${e.event_type === "checkin" ? "bg-success-lt" : "bg-warning-lt"} me-1">
                ${e.event_type === "checkin" ? "签到" : "签退"}
              </span>
              <strong>${e.customer_name}</strong>
              <span class="text-secondary"> · ${e.seat_name}</span>
              ${e.company_name ? `<div class="meta-line">${e.company_name}${e.business_scope ? ` · <span class="text-primary">${e.business_scope}</span>` : ""}</div>` : ""}
            </div>
            <small class="text-secondary">${e.timestamp.split(" ")[1] || e.timestamp}</small>
          </div>
        </div>
      </div>
    </div>
  `).join("") : '<div class="empty-state"><i class="ti ti-inbox"></i>暂无流水记录</div>';

  document.getElementById("hourlyChartTitle").textContent = `${dateLabel}预约时段分布`;
  const labels = Object.keys(dashboard.hourly);
  const values = Object.values(dashboard.hourly);
  const ctx = document.getElementById("hourlyChart");
  if (hourlyChart) hourlyChart.destroy();
  const grad = makeChartGradient(ctx.getContext("2d"), "rgba(99, 102, 241, 0.85)", "rgba(34, 211, 238, 0.6)");
  hourlyChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [{
        label: "按小时预约数",
        data: values,
        backgroundColor: grad,
        borderRadius: 8,
        borderSkipped: false,
      }],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        y: { beginAtZero: true, ticks: { stepSize: 1 }, grid: { color: "rgba(99,102,241,0.06)" } },
        x: { grid: { display: false }, title: { display: true, text: "开始小时", color: "#94a3b8" } },
      },
    },
  });
}

async function loadOrders() {
  const status = document.getElementById("filterStatus").value;
  const floor = document.getElementById("filterFloor").value;
  const { from, to } = getOrderDateRange();
  const params = new URLSearchParams();
  if (status) params.set("status", status);
  if (floor) params.set("floor", floor);
  buildDateQuery(params, from, to);
  const orders = await api(`/api/admin/orders?${params}`);

  document.getElementById("ordersCount").textContent = `${orders.length} 条`;
  document.querySelector("#ordersTable tbody").innerHTML = orders.length ? orders.map((o) => `
    <tr class="drill-row" data-drill="profile" data-booking-id="${o.id}" data-phone="${o.phone || ""}">
      <td>
        <span class="text-secondary">${o.id}</span>
        <div class="meta-line">${o.created_at || o.booking_type || "扫码预约"}</div>
      </td>
      <td><span class="fw-medium">${o.date || "-"}</span></td>
      <td>
        <div class="d-flex align-items-center gap-2">
          <div class="event-avatar checkin" style="width:1.75rem;height:1.75rem;font-size:0.65rem">${initials(o.customer_name)}</div>
          <div>
            <div class="fw-medium">${o.customer_name}</div>
            <div class="meta-line">${o.phone}</div>
          </div>
        </div>
      </td>
      <td>
        <div class="fw-medium">${o.company_name || "-"}</div>
        <div class="meta-line text-primary">${o.business_scope || "-"}</div>
      </td>
      <td>
        <div>${o.floor_id}</div>
        <div class="meta-line">${o.seat_name || "共享工位"}</div>
      </td>
      <td><span class="text-secondary">${o.slot}</span></td>
      <td>${formatDuration(o.duration_minutes || 0)}</td>
      <td><span class="badge ${statusBadge[o.status] || "bg-secondary-lt"}">${o.status}</span></td>
      <td><code class="text-primary">${o.access_code || "-"}</code></td>
      <td><div class="btn-list flex-nowrap">${drillBtn({ "booking-id": o.id, phone: o.phone })}${renderOrderActions(o)}</div></td>
    </tr>
  `).join("") : '<tr><td colspan="10" class="empty-state"><i class="ti ti-inbox"></i>暂无扫码预约订单</td></tr>';
}

function renderOrderActions(order) {
  const actions = [];
  if (order.status === "已预约") {
    actions.push(`<button class="btn btn-sm btn-success" data-action="checkin" data-id="${order.id}">签到</button>`);
    actions.push(`<button class="btn btn-sm btn-outline-danger" data-action="cancel" data-id="${order.id}">取消</button>`);
  }
  if (order.status === "使用中") {
    actions.push(`<button class="btn btn-sm btn-warning" data-action="extend" data-id="${order.id}">续时+30分</button>`);
    actions.push(`<button class="btn btn-sm btn-galaxy" data-action="checkout" data-id="${order.id}">签退</button>`);
  }
  return actions.join("") || '<span class="text-secondary">-</span>';
}

async function loadResources() {
  const params = new URLSearchParams();
  const floor = document.getElementById("resourceFloor").value;
  const days = document.getElementById("resourceDays").value;
  const keyword = document.getElementById("resourceSearch").value.trim();
  if (floor) params.set("floor", floor);
  if (days) params.set("days", days);
  if (keyword) params.set("q", keyword);

  const data = await api(`/api/admin/expiring-customers?${params}`);
  const summary = data.summary || {};

  const summaryItems = [
    { label: "90天内到期", value: data.total, note: `窗口 ${data.days_window} 天 · 去重客户` },
    { label: "30天内", value: summary.critical || 0, note: "优先跟进续租" },
    { label: "60天内", value: summary.warning || 0, note: "建议提前触达" },
    { label: "61-90天", value: summary.info || 0, note: "常规续租提醒" },
  ];
  document.getElementById("expiringSummaryRow").innerHTML = summaryItems.map((k, i) =>
    renderKpiCard(k, kpiThemes[i], ["ti-calendar-event", "ti-alert-triangle", "ti-clock", "ti-bell"][i])
  ).join("");

  document.getElementById("resourceSummary").textContent = `共 ${data.total} 位客户`;
  document.querySelector("#resourcesTable tbody").innerHTML = data.items.length
    ? data.items.map((c) => renderExpiringRow(c, false)).join("")
    : '<tr><td colspan="10" class="empty-state"><i class="ti ti-inbox"></i>该时间窗口内无即将到期客户</td></tr>';
}

async function loadLedger() {
  const params = new URLSearchParams();
  const floor = document.getElementById("ledgerFloor").value;
  const leaseStatus = document.getElementById("ledgerStatus").value;
  const delivery = document.getElementById("ledgerDelivery").value;
  const keyword = document.getElementById("ledgerSearch").value.trim();
  const leaseFrom = document.getElementById("ledgerLeaseFrom").value;
  const leaseTo = document.getElementById("ledgerLeaseTo").value;
  if (floor) params.set("floor", floor);
  if (leaseStatus) params.set("lease_status", leaseStatus);
  if (delivery) params.set("delivery_status", delivery);
  if (keyword) params.set("q", keyword);
  if (leaseFrom) params.set("lease_start_from", leaseFrom);
  if (leaseTo) params.set("lease_start_to", leaseTo || leaseFrom);

  const [data, summary] = await Promise.all([
    api(`/api/admin/ledger?${params}`),
    api("/api/admin/ledger-summary"),
  ]);

  const summaryItems = [
    { label: "台账记录", value: summary.lease_total, note: summary.data_source || "CSV 导入" },
    { label: "签约客户", value: summary.customer_total, note: "去重客户 ID" },
    { label: "租期中", value: summary.lease_active, note: "当前租约状态" },
    { label: "待交付/未起租", value: summary.lease_pending, note: "需跟进" },
    { label: "已到期", value: summary.lease_expired, note: "历史租约" },
    { label: "工位总数", value: summary.seat_total, note: "去重后工位" },
  ];
  document.getElementById("ledgerSummaryRow").innerHTML = summaryItems.map((k, i) =>
    renderKpiCard(k, kpiThemes[i], kpiIcons[i])
  ).join("");

  document.getElementById("ledgerCount").textContent = `显示 ${data.total} / ${data.all_total} 条`;
  document.querySelector("#ledgerTable tbody").innerHTML = data.items.length ? data.items.map((l) => `
    <tr class="drill-row" data-drill="profile" data-lease-id="${l.id}" data-customer-id="${l.customer_id || ""}" data-customer-name="${(l.customer_name || "").replace(/"/g, "&quot;")}">
      <td><span class="text-secondary">${l.id}</span></td>
      <td class="fw-medium">${l.customer_name || "-"}</td>
      <td><span class="meta-line">${l.company_name || "-"}</span></td>
      <td><code class="text-primary">${l.seat_code || "-"}</code></td>
      <td>${l.floor_id || "-"}</td>
      <td><span class="badge ${statusBadge[l.lease_status] || "bg-secondary-lt"}">${l.lease_status || "-"}</span></td>
      <td>${l.delivery_status || "-"}</td>
      <td class="text-secondary">${l.lease_start || "-"}</td>
      <td class="text-secondary">${l.lease_end || "-"}</td>
      <td>
        <div class="meta-line">${l.package_name || "-"}</div>
        <div class="meta-line">${l.advisor || "-"}</div>
      </td>
      <td><span class="note-preview" title="${(l.follow_up_note || "").replace(/"/g, "&quot;")}">${l.follow_up_note || "-"}</span></td>
      <td>${drillBtn({ "lease-id": l.id, "customer-id": l.customer_id, "customer-name": l.customer_name })}</td>
    </tr>
  `).join("") : '<tr><td colspan="12" class="empty-state"><i class="ti ti-inbox"></i>无匹配记录</td></tr>';
}

async function loadOps() {
  const viewDate = getMonitorDate();
  const dateLabel = formatDateLabel(viewDate);
  const data = await api(`/api/admin/ops-overview?date=${viewDate}`);
  const s = data.summary;

  const healthEl = document.getElementById("opsHealthBadge");
  healthEl.className = `ops-health-badge ${s.health}`;
  healthEl.textContent = s.health_label;
  document.getElementById("opsUpdatedAt").textContent = `更新于 ${data.updated_at}`;

  const onsiteLabel = data.is_today ? "今日到场" : `${dateLabel}到场`;
  const usingLabel = data.is_today ? "扫码使用中" : "当日到场完成";

  const summaryItems = [
    { label: "总可用工位", value: s.physical_capacity || s.total_capacity, note: "不含3/11层暂未投用" },
    { label: "目前可用", value: s.available_seats ?? 79, note: `已占用 ${s.in_use_seats ?? (166 - (s.available_seats ?? 79))} 席` },
    { label: "签约客户", value: s.customer_total || 0, note: "去重客户约 1300" },
    { label: onsiteLabel, value: s.total_onsite, note: data.is_today ? "实时扫码使用中" : "当日已完成/使用中" },
    { label: data.is_today ? "扫码使用中" : "当日记录", value: s.using_now, note: usingLabel },
    { label: "待签到", value: s.reserved, note: "已预约未到" },
    { label: "即将到期", value: s.expiring_total || 0, note: `30天内 ${s.expiring_critical || 0} · 60天内 ${s.expiring_warning || 0}` },
    { label: "告警", value: s.alert_count, note: `${s.critical_count} 严重 · ${s.warning_count} 警告` },
  ];

  document.getElementById("opsSummaryRow").innerHTML = summaryItems.map((k, i) =>
    renderKpiCard(k, opsKpiThemes[i], opsKpiIcons[i])
  ).join("");

  document.getElementById("opsFloorGrid").innerHTML = data.floors.map((floor) => {
    if (floor.inactive) {
      return `
      <div class="ops-floor-tile floor-inactive">
        <div class="d-flex justify-content-between align-items-start">
          <div>
            <div class="floor-id">${floor.id.replace("F", "")}F</div>
            <div class="fw-medium mt-1" style="font-size:0.8125rem">${floor.name}</div>
          </div>
          <span class="badge bg-secondary-lt">${floor.status}</span>
        </div>
        <div class="stat-row mt-2">
          <span>物理 ${floor.physical_capacity || 0} 席</span>
          <span class="text-secondary">不计入可用</span>
        </div>
      </div>`;
    }
    const physical = floor.physical_capacity || floor.capacity || 0;
    const pct = physical ? Math.round((floor.onsite / physical) * 100) : 0;
    const alertClass = floor.alert_level === "critical" ? "critical" : floor.alert_level ? "has-alert" : "";
    return `
      <div class="ops-floor-tile ${alertClass}">
        <div class="d-flex justify-content-between align-items-start">
          <div>
            <div class="floor-id">${floor.id.replace("F", "")}F</div>
            <div class="fw-medium mt-1" style="font-size:0.8125rem">${floor.name}</div>
          </div>
          <div class="d-flex align-items-center gap-2">
            ${renderRing(pct)}
            <span class="badge bg-primary-lt">${floor.status}</span>
          </div>
        </div>
        <div class="progress-galaxy my-2">
          <div class="bar ${loadLevel(pct)}" style="width:${pct}%"></div>
        </div>
        <div class="stat-row">
          <span>${dateLabel}到场 ${floor.onsite}/${physical}</span>
          <span class="fw-bold">${pct}%</span>
        </div>
        <div class="stat-row">
          <span>${floor.inactive ? `台账签约 ${floor.customer_count || 0} 人` : `签约客户
            <button type="button" class="drill-link" data-drill="floor" data-floor-id="${floor.id}">
              <strong>${floor.customer_count || floor.lease_active || 0}</strong> 人
            </button>`}
          </span>
          <span>${floor.energy_mode}</span>
        </div>
      </div>
    `;
  }).join("");

  const expiring = data.expiring_customers || [];
  const expiringEl = document.getElementById("opsExpiringBody");
  const expiringCountEl = document.getElementById("opsExpiringCount");
  if (expiringEl) {
    if (expiringCountEl) {
      expiringCountEl.textContent = `90天内 ${s.expiring_total ?? expiring.length} 人 · 30天内 ${s.expiring_critical || 0} 人`;
    }
    expiringEl.innerHTML = expiring.length
      ? expiring.map((c) => renderExpiringRow(c, true)).join("")
      : '<tr><td colspan="8" class="empty-state"><i class="ti ti-inbox"></i>90 天内无即将到期客户</td></tr>';
  }

  const alertIcons = { warning: "ti-alert-triangle", critical: "ti-flame", info: "ti-info-circle" };
  document.getElementById("opsAlerts").innerHTML = data.alerts.length
    ? data.alerts.map((a) => `
      <div class="alert-galaxy ${a.level}" role="alert">
        <i class="ti ${alertIcons[a.level] || "ti-info-circle"}"></i>
        <span>${a.message}</span>
      </div>
    `).join("")
    : '<div class="text-success small py-2"><i class="ti ti-circle-check me-1"></i>当前无告警，全楼运行平稳</div>';

  document.getElementById("opsRecommendations").innerHTML = data.recommendations.length
    ? data.recommendations.map((r) => `
      <div class="rec-item">
        <div><span class="badge bg-primary-lt me-1">${r.floor_id}</span>${r.reason}</div>
        ${r.suggested_open_rate != null ? `<button class="btn btn-sm btn-galaxy" data-apply="${r.floor_id}" data-rate="${r.suggested_open_rate}"><i class="ti ti-check me-1"></i>采纳</button>` : ""}
      </div>
    `).join("")
    : '<div class="empty-state py-3"><i class="ti ti-thumb-up"></i>暂无调度建议</div>';

  document.getElementById("opsActiveCount").textContent = `${data.active_orders.length} 条活跃`;
  document.getElementById("opsActiveOrders").innerHTML = data.active_orders.length
    ? data.active_orders.map((o) => `
      <tr class="drill-row" data-drill="profile" data-booking-id="${o.id}" data-phone="${o.phone || ""}">
        <td><span class="badge ${statusBadge[o.status] || "bg-secondary-lt"}">${o.status}</span></td>
        <td>
          <div class="d-flex align-items-center gap-2">
            <div class="event-avatar checkin" style="width:1.5rem;height:1.5rem;font-size:0.6rem">${initials(o.customer_name)}</div>
            ${o.customer_name}
          </div>
        </td>
        <td>
          <div>${o.company_name || "-"}</div>
          <div class="meta-line text-primary">${o.business_scope || "-"}</div>
        </td>
        <td>${o.floor_id}<div class="meta-line">${o.seat_name || "共享工位"}</div></td>
        <td class="text-secondary">${o.slot}</td>
        <td>${formatDuration(o.duration_minutes || 0)}</td>
        <td>${drillBtn({ "booking-id": o.id, phone: o.phone })}</td>
      </tr>
    `).join("")
    : '<tr><td colspan="7" class="empty-state"><i class="ti ti-inbox"></i>当前无活跃预约</td></tr>';

  const breakdown = data.status_breakdown || {};
  document.getElementById("opsStatusBreakdown").innerHTML = Object.keys(breakdown).length
    ? Object.entries(breakdown).map(([status, count]) => `
      <div class="status-chip">
        <span class="badge ${statusBadge[status] || "bg-secondary-lt"}">${status}</span>
        <strong>${count}</strong>
      </div>
    `).join("")
    : '<div class="empty-state py-3"><i class="ti ti-chart-pie"></i>今日暂无订单</div>';

  const labels = Object.keys(data.hourly);
  const values = Object.values(data.hourly);
  const ctx = document.getElementById("opsHourlyChart");
  if (opsHourlyChart) opsHourlyChart.destroy();
  const grad = makeChartGradient(ctx.getContext("2d"), "rgba(99, 102, 241, 0.8)", "rgba(168, 85, 247, 0.5)");
  opsHourlyChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [{
        label: "预约数",
        data: values,
        backgroundColor: grad,
        borderRadius: 8,
        borderSkipped: false,
      }],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        y: { beginAtZero: true, ticks: { stepSize: 1 }, grid: { color: "rgba(99,102,241,0.06)" } },
        x: { grid: { display: false } },
      },
    },
  });
}

async function orderAction(action, id) {
  const labels = { checkin: "签到", checkout: "签退", extend: "续时", cancel: "取消" };
  try {
    await api(`/api/bookings/${id}/${action}`, { method: "POST" });
    showToast(`订单 ${id} ${labels[action] || action}成功`);
    await refreshAll();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function applyRecommendation(floorId, rate) {
  try {
    await api("/api/ops/apply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ floor_id: floorId, suggested_open_rate: rate }),
    });
    showToast(`已采纳 ${floorId} 调度建议，开放率 → ${rate}%`);
    await refreshAll();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function refreshAll() {
  const active = document.querySelector(".tab.active").dataset.tab;
  setRefreshLoading(true);
  try {
    if (active === "monitor") await loadMonitor();
    if (active === "orders") await loadOrders();
    if (active === "resources") await loadResources();
    if (active === "ledger") await loadLedger();
    if (active === "ops") await loadOps();
  } finally {
    setRefreshLoading(false);
  }
}

function startAutoRefresh() {
  if (refreshTimer) clearInterval(refreshTimer);
  refreshTimer = setInterval(() => {
    const tab = document.querySelector(".tab.active")?.dataset.tab;
    if (tab === "monitor") loadMonitor();
    if (tab === "ops") loadOps();
  }, 30000);
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", async () => {
    switchTab(tab.dataset.tab);
    await refreshAll();
    startAutoRefresh();
  });
});

document.getElementById("refreshBtn").addEventListener("click", refreshAll);

document.getElementById("filterDatePreset").addEventListener("change", (e) => {
  applyDatePreset(e.target.value, document.getElementById("filterDateFrom"), document.getElementById("filterDateTo"));
  updateTimeFilterUI();
  if (e.target.value !== "custom") {
    syncHeaderToTabFilters(document.querySelector(".tab.active")?.dataset.tab);
    refreshAll();
  }
});
document.getElementById("filterDateFrom").addEventListener("change", () => {
  document.getElementById("filterDatePreset").value = "custom";
  updateTimeFilterUI();
  syncHeaderToTabFilters(document.querySelector(".tab.active")?.dataset.tab);
  refreshAll();
});
document.getElementById("filterDateTo").addEventListener("change", () => {
  document.getElementById("filterDatePreset").value = "custom";
  updateTimeFilterUI();
  syncHeaderToTabFilters(document.querySelector(".tab.active")?.dataset.tab);
  refreshAll();
});

document.getElementById("filterDatePresetOrders").addEventListener("change", (e) => {
  applyDatePreset(e.target.value, document.getElementById("filterOrderDateFrom"), document.getElementById("filterOrderDateTo"));
  document.getElementById("filterDateFrom").value = document.getElementById("filterOrderDateFrom").value;
  document.getElementById("filterDateTo").value = document.getElementById("filterOrderDateTo").value;
  if (e.target.value !== "custom") loadOrders();
});
document.getElementById("filterOrderDateFrom").addEventListener("change", () => {
  document.getElementById("filterDatePresetOrders").value = "custom";
  document.getElementById("filterDateFrom").value = document.getElementById("filterOrderDateFrom").value;
  loadOrders();
});
document.getElementById("filterOrderDateTo").addEventListener("change", () => {
  document.getElementById("filterDatePresetOrders").value = "custom";
  document.getElementById("filterDateTo").value = document.getElementById("filterOrderDateTo").value;
  loadOrders();
});

document.getElementById("filterStatus").addEventListener("change", loadOrders);
document.getElementById("filterFloor").addEventListener("change", loadOrders);
document.getElementById("resourceFloor").addEventListener("change", loadResources);
document.getElementById("resourceDays").addEventListener("change", loadResources);
document.getElementById("resourceSearch").addEventListener("input", debounce(loadResources, 300));
document.getElementById("opsGoExpiring")?.addEventListener("click", () => {
  switchTab("resources");
  loadResources();
});
document.getElementById("ledgerFloor").addEventListener("change", loadLedger);
document.getElementById("ledgerStatus").addEventListener("change", loadLedger);
document.getElementById("ledgerDelivery").addEventListener("change", loadLedger);
document.getElementById("ledgerLeaseFrom").addEventListener("change", () => {
  document.getElementById("filterDateFrom").value = document.getElementById("ledgerLeaseFrom").value;
  loadLedger();
});
document.getElementById("ledgerLeaseTo").addEventListener("change", () => {
  document.getElementById("filterDateTo").value = document.getElementById("ledgerLeaseTo").value;
  loadLedger();
});
document.getElementById("ledgerSearch").addEventListener("input", debounce(loadLedger, 300));

document.getElementById("floorCustomersSearch")?.addEventListener("input", debounce(loadFloorCustomersList, 300));
document.getElementById("floorCustomersStatus")?.addEventListener("change", loadFloorCustomersList);

function debounce(fn, ms) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}

document.getElementById("ordersTable").addEventListener("click", async (e) => {
  if (e.target.closest("[data-drill='profile']")) {
    handleDrillClick(e);
    return;
  }
  const btn = e.target.closest("button[data-action]");
  if (!btn) return;
  await orderAction(btn.dataset.action, btn.dataset.id);
});

document.addEventListener("click", (e) => {
  if (e.target.closest("[data-close-drawer]")) {
    closeCustomerDrawer();
    return;
  }
  if (e.target.closest("[data-drill='floor']")) {
    handleDrillClick(e);
    return;
  }
  const inOrdersTable = e.target.closest("#ordersTable");
  if (inOrdersTable) return;
  if (e.target.closest("[data-drill='profile']")) {
    handleDrillClick(e);
  }
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeCustomerDrawer();
});

document.getElementById("opsRecommendations").addEventListener("click", async (e) => {
  const btn = e.target.closest("button[data-apply]");
  if (!btn) return;
  await applyRecommendation(btn.dataset.apply, Number(btn.dataset.rate));
});

updateClock();
clockTimer = setInterval(updateClock, 1000);
initTimeFilters();
updateTimeFilterUI("monitor");
loadMonitor();
startAutoRefresh();
