const state = {
  step: 1,
  scanned: false,
  date: new Date().toISOString().slice(0, 10),
  startTime: "14:00",
  endTime: "18:00",
  floorId: "",
  floorName: "",
  timeConfig: null,
};

async function api(path, options = {}) {
  const res = await fetch(path, options);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "request failed");
  return data;
}

function timeToMinutes(value) {
  const [h, m] = value.split(":").map(Number);
  return h * 60 + m;
}

function formatDuration(minutes) {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h && m) return `${h} 小时 ${m} 分钟`;
  if (h) return `${h} 小时`;
  return `${m} 分钟`;
}

function updateDurationHint() {
  state.startTime = document.getElementById("startTime").value;
  state.endTime = document.getElementById("endTime").value;
  const diff = timeToMinutes(state.endTime) - timeToMinutes(state.startTime);
  const el = document.getElementById("durationHint");
  if (diff < 5) {
    el.innerHTML = '<span class="text-danger"><i class="bi bi-exclamation-circle"></i> 最短 5 分钟，结束时间须晚于开始时间</span>';
  } else if (diff % 5 !== 0) {
    el.innerHTML = '<span class="text-danger"><i class="bi bi-exclamation-circle"></i> 时间须为 5 分钟整数倍</span>';
  } else {
    el.innerHTML = `<span class="text-primary"><i class="bi bi-clock"></i> 预约时长：${formatDuration(diff)}</span>`;
    loadFloors();
  }
}

function goStep(n) {
  state.step = n;
  document.querySelectorAll(".step-item").forEach((s) => {
    const step = Number(s.dataset.step);
    s.classList.toggle("active", step === n);
    s.classList.toggle("done", step < n);
  });
  document.querySelectorAll(".step-panel").forEach((p) => p.classList.remove("active"));
  document.getElementById(`step${n}`).classList.add("active");
}

async function loadTimeConfig() {
  state.timeConfig = await api("/api/time-config");
  document.getElementById("startTime").min = state.timeConfig.open;
  document.getElementById("startTime").max = state.timeConfig.close;
  document.getElementById("endTime").min = state.timeConfig.open;
  document.getElementById("endTime").max = state.timeConfig.close;
}

async function loadFloors() {
  if (!state.scanned) return;
  const params = new URLSearchParams({
    date: state.date,
    start: state.startTime,
    end: state.endTime,
  });
  let floors;
  try {
    floors = await api(`/api/floors/availability?${params}`);
  } catch {
    document.getElementById("floorCards").innerHTML = '<div class="text-secondary small">请先设置有效时段</div>';
    return;
  }

  if (!floors.length) {
    document.getElementById("floorCards").innerHTML = '<div class="text-secondary small">当前无可预约楼层</div>';
    return;
  }

  if (!state.floorId || !floors.find((f) => f.floor_id === state.floorId && f.available)) {
    const first = floors.find((f) => f.available) || floors[0];
    state.floorId = first.floor_id;
    state.floorName = first.name;
  }

  document.getElementById("floorCards").innerHTML = floors.map((f) => `
    <div class="floor-card ${f.floor_id === state.floorId ? "selected" : ""} ${f.available ? "" : "disabled"}"
      data-id="${f.floor_id}" data-name="${f.name}" data-available="${f.available}">
      <div class="d-flex justify-content-between align-items-start">
        <div>
          <div class="fw-bold">${f.name}</div>
          <div class="meta"><i class="bi bi-people"></i> 可预约 ${f.physical_capacity} 席 · 剩余 ${f.remaining} 名额</div>
        </div>
        <span class="badge ${f.available ? "text-bg-success" : "text-bg-secondary"}">${f.available ? "可预约" : "已满"}</span>
      </div>
    </div>
  `).join("");
}

function renderSummary() {
  const duration = timeToMinutes(state.endTime) - timeToMinutes(state.startTime);
  document.getElementById("orderSummary").innerHTML = `
    <div class="d-flex justify-content-between"><span class="text-secondary">预约方式</span><strong>扫码预约</strong></div>
    <div class="d-flex justify-content-between"><span class="text-secondary">日期</span><strong>${state.date}</strong></div>
    <div class="d-flex justify-content-between"><span class="text-secondary">时段</span><strong>${state.startTime} – ${state.endTime}</strong></div>
    <div class="d-flex justify-content-between"><span class="text-secondary">时长</span><strong>${formatDuration(duration)}</strong></div>
    <div class="d-flex justify-content-between"><span class="text-secondary">楼层</span><strong>${state.floorName}</strong></div>
    <div class="d-flex justify-content-between"><span class="text-secondary">工位类型</span><strong>共享工位</strong></div>
    <div class="d-flex justify-content-between border-top pt-2 mt-2"><span class="text-secondary">费用</span><strong class="text-success">免费开放</strong></div>
  `;
}

function validateForm() {
  const name = document.getElementById("customerName").value.trim();
  const phone = document.getElementById("customerPhone").value.trim();
  const company = document.getElementById("companyName").value.trim();
  const business = document.getElementById("businessScope").value.trim();
  if (!name) return "请填写姓名";
  if (!phone) return "请填写手机号";
  if (!company) return "请填写公司名称";
  if (!business) return "请填写主营业务";
  return "";
}

function validateTimeStep() {
  updateDurationHint();
  const diff = timeToMinutes(state.endTime) - timeToMinutes(state.startTime);
  if (diff < 5 || diff % 5 !== 0) {
    alert("请设置有效的预约时段（5 分钟起，须为 5 分钟整数倍）");
    return false;
  }
  return true;
}

document.getElementById("bookDate").value = state.date;
document.getElementById("bookDate").addEventListener("change", (e) => {
  state.date = e.target.value;
  loadFloors();
});
document.getElementById("startTime").addEventListener("change", updateDurationHint);
document.getElementById("endTime").addEventListener("change", updateDurationHint);

document.getElementById("simulateScan").addEventListener("click", () => {
  state.scanned = true;
  goStep(2);
  loadFloors();
});

document.getElementById("floorCards").addEventListener("click", async (e) => {
  const card = e.target.closest(".floor-card");
  if (!card || card.dataset.available !== "true") return;
  state.floorId = card.dataset.id;
  state.floorName = card.dataset.name;
  await loadFloors();
});

document.querySelectorAll(".next-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const next = Number(btn.dataset.next);
    if (next === 3 && !validateTimeStep()) return;
    if (next === 3 && !state.floorId) return alert("请选择有剩余名额的楼层");
    state.startTime = document.getElementById("startTime").value;
    state.endTime = document.getElementById("endTime").value;
    state.date = document.getElementById("bookDate").value;
    if (next === 3) renderSummary();
    goStep(next);
  });
});

document.querySelectorAll(".prev-btn").forEach((btn) => {
  btn.addEventListener("click", () => goStep(Number(btn.dataset.prev)));
});

document.getElementById("submitBooking").addEventListener("click", async () => {
  if (!state.floorId) return alert("请选择楼层");
  const err = validateForm();
  if (err) return alert(err);

  const btn = document.getElementById("submitBooking");
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span> 提交中…';
  try {
    const booking = await api("/api/bookings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        customer_name: document.getElementById("customerName").value.trim(),
        phone: document.getElementById("customerPhone").value.trim(),
        company_name: document.getElementById("companyName").value.trim(),
        business_scope: document.getElementById("businessScope").value.trim(),
        floor_id: state.floorId,
        date: state.date,
        start_time: state.startTime,
        end_time: state.endTime,
      }),
    });
    document.getElementById("accessCodeBox").classList.remove("hidden");
    document.getElementById("accessCodeBox").innerHTML = `
      <div class="text-success fw-bold mb-2"><i class="bi bi-check-circle-fill"></i> 扫码预约成功</div>
      <div class="qr-placeholder my-3"><i class="bi bi-qr-code"></i></div>
      <div class="text-secondary small">通行码 · ${booking.slot}</div>
      <div class="code">${booking.access_code}</div>
      <div class="meta">订单 ${booking.id} · 到店后出示通行码签到</div>
    `;
    btn.innerHTML = '<i class="bi bi-check-lg me-1"></i> 已完成';
  } catch (err) {
    alert(err.message);
    btn.disabled = false;
    btn.innerHTML = '<i class="bi bi-qr-code me-1"></i> 提交预约';
  }
});

document.getElementById("navBook").addEventListener("click", () => {
  document.getElementById("navBook").classList.add("active");
  document.getElementById("navOrders").classList.remove("active");
  document.getElementById("viewBook").classList.remove("hidden");
  document.getElementById("viewOrders").classList.add("hidden");
});

document.getElementById("navOrders").addEventListener("click", () => {
  document.getElementById("navOrders").classList.add("active");
  document.getElementById("navBook").classList.remove("active");
  document.getElementById("viewOrders").classList.remove("hidden");
  document.getElementById("viewBook").classList.add("hidden");
});

async function loadMyOrders() {
  const phone = document.getElementById("queryPhone").value.trim();
  if (!phone) return alert("请输入手机号");
  const orders = await api(`/api/bookings?phone=${encodeURIComponent(phone)}`);
  const statusClass = { 已预约: "primary", 使用中: "success", 已完成: "secondary", 已取消: "secondary" };
  document.getElementById("myOrdersList").innerHTML = orders.length ? orders.map((o) => `
    <div class="order-card">
      <div class="d-flex justify-content-between align-items-start">
        <strong>${o.floor_id} · 共享工位</strong>
        <span class="badge text-bg-${statusClass[o.status] || "secondary"}">${o.status}</span>
      </div>
      <div class="meta">${o.company_name || "-"} · ${o.business_scope || "-"}</div>
      <div class="meta">${o.slot}</div>
      <div class="meta">通行码 <code>${o.access_code || "-"}</code></div>
      <div class="order-actions">${renderClientActions(o)}</div>
    </div>
  `).join("") : '<div class="text-center text-secondary py-4">暂无订单</div>';
}

function renderClientActions(order) {
  const btns = [];
  if (order.status === "已预约") btns.push(`<button class="btn btn-success btn-sm" data-act="checkin" data-id="${order.id}">签到</button>`);
  if (order.status === "使用中") {
    btns.push(`<button class="btn btn-warning btn-sm" data-act="extend" data-id="${order.id}">续时+30分钟</button>`);
    btns.push(`<button class="btn btn-primary btn-sm" data-act="checkout" data-id="${order.id}">签退</button>`);
  }
  return btns.join("");
}

document.getElementById("loadMyOrders").addEventListener("click", loadMyOrders);
document.getElementById("myOrdersList").addEventListener("click", async (e) => {
  const btn = e.target.closest("button[data-act]");
  if (!btn) return;
  await api(`/api/bookings/${btn.dataset.id}/${btn.dataset.act}`, { method: "POST" });
  await loadMyOrders();
});

loadTimeConfig().then(updateDurationHint);
