/* 健身房会员管理系统 · 前端逻辑（原生 JS 单页应用） */
"use strict";

// ---------------------------------------------------------------
// 基础工具
// ---------------------------------------------------------------
const $ = (sel, root = document) => root.querySelector(sel);

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function fmtMoney(n) {
  return "¥" + Number(n || 0).toLocaleString("zh-CN", { maximumFractionDigits: 2 });
}

async function api(path, { method = "GET", data } = {}) {
  const res = await fetch(path, {
    method,
    headers: data ? { "Content-Type": "application/json" } : undefined,
    body: data ? JSON.stringify(data) : undefined,
  });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && !path.endsWith("/login")) showLogin();
    throw new Error(json.error || `请求失败（${res.status}）`);
  }
  return json;
}

function toast(msg, ok = true) {
  const el = document.createElement("div");
  el.className = "toast " + (ok ? "ok" : "err");
  el.textContent = msg;
  $("#toast-root").appendChild(el);
  setTimeout(() => el.remove(), 3000);
}

// ---------------------------------------------------------------
// 弹窗
// ---------------------------------------------------------------
function openModal(title, bodyHTML, onSubmit) {
  const root = $("#modal-root");
  root.innerHTML = `
    <div class="modal-overlay">
      <div class="modal">
        <div class="modal-head">
          <h3>${esc(title)}</h3>
          <button class="modal-close" data-close>&times;</button>
        </div>
        <form id="modal-form">
          <div class="modal-body"><div class="form-grid">${bodyHTML}</div></div>
          <div class="modal-foot">
            <button type="button" class="btn btn-ghost" data-close>取消</button>
            <button type="submit" class="btn">保存</button>
          </div>
        </form>
      </div>
    </div>`;
  root.querySelectorAll("[data-close]").forEach(b =>
    b.addEventListener("click", () => (root.innerHTML = "")));
  $("#modal-form").addEventListener("submit", async e => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target).entries());
    try {
      await onSubmit(data);
      root.innerHTML = "";
    } catch (err) {
      toast(err.message, false);
    }
  });
}

function formItem(f, value) {
  const v = value ?? f.default ?? "";
  const required = f.required ? "required" : "";
  let inner = "";
  if (f.type === "select") {
    inner = `<select name="${f.name}" ${required}>` +
      f.options.map(o => {
        const val = typeof o === "object" ? o.value : o;
        const label = typeof o === "object" ? o.label : o;
        return `<option value="${esc(val)}" ${String(val) === String(v) ? "selected" : ""}>${esc(label)}</option>`;
      }).join("") + "</select>";
  } else if (f.type === "textarea") {
    inner = `<textarea name="${f.name}">${esc(v)}</textarea>`;
  } else {
    inner = `<input type="${f.type || "text"}" name="${f.name}" value="${esc(v)}" ${required}
      ${f.min !== undefined ? `min="${f.min}"` : ""} ${f.step ? `step="${f.step}"` : ""}>`;
  }
  return `<div class="form-item ${f.full ? "full" : ""}"><label>${esc(f.label)}${f.required ? " *" : ""}</label>${inner}</div>`;
}

// ---------------------------------------------------------------
// 图标
// ---------------------------------------------------------------
const svgWrap = inner =>
  `<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${inner}</svg>`;
const ICONS = {
  dashboard: svgWrap('<rect x="3" y="3" width="7" height="9"/><rect x="14" y="3" width="7" height="5"/><rect x="14" y="12" width="7" height="9"/><rect x="3" y="16" width="7" height="5"/>'),
  members: svgWrap('<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>'),
  coaches: svgWrap('<circle cx="12" cy="8" r="6"/><path d="M15.5 13 17 22l-5-3-5 3 1.5-9"/>'),
  courses: svgWrap('<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>'),
  appointments: svgWrap('<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>'),
  orders: svgWrap('<path d="M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1 2 1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1z"/><path d="M8 8h8M8 12h8M8 16h5"/>'),
  reports: svgWrap('<path d="M3 3v18h18"/><path d="M7 15l4-6 4 3 5-8"/>'),
  plus: svgWrap('<path d="M12 5v14M5 12h14"/>'),
};

const STAT_COLORS = {
  teal: { bg: "#ccfbf1", fg: "#0d9488" },
  green: { bg: "#dcfce7", fg: "#16a34a" },
  blue: { bg: "#dbeafe", fg: "#2563eb" },
  amber: { bg: "#fef3c7", fg: "#d97706" },
  red: { bg: "#fee2e2", fg: "#dc2626" },
  gray: { bg: "#e5e7eb", fg: "#4b5563" },
};

// ---------------------------------------------------------------
// 状态与导航
// ---------------------------------------------------------------
const state = { user: null, page: "dashboard" };

const PAGES = [
  { key: "dashboard", title: "仪表盘", icon: ICONS.dashboard },
  { key: "members", title: "会员管理", icon: ICONS.members },
  { key: "coaches", title: "教练管理", icon: ICONS.coaches },
  { key: "courses", title: "课程管理", icon: ICONS.courses },
  { key: "appointments", title: "预约管理", icon: ICONS.appointments },
  { key: "orders", title: "购课订单", icon: ICONS.orders },
  { key: "reports", title: "统计报表", icon: ICONS.reports },
];

function showLogin() {
  state.user = null;
  $("#app").classList.add("hidden");
  $("#login-view").classList.remove("hidden");
}

function showApp() {
  $("#login-view").classList.add("hidden");
  $("#app").classList.remove("hidden");
  $("#current-user").textContent = state.user;
  renderNav();
  setPage(state.page);
}

function renderNav() {
  $("#nav").innerHTML = PAGES.map(p =>
    `<button class="nav-item ${p.key === state.page ? "active" : ""}" data-page="${p.key}">${p.icon}${p.title}</button>`
  ).join("");
  $("#nav").querySelectorAll(".nav-item").forEach(b =>
    b.addEventListener("click", () => setPage(b.dataset.page)));
}

function setPage(key) {
  state.page = key;
  renderNav();
  const main = $("#main");
  main.innerHTML = "";
  ({ dashboard: renderDashboard, members: renderMembers, coaches: renderCoaches,
     courses: renderCourses, appointments: renderAppointments,
     orders: renderOrders, reports: renderReports }[key])(main);
}

function pageHead(title, desc, toolbar = "") {
  return `<div class="page-head">
    <div><h2>${esc(title)}</h2><div class="desc">${esc(desc)}</div></div>
    <div class="toolbar">${toolbar}</div>
  </div>`;
}

function badge(status) {
  const cls = {
    "正常": "badge-green", "过期": "badge-red", "冻结": "badge-gray",
    "已预约": "badge-blue", "已完成": "badge-green", "已取消": "badge-gray",
  }[status] || "badge-gray";
  return `<span class="badge ${cls}">${esc(status)}</span>`;
}

function tableHTML(columns, rows, actionFn) {
  const head = columns.map(c => `<th>${esc(c.label)}</th>`).join("") + (actionFn ? "<th>操作</th>" : "");
  const body = rows.length ? rows.map(r => {
    const tds = columns.map(c => `<td>${c.render ? c.render(r) : esc(r[c.key])}</td>`).join("");
    return `<tr>${tds}${actionFn ? `<td>${actionFn(r)}</td>` : ""}</tr>`;
  }).join("") : `<tr class="empty-row"><td colspan="${columns.length + 1}">暂无数据</td></tr>`;
  return `<div class="card table-wrap"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}

// ---------------------------------------------------------------
// 仪表盘
// ---------------------------------------------------------------
async function renderDashboard(main) {
  main.innerHTML = pageHead("仪表盘", "健身房核心经营数据一览");
  const d = await api("/api/dashboard");
  const s = d.stats;
  const statCard = (label, value, color, icon) => {
    const c = STAT_COLORS[color];
    return `<div class="stat-card">
      <div class="stat-icon" style="background:${c.bg};color:${c.fg}">${icon}</div>
      <div><div class="stat-label">${label}</div><div class="stat-value">${value}</div></div>
    </div>`;
  };
  const maxRevenue = Math.max(...d.finance.map(f => f.revenue), 1);
  main.innerHTML += `
    <div class="stat-grid">
      ${statCard("会员总数", s.member_total, "teal", ICONS.members)}
      ${statCard("正常会员", s.member_active, "green", ICONS.members)}
      ${statCard("教练人数", s.coach_total, "blue", ICONS.coaches)}
      ${statCard("在授课程", s.course_total, "gray", ICONS.courses)}
      ${statCard("今日预约", s.today_appointments, "amber", ICONS.appointments)}
      ${statCard("本月营收", fmtMoney(s.month_revenue), "red", ICONS.reports)}
    </div>
    <div class="dash-grid">
      <div>
        ${tableHTML(
          [{ key: "member_name", label: "会员" }, { key: "course_name", label: "课程" },
           { key: "coach_name", label: "教练" }, { key: "status", label: "状态", render: r => badge(r.status) }],
          d.today_list)}
        <div class="card card-pad section-gap">
          <div class="card-title">近六个月营收</div>
          ${d.finance.length ? d.finance.map(f => `
            <div class="bar-row">
              <span class="bar-name">${esc(f.month)}</span>
              <div class="bar-track"><div class="bar-fill" style="width:${(f.revenue / maxRevenue * 100).toFixed(1)}%"></div></div>
              <span class="bar-value">${fmtMoney(f.revenue)}</span>
            </div>`).join("") : '<div class="text-muted">暂无营收数据</div>'}
        </div>
      </div>
      <div class="card card-pad">
        <div class="card-title">30 天内到期会员（${d.expiring.length}）</div>
        ${d.expiring.length ? `<table><thead><tr><th>姓名</th><th>到期日</th></tr></thead><tbody>
          ${d.expiring.map(m => `<tr><td>${esc(m.name)}</td><td class="text-muted">${esc(m.expire_date)}</td></tr>`).join("")}
        </tbody></table>` : '<div class="text-muted">暂无即将到期的会员</div>'}
      </div>
    </div>`;
  const todayTitle = main.querySelector(".dash-grid table");
  if (todayTitle) {
    const label = document.createElement("div");
    label.className = "card-title";
    label.style.margin = "0 0 10px 2px";
    label.textContent = "今日课程安排";
    main.querySelector(".dash-grid > div").insertBefore(label, main.querySelector(".dash-grid .card"));
  }
}

// ---------------------------------------------------------------
// 通用 CRUD 页（会员 / 教练 / 课程）
// ---------------------------------------------------------------
const CRUD = {
  members: {
    api: "/api/members", title: "会员管理", desc: "会员档案、会籍有效期与剩余课时管理",
    search: "搜索姓名 / 手机号", addText: "新增会员",
    columns: [
      { key: "id", label: "ID" }, { key: "name", label: "姓名" },
      { key: "gender", label: "性别" }, { key: "phone", label: "手机号" },
      { key: "join_date", label: "入会日期" }, { key: "expire_date", label: "到期日期" },
      { key: "remaining_sessions", label: "剩余课时" },
      { key: "status", label: "状态", render: r => badge(r.status) },
    ],
    fields: [
      { name: "name", label: "姓名", required: true },
      { name: "gender", label: "性别", type: "select", options: ["男", "女"] },
      { name: "phone", label: "手机号", required: true },
      { name: "expire_date", label: "到期日期", type: "date", required: true },
      { name: "remaining_sessions", label: "剩余课时", type: "number", default: 0, min: 0 },
      { name: "status", label: "状态", type: "select", options: ["正常", "冻结"], default: "正常" },
    ],
  },
  coaches: {
    api: "/api/coaches", title: "教练管理", desc: "教练档案与专长方向维护",
    search: "搜索姓名 / 专长", addText: "新增教练",
    columns: [
      { key: "id", label: "ID" }, { key: "name", label: "姓名" },
      { key: "phone", label: "手机号" }, { key: "specialty", label: "专长方向" },
      { key: "hire_date", label: "入职日期" },
    ],
    fields: [
      { name: "name", label: "姓名", required: true },
      { name: "phone", label: "手机号", required: true },
      { name: "specialty", label: "专长方向" },
      { name: "hire_date", label: "入职日期", type: "date", default: new Date().toISOString().slice(0, 10) },
    ],
  },
  courses: {
    api: "/api/courses", title: "课程管理", desc: "课程定价、时长与授课教练安排",
    search: "搜索课程 / 教练", addText: "新增课程",
    columns: [
      { key: "id", label: "ID" }, { key: "name", label: "课程名称" },
      { key: "coach_name", label: "授课教练" },
      { key: "price", label: "单价", render: r => `<span class="text-money">${fmtMoney(r.price)}</span>` },
      { key: "duration_minutes", label: "时长(分钟)" }, { key: "description", label: "简介" },
    ],
    fields: [
      { name: "name", label: "课程名称", required: true },
      { name: "coach_id", label: "授课教练", type: "select", options: [], required: true },
      { name: "price", label: "单价（元）", type: "number", required: true, min: 0, step: "0.01" },
      { name: "duration_minutes", label: "时长（分钟）", type: "number", default: 60, min: 1 },
      { name: "description", label: "课程简介", type: "textarea", full: true },
    ],
  },
};

function renderCrudPage(key) {
  return async function (main) {
    const cfg = CRUD[key];
    main.innerHTML = pageHead(cfg.title, cfg.desc, `
      <input id="kw" placeholder="${cfg.search}">
      <button class="btn btn-ghost" id="search-btn">查询</button>
      <button class="btn" id="add-btn">${ICONS.plus}${cfg.addText}</button>`);
    const kw = $("#kw", main);

    async function load() {
      const rows = await api(cfg.api + (kw.value.trim() ? `?keyword=${encodeURIComponent(kw.value.trim())}` : ""));
      const old = main.querySelector(".table-wrap");
      const html = tableHTML(cfg.columns, rows, r => `
        <button class="btn btn-sm btn-outline-blue" data-edit="${r.id}">编辑</button>
        <button class="btn btn-sm btn-outline-red" data-del="${r.id}">删除</button>`);
      if (old) old.outerHTML = html; else main.insertAdjacentHTML("beforeend", html);
      bindTable(rows);
    }

    function bindTable(rows) {
      main.querySelectorAll("[data-edit]").forEach(b => b.addEventListener("click", async () => {
        const row = rows.find(r => String(r.id) === b.dataset.edit);
        const fields = await resolveFields(cfg);
        openModal("编辑" + cfg.addText.slice(2),
          fields.map(f => formItem(f, row[f.name])).join(""),
          async data => {
            await api(`${cfg.api}/${row.id}`, { method: "PUT", data });
            toast("保存成功");
            load();
          });
      }));
      main.querySelectorAll("[data-del]").forEach(b => b.addEventListener("click", async () => {
        const row = rows.find(r => String(r.id) === b.dataset.del);
        if (!confirm(`确认删除「${row.name}」吗？`)) return;
        try {
          await api(`${cfg.api}/${row.id}`, { method: "DELETE" });
          toast("删除成功");
          load();
        } catch (err) { toast(err.message, false); }
      }));
    }

    $("#search-btn", main).addEventListener("click", load);
    kw.addEventListener("keydown", e => e.key === "Enter" && load());
    $("#add-btn", main).addEventListener("click", async () => {
      const fields = await resolveFields(cfg);
      openModal(cfg.addText, fields.map(f => formItem(f)).join(""), async data => {
        await api(cfg.api, { method: "POST", data });
        toast("新增成功");
        load();
      });
    });
    await load();
  };
}

async function resolveFields(cfg) {
  const fields = cfg.fields.map(f => ({ ...f }));
  const coachField = fields.find(f => f.name === "coach_id");
  if (coachField) {
    const opts = await api("/api/options");
    coachField.options = opts.coaches.map(c => ({ value: c.id, label: `${c.name}（${c.specialty}）` }));
  }
  return fields;
}

const renderMembers = renderCrudPage("members");
const renderCoaches = renderCrudPage("coaches");
const renderCourses = renderCrudPage("courses");

// ---------------------------------------------------------------
// 预约管理
// ---------------------------------------------------------------
async function renderAppointments(main) {
  main.innerHTML = pageHead("预约管理", "预约成功自动扣减课时，取消自动退回（数据库触发器保障一致性）", `
    <input id="kw" placeholder="搜索会员 / 课程">
    <button class="btn btn-ghost" id="search-btn">查询</button>
    <button class="btn" id="add-btn">${ICONS.plus}新建预约</button>`);
  const kw = $("#kw", main);

  async function load() {
    const rows = await api("/api/appointments" + (kw.value.trim() ? `?keyword=${encodeURIComponent(kw.value.trim())}` : ""));
    const html = tableHTML([
      { key: "id", label: "ID" },
      { key: "member_name", label: "会员" },
      { key: "course_name", label: "课程" },
      { key: "coach_name", label: "教练" },
      { key: "appointment_date", label: "上课日期" },
      { key: "status", label: "状态", render: r => badge(r.status) },
    ], rows, r => {
      if (r.status === "已预约") {
        return `<button class="btn btn-sm btn-outline-green" data-done="${r.id}">完成</button>
                <button class="btn btn-sm btn-outline-red" data-cancel="${r.id}">取消</button>`;
      }
      if (r.status === "已取消") {
        return `<button class="btn btn-sm btn-outline-blue" data-restore="${r.id}">恢复</button>
                <button class="btn btn-sm btn-outline-red" data-del="${r.id}">删除</button>`;
      }
      return '<span class="text-muted">—</span>';
    });
    const old = main.querySelector(".table-wrap");
    if (old) old.outerHTML = html; else main.insertAdjacentHTML("beforeend", html);

    main.querySelectorAll("[data-done]").forEach(b => b.addEventListener("click",
      () => setStatus(b.dataset.done, "已完成", "已标记为完成")));
    main.querySelectorAll("[data-cancel]").forEach(b => b.addEventListener("click",
      () => setStatus(b.dataset.cancel, "已取消", "已取消并退回课时")));
    main.querySelectorAll("[data-restore]").forEach(b => b.addEventListener("click",
      () => setStatus(b.dataset.restore, "已预约", "已恢复预约并扣减课时")));
    main.querySelectorAll("[data-del]").forEach(b => b.addEventListener("click", async () => {
      if (!confirm("确认删除该已取消的预约记录吗？")) return;
      try {
        await api(`/api/appointments/${b.dataset.del}`, { method: "DELETE" });
        toast("删除成功");
        load();
      } catch (err) { toast(err.message, false); }
    }));
  }

  async function setStatus(id, status, msg) {
    try {
      await api(`/api/appointments/${id}/status`, { method: "PUT", data: { status } });
      toast(msg);
      load();
    } catch (err) { toast(err.message, false); }
  }

  $("#search-btn", main).addEventListener("click", load);
  kw.addEventListener("keydown", e => e.key === "Enter" && load());
  $("#add-btn", main).addEventListener("click", async () => {
    const opts = await api("/api/options");
    const fields = [
      { name: "member_id", label: "会员", type: "select", required: true, full: true,
        options: opts.members.map(m => ({
          value: m.id,
          label: `${m.name}（${m.status} · 剩余 ${m.remaining_sessions} 课时）`,
        })) },
      { name: "course_id", label: "课程", type: "select", required: true, full: true,
        options: opts.courses.map(c => ({ value: c.id, label: `${c.name}（${c.coach_name} · ${fmtMoney(c.price)}/节）` })) },
      { name: "appointment_date", label: "上课日期", type: "date", required: true,
        default: new Date().toISOString().slice(0, 10) },
    ];
    openModal("新建预约", fields.map(f => formItem(f)).join(""), async data => {
      await api("/api/appointments", { method: "POST", data });
      toast("预约成功，已自动扣减 1 课时");
      load();
    });
  });
  await load();
}

// ---------------------------------------------------------------
// 购课订单
// ---------------------------------------------------------------
async function renderOrders(main) {
  main.innerHTML = pageHead("购课订单", "会员购课营收记录，购课成功自动累加剩余课时", `
    <input id="kw" placeholder="搜索会员 / 课程">
    <button class="btn btn-ghost" id="search-btn">查询</button>
    <button class="btn" id="add-btn">${ICONS.plus}新增订单</button>`);
  const kw = $("#kw", main);

  async function load() {
    const rows = await api("/api/orders" + (kw.value.trim() ? `?keyword=${encodeURIComponent(kw.value.trim())}` : ""));
    const total = rows.reduce((s, r) => s + r.amount, 0);
    const html = tableHTML([
      { key: "id", label: "单号" },
      { key: "member_name", label: "会员" },
      { key: "course_name", label: "课程" },
      { key: "sessions", label: "课时数" },
      { key: "amount", label: "金额", render: r => `<span class="text-money">${fmtMoney(r.amount)}</span>` },
      { key: "created_at", label: "成交时间" },
    ], rows, r => `<button class="btn btn-sm btn-outline-red" data-del="${r.id}">删除</button>`);
    const old = main.querySelector(".table-wrap");
    if (old) old.outerHTML = html; else main.insertAdjacentHTML("beforeend", html);
    const sum = main.querySelector(".order-total");
    if (sum) sum.remove();
    main.querySelector(".table-wrap").insertAdjacentHTML("afterend",
      `<div class="order-total section-gap text-muted">共 ${rows.length} 笔订单，合计 <span class="text-money">${fmtMoney(total)}</span></div>`);
    main.querySelectorAll("[data-del]").forEach(b => b.addEventListener("click", async () => {
      if (!confirm("确认删除该订单吗？（未被消耗的课时将同步回收）")) return;
      try {
        await api(`/api/orders/${b.dataset.del}`, { method: "DELETE" });
        toast("删除成功");
        load();
      } catch (err) { toast(err.message, false); }
    }));
  }

  $("#search-btn", main).addEventListener("click", load);
  kw.addEventListener("keydown", e => e.key === "Enter" && load());
  $("#add-btn", main).addEventListener("click", async () => {
    const opts = await api("/api/options");
    const fields = [
      { name: "member_id", label: "会员", type: "select", required: true,
        options: opts.members.map(m => ({ value: m.id, label: m.name })) },
      { name: "course_id", label: "课程", type: "select", required: true,
        options: opts.courses.map(c => ({ value: c.id, label: `${c.name}（${fmtMoney(c.price)}/节）` })) },
      { name: "sessions", label: "购买课时数", type: "number", required: true, min: 1, default: 10 },
      { name: "amount", label: "成交金额（留空按单价自动计算）", type: "number", min: 0, step: "0.01" },
    ];
    openModal("新增订单", fields.map(f => formItem(f)).join(""), async data => {
      await api("/api/orders", { method: "POST", data });
      toast("订单已创建，课时应自动累加");
      load();
    });
  });
  await load();
}

// ---------------------------------------------------------------
// 统计报表
// ---------------------------------------------------------------
async function renderReports(main) {
  main.innerHTML = pageHead("统计报表", "基于数据库视图的多表连接与聚合分析，秒级出结果");
  const [sales, workload, finance] = await Promise.all([
    api("/api/reports/course-sales"),
    api("/api/reports/coach-workload"),
    api("/api/reports/finance"),
  ]);

  const maxSales = Math.max(...sales.map(r => r.revenue), 1);
  const maxWork = Math.max(...workload.map(r => r.appointment_count), 1);
  const maxFin = Math.max(...finance.months.map(r => r.revenue), 1);

  main.innerHTML += `
    <div class="report-grid">
      <div class="card card-pad">
        <div class="card-title">课程销量统计（视图 v_course_sales）</div>
        ${sales.map(r => `
          <div class="bar-row">
            <span class="bar-name" title="${esc(r.course_name)}">${esc(r.course_name)}</span>
            <div class="bar-track"><div class="bar-fill" style="width:${(r.revenue / maxSales * 100).toFixed(1)}%"></div></div>
            <span class="bar-value">${fmtMoney(r.revenue)}</span>
          </div>`).join("")}
      </div>
      <div class="card table-wrap">
        <table>
          <thead><tr><th>课程</th><th>教练</th><th>单价</th><th>订单数</th><th>售出课时</th><th>营收</th></tr></thead>
          <tbody>${sales.map(r => `<tr>
            <td>${esc(r.course_name)}</td><td>${esc(r.coach_name)}</td>
            <td>${fmtMoney(r.price)}</td><td>${r.order_count}</td>
            <td>${r.sold_sessions}</td><td class="text-money">${fmtMoney(r.revenue)}</td>
          </tr>`).join("")}</tbody>
        </table>
      </div>
      <div class="card card-pad">
        <div class="card-title">教练工作量分析（视图 v_coach_workload）</div>
        ${workload.map(r => `
          <div class="bar-row">
            <span class="bar-name">${esc(r.coach_name)}</span>
            <div class="bar-track"><div class="bar-fill blue" style="width:${(r.appointment_count / maxWork * 100).toFixed(1)}%"></div></div>
            <span class="bar-value">${r.appointment_count} 次</span>
          </div>`).join("")}
      </div>
      <div class="card table-wrap">
        <table>
          <thead><tr><th>教练</th><th>专长</th><th>在授课程</th><th>预约总数</th><th>已完成</th><th>待上课</th></tr></thead>
          <tbody>${workload.map(r => `<tr>
            <td>${esc(r.coach_name)}</td><td>${esc(r.specialty)}</td>
            <td>${r.course_count}</td><td>${r.appointment_count}</td>
            <td>${r.completed_count}</td><td>${r.upcoming_count}</td>
          </tr>`).join("")}</tbody>
        </table>
      </div>
      <div class="card card-pad">
        <div class="card-title">财务月报（视图 v_finance）— 累计营收 <span class="text-money">${fmtMoney(finance.total_revenue)}</span>（${finance.total_orders} 笔）</div>
        ${finance.months.length ? finance.months.map(r => `
          <div class="bar-row">
            <span class="bar-name">${esc(r.month)}</span>
            <div class="bar-track"><div class="bar-fill amber" style="width:${(r.revenue / maxFin * 100).toFixed(1)}%"></div></div>
            <span class="bar-value">${fmtMoney(r.revenue)}</span>
          </div>`).join("") : '<div class="text-muted">暂无营收数据</div>'}
      </div>
      <div class="card table-wrap">
        <table>
          <thead><tr><th>月份</th><th>订单数</th><th>营收</th></tr></thead>
          <tbody>${finance.months.map(r => `<tr>
            <td>${esc(r.month)}</td><td>${r.order_count}</td>
            <td class="text-money">${fmtMoney(r.revenue)}</td>
          </tr>`).join("") || '<tr class="empty-row"><td colspan="3">暂无数据</td></tr>'}</tbody>
        </table>
      </div>
    </div>`;
}

// ---------------------------------------------------------------
// 登录与初始化
// ---------------------------------------------------------------
$("#login-form").addEventListener("submit", async e => {
  e.preventDefault();
  $("#login-error").textContent = "";
  try {
    const res = await api("/api/login", {
      method: "POST",
      data: { username: $("#login-username").value.trim(), password: $("#login-password").value },
    });
    state.user = res.username;
    showApp();
  } catch (err) {
    $("#login-error").textContent = err.message;
  }
});

$("#logout-btn").addEventListener("click", async () => {
  await api("/api/logout", { method: "POST" }).catch(() => {});
  showLogin();
});

(async function init() {
  try {
    const res = await api("/api/me");
    if (res.username) {
      state.user = res.username;
      showApp();
      return;
    }
  } catch (_) { /* 未登录 */ }
  showLogin();
})();
