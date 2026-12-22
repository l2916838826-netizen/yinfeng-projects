"use strict";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const state = {
  user: null,
  options: null,
  page: "dashboard",
  orderPage: 1,
  orders: [],
  masterTab: "customers",
  systemTab: "users",
  controller: null,
  scrollPositions: {},
  pendingOrderKeyword: "",
  pendingOrderStatus: "",
  lastFocus: null,
  modalSubmitting: false,
};

const navConfig = [
  { key: "dashboard", label: "运营看板", icon: "◫", permission: "dashboard", kicker: "OPERATIONS OVERVIEW", title: "运营看板" },
  { key: "orders", label: "订单管理", icon: "▤", permission: "orders", kicker: "ORDER MANAGEMENT", title: "订单管理" },
  { key: "warehouse", label: "仓储作业", icon: "▥", permission: "warehouse", kicker: "WAREHOUSE OPERATIONS", title: "仓储作业" },
  { key: "transport", label: "运输管理", icon: "⇢", permission: "transport", kicker: "TRANSPORTATION", title: "运输管理" },
  { key: "customs", label: "清关合规", icon: "◇", permission: "customs", kicker: "CUSTOMS & COMPLIANCE", title: "清关合规" },
  { key: "tracking", label: "轨迹与异常", icon: "⌁", permission: "tracking", kicker: "TRACKING & EXCEPTIONS", title: "轨迹与异常" },
  { key: "billing", label: "计费结算", icon: "¥", permission: "billing", kicker: "BILLING SETTLEMENT", title: "计费结算" },
  { key: "reports", label: "统计报表", icon: "◔", permission: "reports", kicker: "ANALYTICS", title: "统计报表" },
  { key: "base", label: "基础数据", icon: "▦", permission: "base", kicker: "MASTER DATA", title: "基础数据" },
  { key: "system", label: "系统管理", icon: "⚙", permission: "system", kicker: "SYSTEM ADMIN", title: "系统管理" },
];

const statusOptions = [
  "待校验", "待审核", "已审核", "已集运", "作业中", "已出库",
  "已交运", "运输中", "已签收", "异常处理中", "已取消", "归档结算",
];

async function api(path, options = {}) {
  const config = {
    method: options.method || (options.body ? "POST" : "GET"),
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    signal: options.signal || state.controller?.signal,
  };
  if (options.body !== undefined) {
    config.body = JSON.stringify(options.body);
  }
  let response;
  try {
    response = await fetch(path, config);
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("无法连接服务，请确认后端已启动");
  }
  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();
  if (!response.ok) {
    if (response.status === 401 && path !== "/api/login") {
      showLogin();
    }
    const error = new Error(data.error || `请求失败 (${response.status})`);
    error.details = data.details;
    error.status = response.status;
    throw error;
  }
  return data;
}

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function num(value, digits = 0) {
  const number = Number(value || 0);
  return number.toLocaleString("zh-CN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function money(value) {
  if (value === null || value === undefined) return "无权限";
  return `¥${num(value, 2)}`;
}

function shortDate(value) {
  return value ? String(value).slice(0, 16) : "—";
}

function statusClass(status) {
  if (["已签收", "已放行", "已对账", "已结算", "正常", "启用"].includes(status)) return "green";
  if (["异常处理中", "已取消", "已退单", "有差异", "退回", "丢失", "停用", "派送失败"].includes(status)) return "red";
  if (["待校验", "待审核", "待确认", "待收货", "待生成", "待处理", "草稿"].includes(status)) return "amber";
  if (["运输中", "已交运", "已提交", "查验中", "已出库", "已集运"].includes(status)) return "blue";
  return "";
}

function badge(status) {
  return `<span class="status ${statusClass(status)}">${esc(status || "—")}</span>`;
}

function optionsHTML(items, label, value, selected = "") {
  return items.map((item) => {
    const optionValue = item[value];
    return `<option value="${esc(optionValue)}" ${String(optionValue) === String(selected) ? "selected" : ""}>${esc(item[label])}</option>`;
  }).join("");
}

function formObject(form) {
  return Object.fromEntries(new FormData(form).entries());
}

function toast(message, type = "") {
  const root = $("#toast-root");
  const node = document.createElement("div");
  node.className = `toast ${type}`;
  node.setAttribute("role", type === "error" ? "alert" : "status");
  const text = document.createElement("span");
  text.textContent = message;
  const close = document.createElement("button");
  close.type = "button";
  close.className = "toast-close";
  close.setAttribute("aria-label", "关闭提示");
  close.textContent = "×";
  close.addEventListener("click", () => node.remove());
  node.append(text, close);
  root.append(node);
  setTimeout(() => {
    node.classList.add("leaving");
    setTimeout(() => node.remove(), 220);
  }, type === "error" ? 5200 : 3600);
}

function showError(error) {
  const box = $("#global-error");
  box.replaceChildren();
  const text = document.createElement("span");
  text.textContent = error.message || String(error);
  const close = document.createElement("button");
  close.type = "button";
  close.textContent = "知道了";
  close.addEventListener("click", () => { box.hidden = true; });
  box.append(text, close);
  box.hidden = false;
  clearTimeout(box.hideTimer);
  box.hideTimer = setTimeout(() => { box.hidden = true; }, 8000);
}

function setLoading() {
  $("#content").innerHTML = `
    <div class="skeleton-page" aria-live="polite" aria-busy="true">
      <div class="skeleton-head"><i></i><i></i></div>
      <div class="skeleton-metrics">${Array.from({ length: 4 }, () => `<i></i>`).join("")}</div>
      <div class="skeleton-panel">${Array.from({ length: 6 }, () => `<i></i>`).join("")}</div>
      <span class="sr-only">正在加载业务数据</span>
    </div>`;
}

function closeModal(force = false) {
  const root = $("#modal-root");
  root.hidden = true;
  root.innerHTML = "";
  document.body.classList.remove("modal-open");
  state.modalSubmitting = false;
  const focus = state.lastFocus;
  state.lastFocus = null;
  if (focus && document.body.contains(focus)) setTimeout(() => focus.focus(), 0);
}

function openModal({ title, subtitle = "", body = "", submitLabel = "保存", cancelLabel = "取消", onSubmit = null, wide = false }) {
  const root = $("#modal-root");
  state.lastFocus = document.activeElement;
  root.hidden = false;
  root.innerHTML = `
    <div class="modal ${wide ? "wide" : ""}" role="dialog" aria-modal="true" aria-label="${esc(title)}">
      <form id="modal-form">
        <div class="modal-head">
          <div><h3>${esc(title)}</h3>${subtitle ? `<p>${esc(subtitle)}</p>` : ""}</div>
          <button class="icon-btn" type="button" data-close-modal aria-label="关闭">×</button>
        </div>
        <div class="modal-body">${body}</div>
        <div class="modal-foot">
          <button class="btn" type="button" data-close-modal>${esc(cancelLabel)}</button>
          ${onSubmit ? `<button class="btn primary" type="submit" id="modal-submit">${esc(submitLabel)}</button>` : ""}
        </div>
      </form>
    </div>`;
  document.body.classList.add("modal-open");
  $$("[data-close-modal]", root).forEach((button) => button.addEventListener("click", () => {
    if (!state.modalSubmitting) closeModal();
  }));
  root.addEventListener("click", (event) => {
    if (event.target === root && !state.modalSubmitting) closeModal();
  });
  if (onSubmit) {
    $("#modal-form", root).addEventListener("submit", async (event) => {
      event.preventDefault();
      if (state.modalSubmitting) return;
      state.modalSubmitting = true;
      event.target.dataset.submitting = "true";
      const submit = $("#modal-submit", root);
      submit.disabled = true;
      submit.classList.add("is-loading");
      submit.setAttribute("aria-busy", "true");
      submit.textContent = "处理中…";
      try {
        await onSubmit(formObject(event.target), event.target);
      } catch (error) {
        if (error.name === "AbortError") return;
        toast(error.message, "error");
      } finally {
        state.modalSubmitting = false;
        delete event.target.dataset.submitting;
        if (document.body.contains(submit)) {
          submit.disabled = false;
          submit.classList.remove("is-loading");
          submit.removeAttribute("aria-busy");
          submit.textContent = submitLabel;
        }
      }
    });
  }
  const firstInput = $("input,textarea,select", root);
  if (firstInput) setTimeout(() => firstInput.focus(), 30);
}

async function withBusy(button, task) {
  if (!button || button.disabled || button.dataset.busy === "true") return;
  const original = button.innerHTML;
  button.disabled = true;
  button.dataset.busy = "true";
  button.classList.add("is-loading");
  button.setAttribute("aria-busy", "true");
  try {
    return await task();
  } catch (error) {
    if (error.name !== "AbortError") toast(error.message, "error");
  } finally {
    if (document.body.contains(button)) {
      button.disabled = false;
      delete button.dataset.busy;
      button.classList.remove("is-loading");
      button.removeAttribute("aria-busy");
      button.innerHTML = original;
    }
  }
}

function openConfirm(title, message, onConfirm, label = "确认") {
  openModal({
    title,
    body: `<p style="line-height:1.7;margin:0 0 12px">${esc(message)}</p><div class="subtle-note">该操作会写入操作审计日志。</div>`,
    submitLabel: label,
    onSubmit: async () => {
      await onConfirm();
      closeModal();
    },
  });
}

function renderNav() {
  const permissions = state.user.permissions || [];
  const allowed = navConfig.filter((item) => permissions.includes("*") || permissions.includes(item.permission));
  $("#main-nav").innerHTML = `
    <div class="nav-group">业务工作台</div>
    ${allowed.slice(0, 8).map((item) => `
      <button class="nav-item ${state.page === item.key ? "active" : ""}" data-page="${item.key}">
        <span class="nav-icon">${item.icon}</span><span>${item.label}</span>
      </button>`).join("")}
    ${allowed.some((item) => ["base", "system"].includes(item.key)) ? `<div class="nav-group">配置与安全</div>` : ""}
    ${allowed.filter((item) => ["base", "system"].includes(item.key)).map((item) => `
      <button class="nav-item ${state.page === item.key ? "active" : ""}" data-page="${item.key}">
        <span class="nav-icon">${item.icon}</span><span>${item.label}</span>
      </button>`).join("")}`;
  $$(".nav-item", $("#main-nav")).forEach((button) => {
    button.addEventListener("click", () => {
      setSidebar(false);
      navigate(button.dataset.page);
    });
  });
}

function setSidebar(open) {
  const sidebar = $(".sidebar");
  const backdrop = $("#sidebar-backdrop");
  const toggle = $("#menu-toggle");
  sidebar.classList.toggle("open", open);
  backdrop.hidden = !open;
  toggle?.setAttribute("aria-expanded", String(open));
  document.body.classList.toggle("sidebar-open", open);
}

async function navigate(page) {
  const config = navConfig.find((item) => item.key === page);
  if (!config) return;
  if (state.page && state.page !== page) state.scrollPositions[state.page] = window.scrollY;
  state.controller?.abort();
  const controller = new AbortController();
  state.controller = controller;
  state.page = page;
  renderNav();
  if (page !== "orders" && $("#global-search-input")) $("#global-search-input").value = "";
  $("#page-title").textContent = config.title;
  $("#page-kicker").textContent = config.kicker;
  $("#route-progress").classList.add("active");
  setLoading();
  try {
    await pageRenderers[page]();
    if (state.controller === controller) {
      window.scrollTo({ top: state.scrollPositions[page] || 0, behavior: "instant" });
    }
  } catch (error) {
    if (error.name === "AbortError") return;
    showError(error);
    $("#content").innerHTML = `
      <div class="empty error-state">
        <div><strong>页面加载失败</strong>${esc(error.message)}
          <button class="btn primary" type="button" data-retry-page>重新加载</button>
        </div>
      </div>`;
    $("[data-retry-page]")?.addEventListener("click", () => navigate(page));
  } finally {
    if (state.controller === controller) $("#route-progress").classList.remove("active");
  }
}

function bootApp(user) {
  state.user = user;
  state.controller?.abort();
  state.controller = null;
  state.scrollPositions = {};
  $("#login-view").hidden = true;
  $("#app-view").hidden = false;
  $("#user-name").textContent = user.display_name;
  $("#user-role").textContent = user.role_name;
  $("#user-avatar").textContent = user.display_name.slice(0, 1);
  $("#global-search").hidden = !(user.permissions.includes("*") || user.permissions.includes("orders"));
  const first = navConfig.find((item) => user.permissions.includes("*") || user.permissions.includes(item.permission));
  navigate(first ? first.key : "dashboard");
}

function showLogin() {
  state.controller?.abort();
  state.controller = null;
  state.user = null;
  state.options = null;
  setSidebar(false);
  $("#app-view").hidden = true;
  $("#login-view").hidden = false;
  closeModal(true);
}

async function loginRequest(username, password) {
  const result = await api("/api/login", { body: { username, password } });
  state.user = result.user;
  bootApp(result.user);
}

async function loadOptions(force = false) {
  if (!state.options || force) state.options = await api("/api/options");
  return state.options;
}

function pageHead(title, description, actions = "") {
  return `<div class="page-head"><div><h2>${esc(title)}</h2><p>${esc(description)}</p></div>${actions ? `<div class="page-actions">${actions}</div>` : ""}</div>`;
}

function statsCard(label, value, icon, foot = "", action = null) {
  const tag = action ? "button" : "article";
  const attributes = action
    ? ` type="button" data-goto="${esc(action.page)}" data-status="${esc(action.status || "")}" aria-label="${esc(label)}，点击查看"`
    : "";
  return `
    <${tag} class="metric-card ${action ? "metric-button" : ""}"${attributes}>
      <div class="metric-label"><span>${esc(label)}</span><i>${esc(icon)}</i></div>
      <div class="metric-value">${value}</div>
      <div class="metric-foot"><span>${esc(foot)}</span>${action ? `<em>查看 →</em>` : ""}</div>
    </${tag}>`;
}

function barChart(items, labelKey, valueKey) {
  const max = Math.max(...items.map((item) => Number(item[valueKey] || 0)), 1);
  return `<div class="chart">${items.map((item) => {
    const value = Number(item[valueKey] || 0);
    return `<div class="bar-col">
      <div class="bar" style="height:${Math.max(3, value / max * 82)}%"><span>${num(value)}</span></div>
      <span>${esc(String(item[labelKey]).slice(5))}</span>
    </div>`;
  }).join("")}</div>`;
}

async function renderDashboard() {
  const data = await api("/api/dashboard");
  const stats = data.stats;
  const signedRate = stats.waybill_total ? stats.waybill_signed / stats.waybill_total * 100 : 0;
  $("#content").innerHTML = `
    ${pageHead("运营总览", "从订单进入、仓内流转到运输签收与费用归集，实时掌握当前业务水位。",
      `<a class="btn" href="/api/orders/export">导出订单</a><button class="btn primary" data-go-orders>查看待办订单</button>`)}
    <div class="metric-grid">
      ${statsCard("累计订单", num(stats.order_total), "▤", `当前声明货值 ${money(stats.declared_value ?? 0)}`, { page: "orders" })}
      ${statsCard("待审核", num(stats.pending_review), "◷", "需运营人员确认", { page: "orders", status: "待审核" })}
      ${statsCard("仓内包裹", num(stats.in_warehouse), "▥", `已完成出库 ${num(stats.outbound)}`, { page: "warehouse" })}
      ${statsCard("在途运单", num(stats.in_transit), "⇢", `签收率 ${num(signedRate, 1)}%`, { page: "tracking" })}
      ${statsCard("异常待办", num(stats.open_tickets), "!", "轨迹或申报异常", { page: "tracking" })}
    </div>
    <div class="content-grid">
      <section class="panel">
        <div class="panel-head"><div><h3>近 7 日订单接入</h3><p>按创建日期统计订单量</p></div><span class="status green">实时数据</span></div>
        ${barChart(data.order_trend, "day", "orders")}
      </section>
      <section class="panel">
        <div class="panel-head"><div><h3>流程健康度</h3><p>当前演示数据状态分布</p></div></div>
        <div class="progress-list">
          <div class="progress-row"><div class="row-label"><span>已签收</span><strong>${num(stats.signed)}</strong></div><div class="progress-track"><i style="width:${Math.min(100, stats.signed / Math.max(stats.order_total, 1) * 100)}%"></i></div></div>
          <div class="progress-row"><div class="row-label"><span>仓内作业</span><strong>${num(stats.in_warehouse)}</strong></div><div class="progress-track"><i style="width:${Math.min(100, stats.in_warehouse / Math.max(stats.order_total, 1) * 100)}%"></i></div></div>
          <div class="progress-row"><div class="row-label"><span>待审核</span><strong>${num(stats.pending_review)}</strong></div><div class="progress-track"><i style="width:${Math.min(100, stats.pending_review / Math.max(stats.order_total, 1) * 100)}%;background:var(--amber)"></i></div></div>
          <div class="progress-row"><div class="row-label"><span>异常件</span><strong>${num(stats.abnormal)}</strong></div><div class="progress-track"><i style="width:${Math.min(100, stats.abnormal / Math.max(stats.order_total, 1) * 100)}%;background:var(--red)"></i></div></div>
        </div>
      </section>
    </div>
    <div class="content-grid">
      <section class="panel">
        <div class="panel-head"><div><h3>最近订单</h3><p>最新接入的业务记录</p></div><button class="btn small" data-refresh-dashboard>刷新</button></div>
        <div class="compact-list">${data.recent_orders.map((item) => `
          <button class="compact-row compact-button" type="button" data-order-keyword="${esc(item.order_no)}"><span><strong>${esc(item.order_no)}</strong><span>${esc(item.customer_name)} · ${esc(item.dest_country)}</span></span>${badge(item.status)}</button>`).join("") || `<div class="empty">暂无订单</div>`}</div>
      </section>
      <section class="panel">
        <div class="panel-head"><div><h3>经营概览</h3><p>当前费用明细汇总</p></div></div>
        <div class="kv">
          <dt>应收金额</dt><dd class="amount">${money(stats.revenue)}</dd>
          <dt>应付成本</dt><dd class="amount">${money(stats.cost)}</dd>
          <dt>毛利</dt><dd class="amount" style="color:var(--teal)">${money(stats.profit)}</dd>
          <dt>已签收</dt><dd>${num(stats.signed)} 单</dd>
        </div>
        <div class="subtle-note" style="margin-top:18px">${esc(data.system_note)}</div>
      </section>
    </div>`;
  $("[data-go-orders]", $("#content"))?.addEventListener("click", () => {
    state.pendingOrderStatus = "待审核";
    navigate("orders");
  });
  $("[data-refresh-dashboard]", $("#content"))?.addEventListener("click", (event) => {
    withBusy(event.currentTarget, renderDashboard);
  });
}

function orderFilterValues() {
  return {
    keyword: $("#order-keyword")?.value.trim() || "",
    status: $("#order-status")?.value || "",
  };
}

async function loadOrdersTable(page = state.orderPage) {
  const params = new URLSearchParams(orderFilterValues());
  params.set("page", page);
  params.set("page_size", 20);
  const data = await api(`/api/orders?${params}`);
  state.orderPage = data.page;
  state.orders = data.items;
  const tbody = $("#orders-tbody");
  if (!tbody) return;
  tbody.innerHTML = data.items.map((order) => `
    <tr class="clickable-row" data-order-row="${order.id}" tabindex="0" aria-label="查看订单 ${esc(order.order_no)}">
      <td><input type="checkbox" class="order-select" value="${order.id}" ${["待审核", "已审核"].includes(order.status) ? "" : "disabled"}></td>
      <td><button class="btn small ghost" data-order-detail="${order.id}">${esc(order.order_no)}</button><span class="table-secondary">${esc(order.platform_code)} · ${esc(order.platform_order_no)}</span></td>
      <td>${esc(order.customer_name)}<span class="table-secondary">${esc(order.consignee_name)} · ${esc(order.consignee_city)}</span></td>
      <td>${esc(order.dest_country)}<span class="table-secondary">${esc(order.package_no || "未组批")}</span></td>
      <td>${badge(order.status)}</td>
      <td class="amount">${money(order.declared_total)}</td>
      <td>${esc(shortDate(order.created_at))}</td>
      <td><div class="row-actions">
        ${order.status === "待审核" ? `<button class="btn small primary" data-review="${order.id}" data-action="通过">通过</button><button class="btn small" data-review="${order.id}" data-action="驳回">驳回</button>` : ""}
        ${["异常处理中", "待审核"].includes(order.status) ? `<button class="btn small danger" data-review="${order.id}" data-action="取消">取消</button>` : ""}
        <button class="btn small" data-order-detail="${order.id}">详情</button>
      </div></td>
    </tr>`).join("") || `<tr><td colspan="8"><div class="empty"><div><strong>没有匹配订单</strong>调整筛选条件，或新建一票订单。</div></div></td></tr>`;
  const totalPages = Math.max(1, Math.ceil(data.total / data.page_size));
  $("#order-pagination").innerHTML = `<span>共 ${data.total} 条 · 第 ${data.page} / ${totalPages} 页</span>
    <button class="btn small" data-page-prev ${data.page <= 1 ? "disabled" : ""}>上一页</button>
    <button class="btn small" data-page-next ${data.page >= totalPages ? "disabled" : ""}>下一页</button>`;
  $$("[data-order-detail]", tbody).forEach((button) => button.addEventListener("click", () => showOrderDetail(button.dataset.orderDetail)));
  $$("[data-review]", tbody).forEach((button) => button.addEventListener("click", () => reviewOrder(Number(button.dataset.review), button.dataset.action)));
  $$("[data-order-row]", tbody).forEach((row) => {
    const open = (event) => {
      if (event.target.closest("button,input,a,select,label")) return;
      showOrderDetail(row.dataset.orderRow);
    };
    row.addEventListener("click", open);
    row.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        open(event);
      }
    });
  });
  $("[data-page-prev]")?.addEventListener("click", (event) => withBusy(event.currentTarget, () => loadOrdersTable(state.orderPage - 1)));
  $("[data-page-next]")?.addEventListener("click", (event) => withBusy(event.currentTarget, () => loadOrdersTable(state.orderPage + 1)));
  $("#order-select-all").checked = false;
}

async function renderOrders() {
  const initialKeyword = state.pendingOrderKeyword || "";
  const initialStatus = state.pendingOrderStatus || "";
  state.pendingOrderKeyword = "";
  state.pendingOrderStatus = "";
  $("#content").innerHTML = `
    ${pageHead("订单管理", "统一受理订单，完成校验、审核、异常修正和集运组批。",
      `<a class="btn" href="/api/orders/export">导出 CSV</a><button class="btn" data-import>批量导入</button><button class="btn primary" data-new-order>新建订单</button>`)}
    <div class="toolbar">
      <label>关键字<input id="order-keyword" value="${esc(initialKeyword)}" placeholder="订单号 / 平台单号 / 客户 / 运单号"></label>
      <label>订单状态<select id="order-status"><option value="">全部状态</option>${statusOptions.map((s) => `<option ${s === initialStatus ? "selected" : ""}>${s}</option>`).join("")}</select></label>
      <button class="btn primary" id="order-search">查询</button>
      <button class="btn" id="order-reset">重置</button>
      <span style="flex:1"></span>
      <button class="btn" id="batch-review">批量通过</button>
      <button class="btn primary" id="batch-create">选中订单组批</button>
    </div>
    <section class="panel table-panel">
      <div class="table-wrap"><table>
        <thead><tr><th><input id="order-select-all" type="checkbox" title="选择本页待审核和已审核订单"></th><th>订单 / 平台</th><th>客户 / 收件人</th><th>目的地 / 包裹</th><th>状态</th><th>申报货值</th><th>接入时间</th><th>操作</th></tr></thead>
        <tbody id="orders-tbody"></tbody>
      </table></div>
      <div class="pagination" id="order-pagination"></div>
    </section>`;
  $("[data-new-order]").addEventListener("click", openCreateOrder);
  $("[data-import]").addEventListener("click", openOrderImport);
  $("#order-search").addEventListener("click", (event) => withBusy(event.currentTarget, () => loadOrdersTable(1)));
  $("#order-reset").addEventListener("click", (event) => withBusy(event.currentTarget, async () => {
    $("#order-keyword").value = "";
    $("#order-status").value = "";
    await loadOrdersTable(1);
  }));
  $("#order-keyword").addEventListener("keydown", (event) => {
    if (event.key === "Enter") withBusy($("#order-search"), () => loadOrdersTable(1));
  });
  $("#order-select-all").addEventListener("change", (event) => {
    $$(".order-select:not(:disabled)").forEach((box) => { box.checked = event.target.checked; });
  });
  $("#batch-review").addEventListener("click", batchReview);
  $("#batch-create").addEventListener("click", batchCreate);
  await loadOrdersTable(1);
}

async function openCreateOrder() {
  const options = await loadOptions();
  const customers = options.customers;
  openModal({
    title: "新建跨境订单",
    subtitle: "系统会执行地址、申报要素、禁限运与重复订单校验",
    wide: true,
    submitLabel: "校验并接入",
    body: `<div class="form-grid">
      <label>客户<select name="customer_id" id="order-customer" required>${optionsHTML(customers, "name", "id")}</select></label>
      <label>收件人<select name="consignee_id" id="order-consignee" required></select></label>
      <label>平台代码<input name="platform_code" value="MANUAL" required></label>
      <label>平台订单号<input name="platform_order_no" placeholder="留空则自动生成"></label>
      <label>目的国<input name="dest_country" id="order-country" maxlength="2" required></label>
      <label>渠道<select name="channel_id" id="order-channel">${optionsHTML(options.channels, "name", "id")}</select></label>
      <label>仓库<select name="warehouse_id">${optionsHTML(options.warehouses, "name", "id")}</select></label>
      <label>订单来源<select name="source"><option>客服录入</option><option>平台接口</option><option>文件导入</option></select></label>
      <label class="full">SKU<select name="sku" id="order-sku">${optionsHTML(options.goods, "name_cn", "sku")}</select></label>
      <label>数量<input name="qty" type="number" min="1" value="1" required></label>
      <label>申报单价<input name="declared_price" type="number" min="0" step="0.01"></label>
      <label>申报品名<input name="declared_name"></label>
      <label>HS 编码<input name="hs_code" placeholder="6～10 位数字"></label>
    </div>`,
    onSubmit: async (form) => {
      const goods = options.goods.find((item) => item.sku === form.sku);
      form.customer_id = Number(form.customer_id);
      form.consignee_id = Number(form.consignee_id);
      form.channel_id = Number(form.channel_id);
      form.warehouse_id = Number(form.warehouse_id);
      form.items = [{
        sku: form.sku,
        qty: Number(form.qty),
        declared_price: Number(form.declared_price || goods?.declared_price || 0),
        declared_name: form.declared_name || goods?.name_cn || "",
        hs_code: form.hs_code || goods?.hs_code || "",
      }];
      ["sku", "qty", "declared_price", "declared_name", "hs_code"].forEach((key) => delete form[key]);
      const result = await api("/api/orders", { body: form });
      closeModal();
      toast(`${result.order_no} 已接入：${result.message}`, result.issues.length ? "" : "success");
      await loadOrdersTable(1);
    },
  });
  const refreshConsignees = () => {
    const customerId = Number($("#order-customer").value);
    const items = options.consignees.filter((item) => item.customer_id === customerId);
    $("#order-consignee").innerHTML = optionsHTML(items, "name", "id");
    if (items[0]) $("#order-country").value = items[0].country || "";
  };
  $("#order-customer").addEventListener("change", refreshConsignees);
  $("#order-sku").addEventListener("change", () => {
    const goods = options.goods.find((item) => item.sku === $("#order-sku").value);
    $("[name=declared_price]").value = goods?.declared_price || "";
    $("[name=declared_name]").value = goods?.name_cn || "";
    $("[name=hs_code]").value = goods?.hs_code || "";
  });
  $$("#order-sku option").forEach((option) => {
    if (option.selected) option.dispatchEvent(new Event("change", { bubbles: true }));
  });
  refreshConsignees();
  $("#order-sku").dispatchEvent(new Event("change"));
}

function openOrderImport() {
  const sample = "platform_code,platform_order_no,customer_code,consignee_id,dest_country,channel_code,sku,qty,declared_price,declared_name,hs_code\\nAMAZON,AMZ-2026-001,CUS-SH-001,1,US,US-AIR-STD,SKU-EAR-001,2,35,无线蓝牙耳机,8518300000";
  openModal({
    title: "批量导入订单",
    subtitle: "UTF-8 CSV，每行一条货品；相同平台订单号自动合并明细，逐订单返回成功或失败原因。",
    wide: true,
    submitLabel: "开始导入",
    body: `<label>CSV 内容<textarea name="csv" rows="12" style="font-family:Consolas,monospace;font-size:12px">${esc(sample)}</textarea></label>
      <div class="subtle-note" style="margin-top:12px">CSV 表头：platform_code, platform_order_no, customer_code, consignee_id, dest_country, channel_code, sku, qty, declared_price, declared_name, hs_code</div>`,
    onSubmit: async (form) => {
      const result = await api("/api/orders/import", { body: { csv: form.csv } });
      closeModal();
      toast(`导入完成：成功 ${result.success_count}，失败 ${result.failure_count}`, result.failure_count ? "" : "success");
      if (result.failures?.length) {
        openModal({
          title: "导入失败明细",
          body: `<pre style="white-space:pre-wrap;font-size:12px">${esc(JSON.stringify(result.failures, null, 2))}</pre>`,
        });
      }
      await loadOrdersTable(1);
    },
  });
}

async function showOrderDetail(id) {
  const order = await api(`/api/orders/${id}`);
  openModal({
    title: order.order_no,
    subtitle: `${order.customer_name} · ${order.consignee_name} · ${order.dest_country}`,
    wide: true,
    body: `
      <div class="split">
        <div><dl class="kv">
          <dt>订单状态</dt><dd>${badge(order.status)}</dd>
          <dt>平台订单</dt><dd>${esc(order.platform_code)} / ${esc(order.platform_order_no)}</dd>
          <dt>申报货值</dt><dd>${money(order.declared_total)}</dd>
          <dt>包裹 / 运单</dt><dd>${esc(order.package_no || "—")} / ${esc(order.waybill_no || "—")}</dd>
          <dt>校验说明</dt><dd>${esc(order.validation_message || "校验通过")}</dd>
        </dl></div>
        <div><dl class="kv">
          <dt>收件地址</dt><dd>${esc(order.consignee_name)}，${esc(order.consignee_country)} ${esc(order.consignee_city)}</dd>
          <dt>仓储状态</dt><dd>${esc(order.package_status || "尚未组批")}</dd>
          <dt>实际 / 计费重</dt><dd>${num(order.actual_weight, 3)} / ${num(order.chargeable_weight, 3)} kg</dd>
          <dt>批次</dt><dd>${esc(order.batch_no || "—")}</dd>
        </dl></div>
      </div>
      <h3 style="font-size:14px;margin:22px 0 8px">货品明细</h3>
      <div class="table-wrap"><table><thead><tr><th>SKU</th><th>申报品名</th><th>HS 编码</th><th>数量</th><th>单价</th></tr></thead>
      <tbody>${order.items.map((item) => `<tr><td>${esc(item.sku)}</td><td>${esc(item.declared_name)}</td><td>${esc(item.hs_code)}</td><td>${item.qty}</td><td>${money(item.declared_price)}</td></tr>`).join("")}</tbody></table></div>
      <h3 style="font-size:14px;margin:22px 0 8px">状态留痕</h3>
      <div class="timeline">${order.history.map((item) => `<div class="timeline-row"><i class="timeline-dot"></i><div class="timeline-content"><strong>${esc(item.to_status)}</strong><span>${esc(shortDate(item.created_at))} · ${esc(item.operator)} · ${esc(item.note || item.source)}</span></div></div>`).join("")}</div>`,
  });
}

async function reviewOrder(id, action) {
  if (action === "通过") {
    openConfirm("审核通过订单", "确认该订单信息与申报资料无误，并进入集运组批候选？", async () => {
      await api(`/api/orders/${id}/review`, { body: { action } });
      toast("订单审核通过", "success");
      await loadOrdersTable(state.orderPage);
    });
    return;
  }
  openModal({
    title: `订单${action}`,
    subtitle: `${action}必须记录原因，操作将进入审计日志`,
    submitLabel: `确认${action}`,
    body: `<label>原因说明<textarea name="reason" required placeholder="请填写具体原因"></textarea></label>`,
    onSubmit: async (form) => {
      await api(`/api/orders/${id}/review`, { body: { action, reason: form.reason } });
      closeModal();
      toast(`订单已${action}`);
      await loadOrdersTable(state.orderPage);
    },
  });
}

function selectedOrderIds(statuses) {
  return $$(".order-select:checked:not(:disabled)")
    .map((box) => Number(box.value))
    .filter((id) => {
      const order = state.orders.find((item) => item.id === id);
      return order && statuses.includes(order.status);
    });
}

async function batchReview() {
  const ids = selectedOrderIds(["待审核"]);
  if (!ids.length) return toast("请选择本页待审核订单", "error");
  openConfirm("批量审核通过", `将对 ${ids.length} 票订单执行审核，任何失败项会在操作完成后提示。`, async () => {
    let success = 0;
    const failures = [];
    for (const id of ids) {
      try {
        await api(`/api/orders/${id}/review`, { body: { action: "通过" } });
        success += 1;
      } catch (error) {
        failures.push(error.message);
      }
    }
    toast(`批量审核完成：成功 ${success}，失败 ${failures.length}`, failures.length ? "" : "success");
    await loadOrdersTable(state.orderPage);
  }, "批量通过");
}

async function batchCreate() {
  const ids = selectedOrderIds(["已审核"]);
  if (!ids.length) return toast("请选择已审核订单", "error");
  openConfirm("创建集运批次", `将 ${ids.length} 票订单按客户、目的国、渠道与仓库校验后合并组批，并为每票订单生成包裹编号。`, async () => {
    const result = await api("/api/orders/batch", { body: { order_ids: ids } });
    toast(`批次 ${result.batch_no} 已创建，生成 ${result.package_count} 个包裹`, "success");
    await loadOrdersTable(1);
  }, "确认组批");
}

const packageActionMap = {
  "待收货": ["receive", "扫码收货"],
  "已收货": ["measure", "称重量方"],
  "已称重量方": ["stock", "上架"],
  "已上架": ["pick", "开始拣货"],
  "拣货中": ["pack", "打包确认"],
  "已打包": ["outbound", "出库交接"],
};

async function renderWarehouse() {
  const [packages, inventory] = await Promise.all([
    api("/api/packages"),
    api("/api/inventory"),
  ]);
  $("#content").innerHTML = `
    ${pageHead("仓储作业", "扫码收货、设备计量、上架、拣货、打包与出库交接，每一步均记录操作人与时间。",
      `<button class="btn primary" data-refresh-warehouse>刷新作业台</button>`)}
    <div class="metric-grid" style="grid-template-columns:repeat(4,minmax(0,1fr))">
      ${statsCard("待收货", num(packages.items.filter((p) => p.status === "待收货").length), "▣", "等待入库扫描")}
      ${statsCard("计量 / 上架", num(packages.items.filter((p) => ["已收货", "已称重量方", "已上架"].includes(p.status)).length), "◫", "仓内处理中")}
      ${statsCard("拣货 / 打包", num(packages.items.filter((p) => ["拣货中", "已打包"].includes(p.status)).length), "▥", "待出库")}
      ${statsCard("已出库", num(packages.items.filter((p) => p.status === "已出库").length), "↗", "可生成运单")}
    </div>
    <section class="panel table-panel" style="margin-top:16px">
      <div class="panel-head" style="padding:16px 16px 0"><div><h3>包裹作业队列</h3><p>按包裹编号扫码，状态动作严格顺序流转</p></div></div>
      <div class="table-wrap"><table>
        <thead><tr><th>包裹 / 批次</th><th>客户 / 目的国</th><th>状态</th><th>实际重量</th><th>计费重</th><th>库位</th><th>运单</th><th>操作</th></tr></thead>
        <tbody>${packages.items.map((pkg) => {
          const action = packageActionMap[pkg.status];
          return `<tr>
            <td><span class="table-primary">${esc(pkg.package_no)}</span><span class="table-secondary">${esc(pkg.batch_no)} · ${esc(pkg.order_no)}</span></td>
            <td>${esc(pkg.customer_name)}<span class="table-secondary">${esc(pkg.dest_country)} · ${esc(pkg.channel_code)}</span></td>
            <td>${badge(pkg.status)}</td>
            <td>${num(pkg.actual_weight, 3)} kg</td><td>${num(pkg.chargeable_weight, 3)} kg</td>
            <td>${esc(pkg.location_code || "—")}</td><td>${esc(pkg.waybill_no || "—")}</td>
            <td>${action ? `<button class="btn small primary" data-package-action="${pkg.package_no}" data-action="${action[0]}">${action[1]}</button>` : `<span class="muted">完成</span>`}</td>
          </tr>`;
        }).join("") || `<tr><td colspan="8"><div class="empty"><div><strong>暂无包裹</strong>先在订单管理中审核并创建集运批次。</div></div></td></tr>`}</tbody>
      </table></div>
    </section>
    <section class="panel table-panel" style="margin-top:16px">
      <div class="panel-head" style="padding:16px 16px 0"><div><h3>库存与库位</h3><p>上架增加库存，打包完成时扣减库存</p></div></div>
      <div class="table-wrap"><table><thead><tr><th>SKU</th><th>仓库</th><th>库位</th><th>数量</th><th>更新时间</th></tr></thead>
      <tbody>${inventory.items.map((item) => `<tr><td class="table-primary">${esc(item.sku)}</td><td>${item.warehouse_id}</td><td>${esc(item.location_code)}</td><td>${item.quantity}</td><td>${esc(shortDate(item.updated_at))}</td></tr>`).join("") || `<tr><td colspan="5"><div class="empty">暂无库存记录</div></td></tr>`}</tbody></table></div>
    </section>`;
  $("[data-refresh-warehouse]").addEventListener("click", (event) => withBusy(event.currentTarget, renderWarehouse));
  $$("[data-package-action]").forEach((button) => {
    button.addEventListener("click", () => openPackageAction(button.dataset.packageAction, button.dataset.action));
  });
}

function openPackageAction(packageNo, action) {
  const configs = {
    receive: { title: "扫码收货", body: `<div class="subtle-note">包裹 ${esc(packageNo)} 已通过扫码枪/键盘输入，确认完成收货。</div>`, label: "确认收货" },
    measure: {
      title: "称重量方",
      label: "计算计费重",
      body: `<div class="form-grid"><label>实际重量 (kg)<input name="actual_weight" type="number" min="0.001" step="0.001" required value="1.250"></label><label>长 (cm)<input name="length_cm" type="number" min="0.1" step="0.1" required value="30"></label><label>宽 (cm)<input name="width_cm" type="number" min="0.1" step="0.1" required value="20"></label><label>高 (cm)<input name="height_cm" type="number" min="0.1" step="0.1" required value="10"></label></div><div class="subtle-note" style="margin-top:12px">体积重 = 长 × 宽 × 高 ÷ 渠道体积系数；计费重取实际重与体积重较大值后按渠道规则进位。</div>`,
    },
    stock: {
      title: "上架分配库位",
      label: "确认上架",
      body: `<label>库位编号<input name="location_code" value="A-01" pattern="[A-Z]-[0-9]{2}" required></label>`,
    },
    pick: { title: "生成拣货任务", body: `<div class="subtle-note">系统将包裹状态切换为拣货中，并记录扫码操作人。</div>`, label: "开始拣货" },
    pack: { title: "打包确认", body: `<div class="subtle-note">确认货品扫码校验一致后完成打包，系统同步扣减对应库位库存。</div>`, label: "打包完成" },
    outbound: {
      title: "出库交接",
      label: "确认出库",
      body: `<label>交接人<input name="handover_person" value="${esc(state.user.display_name)}" required></label>`,
    },
  };
  const cfg = configs[action];
  openModal({
    title: cfg.title,
    subtitle: packageNo,
    submitLabel: cfg.label,
    body: cfg.body,
    onSubmit: async (form) => {
      const result = await api(`/api/packages/${encodeURIComponent(packageNo)}/actions`, { body: { action, ...form } });
      closeModal();
      toast(result.detail, "success");
      await renderWarehouse();
    },
  });
}

async function renderTransport() {
  const outbound = await api("/api/packages?status=%E5%B7%B2%E5%87%BA%E5%BA%93");
  const options = await loadOptions();
  $("#content").innerHTML = `
    ${pageHead("运输管理", "按包裹属性过滤渠道，使用参数化运价和时效计算候选渠道，并完成运单取号与面单打印。",
      `<button class="btn primary" data-create-waybill>生成运单</button>`)}
    <div class="split">
      <section class="panel">
        <div class="panel-head"><div><h3>渠道试算</h3><p>输入包裹计量数据，输出计费重、运费、时效和推荐结果</p></div></div>
        <form id="quote-form" class="form-grid">
          <label>目的国<input name="dest_country" maxlength="2" value="US" required></label>
          <label>客户<select name="customer_id">${optionsHTML(options.customers, "name", "id")}</select></label>
          <label>实际重量 (kg)<input name="actual_weight" type="number" min="0.01" step="0.01" value="2.3" required></label>
          <label>长 (cm)<input name="length_cm" type="number" min="0.1" step="0.1" value="35" required></label>
          <label>宽 (cm)<input name="width_cm" type="number" min="0.1" step="0.1" value="22" required></label>
          <label>高 (cm)<input name="height_cm" type="number" min="0.1" step="0.1" value="12" required></label>
          <label>推荐策略<select name="mode"><option>综合评分</option><option>运费优先</option><option>时效优先</option></select></label>
          <label class="full"><span><input type="checkbox" name="remote" value="true" style="width:auto;min-height:0"> 偏远地区附加费</span></label>
          <button class="btn primary full" type="submit">试算候选渠道</button>
        </form>
        <div id="quote-results" class="quote-results"></div>
      </section>
      <section class="panel">
        <div class="panel-head"><div><h3>待生成运单包裹</h3><p>仅已出库包裹可交运</p></div><span class="status green">${outbound.items.length} 件</span></div>
        <div class="compact-list">${outbound.items.map((pkg) => `
          <div class="compact-row"><div><strong>${esc(pkg.package_no)}</strong><span>${esc(pkg.customer_name)} · ${esc(pkg.dest_country)} · ${num(pkg.chargeable_weight, 3)} kg</span></div><button class="btn small" data-waybill-package="${esc(pkg.package_no)}">取号</button></div>`).join("") || `<div class="empty"><div><strong>没有待交运包裹</strong>完成仓储出库后在此生成运单。</div></div>`}</div>
      </section>
    </div>`;
  $("#quote-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = formObject(event.target);
    form.remote = event.target.querySelector("[name=remote]").checked;
    form.customer_id = Number(form.customer_id);
    try {
      const result = await api("/api/transport/quote", { body: form });
      $("#quote-results").innerHTML = result.candidates.map((item) => `
        <article class="quote-card ${item.recommended ? "recommended" : ""}">
          <div><h4>${esc(item.channel_name)} ${item.recommended ? `<span class="status green">推荐</span>` : ""}</h4>
            <div class="quote-meta"><span>${esc(item.channel_code)}</span><span>计费重 ${num(item.chargeable_weight, 3)} kg</span><span>时效 ${item.transit_days} 天</span><span>综合分 ${num(item.overall_score * 100, 1)}</span></div>
          </div><div style="text-align:right"><div class="amount" style="font-size:20px">${money(item.total_amount)}</div><span class="muted" style="font-size:10px">预计成本 ${money(item.estimated_cost)}</span></div>
        </article>`).join("");
    } catch (error) {
      toast(error.message, "error");
    }
  });
  $$("[data-waybill-package]").forEach((button) => {
    button.addEventListener("click", () => openWaybill(button.dataset.waybillPackage, options));
  });
  $("[data-create-waybill]").addEventListener("click", () => {
    if (!outbound.items.length) return toast("没有可交运包裹", "error");
    openWaybill(outbound.items[0].package_no, options);
  });
}

function openWaybill(packageNo, options) {
  openModal({
    title: "生成运单",
    subtitle: "当前使用本地模拟承运商适配器，接口调用会写入监控日志",
    submitLabel: "调用承运商取号",
    body: `<label>包裹编号<input name="package_no" value="${esc(packageNo)}" required></label>
      <label style="margin-top:12px">承运渠道<select name="channel_id">${optionsHTML(options.channels, "name", "id")}</select></label>
      <div class="subtle-note" style="margin-top:12px">系统按幂等规则阻止同一包裹重复取号，返回内容包含运单号、承运商单号与面单路径。</div>`,
    onSubmit: async (form) => {
      form.channel_id = Number(form.channel_id);
      const result = await api("/api/waybills", { body: form });
      closeModal();
      toast(`运单 ${result.waybill_no} 已生成`, "success");
      await renderTransport();
      window.open(result.label_path, "_blank");
    },
  });
}

async function renderCustoms() {
  const data = await api("/api/declarations");
  $("#content").innerHTML = `
    ${pageHead("清关合规", "按申报要素生成报关资料，校验 HS 编码与申报数据，并跟踪海关状态。",
      `<button class="btn primary" data-new-declaration>生成报关资料</button>`)}
    <section class="panel table-panel">
      <div class="table-wrap"><table><thead><tr><th>清关单</th><th>运单 / 订单</th><th>客户</th><th>目的国</th><th>申报价值</th><th>状态</th><th>更新时间</th><th>操作</th></tr></thead>
      <tbody>${data.items.map((item) => `<tr>
        <td class="table-primary">${esc(item.declaration_no)}</td>
        <td>${esc(item.waybill_no)}<span class="table-secondary">${esc(item.order_no)}</span></td>
        <td>${esc(item.customer_name)}</td><td>${esc(item.dest_country)}</td><td>${money(item.declared_value)}</td>
        <td>${badge(item.status)}</td><td>${esc(shortDate(item.updated_at))}</td>
        <td><div class="row-actions"><a class="btn small" target="_blank" href="/api/declarations/${encodeURIComponent(item.waybill_no)}/document">查看单证</a>
        <button class="btn small" data-declaration="${esc(item.declaration_no)}" data-current="${esc(item.status)}">更新状态</button></div></td>
      </tr>`).join("") || `<tr><td colspan="8"><div class="empty"><div><strong>暂无清关单</strong>输入已生成运单号创建报关资料。</div></div></td></tr>`}</tbody></table></div>
    </section>`;
  $("[data-new-declaration]").addEventListener("click", openNewDeclaration);
  $$("[data-declaration]").forEach((button) => {
    button.addEventListener("click", () => openDeclarationStatus(button.dataset.declaration, button.dataset.current));
  });
}

function openNewDeclaration() {
  openModal({
    title: "生成报关资料",
    subtitle: "系统逐项检查 HS 编码、申报品名、数量与价值",
    submitLabel: "校验并生成",
    body: `<label>运单号<input name="waybill_no" placeholder="例如 YUN20261104000001" required></label>
      <div class="subtle-note" style="margin-top:12px">当前演示数据中可从轨迹页面复制一个运单号。申报资料生成后，可在列表中查看与打印。</div>`,
    onSubmit: async (form) => {
      const result = await api(`/api/waybills/${encodeURIComponent(form.waybill_no)}/declaration`, { body: {} });
      closeModal();
      toast(`${result.declaration_no} ${result.duplicate ? "已存在" : "生成成功"}`, "success");
      await renderCustoms();
    },
  });
}

function openDeclarationStatus(declarationNo, current) {
  openModal({
    title: "更新清关状态",
    subtitle: `清关单 ${declarationNo}`,
    submitLabel: "保存状态",
    body: `<label>状态<select name="status">${["资料已生成", "已提交", "查验中", "已放行", "已退单"].map((status) => `<option ${status === current ? "selected" : ""}>${status}</option>`).join("")}</select></label>
      <label style="margin-top:12px">退单原因 / 附件路径<textarea name="reject_reason" placeholder="退单时必填"></textarea></label>`,
    onSubmit: async (form) => {
      await api(`/api/declarations/${encodeURIComponent(declarationNo)}`, { method: "PUT", body: form });
      closeModal();
      toast("清关状态已更新", "success");
      await renderCustoms();
    },
  });
}

async function renderTracking() {
  const [tracking, tickets] = await Promise.all([
    api("/api/tracking"),
    api("/api/tickets"),
  ]);
  $("#content").innerHTML = `
    ${pageHead("轨迹与异常", "归一化多承运商节点，抓取模拟轨迹并基于时长阈值自动生成异常工单。",
      `<button class="btn" data-detect-exceptions>运行异常识别</button><button class="btn primary" data-add-track>补录轨迹</button>`)}
    <section class="panel table-panel">
      <div class="panel-head" style="padding:16px 16px 0"><div><h3>运单轨迹</h3><p>节点去重后按时间倒序展示</p></div><span class="status">${tracking.items.length} 票</span></div>
      <div class="table-wrap"><table><thead><tr><th>运单号</th><th>订单 / 客户</th><th>渠道</th><th>运单状态</th><th>最新节点</th><th>最新时间</th><th>操作</th></tr></thead>
      <tbody>${tracking.items.map((item) => `<tr>
        <td class="table-primary">${esc(item.waybill_no)}</td><td>${esc(item.order_no)}<span class="table-secondary">${esc(item.customer_name)}</span></td>
        <td>${esc(item.channel_name)}</td><td>${badge(item.status)}</td><td>${esc(item.latest_node || "尚未抓取")}</td>
        <td>${esc(shortDate(item.latest_time))}</td>
        <td><div class="row-actions"><button class="btn small" data-track-detail="${esc(item.waybill_no)}">轨迹详情</button><button class="btn small primary" data-sync-track="${esc(item.waybill_no)}">同步</button></div></td>
      </tr>`).join("") || `<tr><td colspan="7"><div class="empty"><div><strong>暂无运单</strong>请先完成出库与运单生成。</div></div></td></tr>`}</tbody></table></div>
    </section>
    <section class="panel table-panel" style="margin-top:16px">
      <div class="panel-head" style="padding:16px 16px 0"><div><h3>客服工单</h3><p>异常识别与清关退单会自动进入待办</p></div><span class="status amber">${tickets.items.filter((x) => x.status !== "已关闭").length} 个待办</span></div>
      <div class="table-wrap"><table><thead><tr><th>工单号</th><th>类别</th><th>标题</th><th>运单</th><th>状态</th><th>处理人</th><th>创建时间</th><th>操作</th></tr></thead>
      <tbody>${tickets.items.map((item) => `<tr><td class="table-primary">${esc(item.ticket_no)}</td><td>${esc(item.category)}</td><td>${esc(item.title)}</td><td>${esc(item.waybill_no || "—")}</td><td>${badge(item.status)}</td><td>${esc(item.assignee || "未分派")}</td><td>${esc(shortDate(item.created_at))}</td><td><button class="btn small" data-ticket='${esc(JSON.stringify(item))}'>处理</button></td></tr>`).join("") || `<tr><td colspan="8"><div class="empty">暂无工单</div></td></tr>`}</tbody></table></div>
    </section>`;
  $("[data-detect-exceptions]").addEventListener("click", (event) => withBusy(event.currentTarget, async () => {
    const result = await api("/api/tracking/detect-exceptions", { body: {} });
    toast(`识别 ${result.findings.length} 个异常，自动创建 ${result.created_tickets} 个工单`, "success");
    await renderTracking();
  }));
  $("[data-add-track]").addEventListener("click", openAddTrack);
  $$("[data-sync-track]").forEach((button) => button.addEventListener("click", () => withBusy(button, async () => {
      const result = await api(`/api/tracking/${encodeURIComponent(button.dataset.syncTrack)}/sync`, { body: {} });
      toast(result.duplicate ? "运单已处于终态" : `同步节点：${result.node_code}`, "success");
      await renderTracking();
  })));
  $$("[data-track-detail]").forEach((button) => button.addEventListener("click", () => showTracking(button.dataset.trackDetail)));
  $$("[data-ticket]").forEach((button) => button.addEventListener("click", () => openTicket(JSON.parse(button.dataset.ticket))));
}

function openAddTrack() {
  openModal({
    title: "补录归一化轨迹",
    subtitle: "手动补录会记录来源，重复节点由数据库唯一约束过滤",
    submitLabel: "写入轨迹",
    body: `<div class="form-grid"><label>运单号<input name="waybill_no" required></label><label>节点<select name="node_code">${operationsTrackNodes().map((node) => `<option>${node}</option>`).join("")}</select></label><label>节点时间<input name="node_time" type="datetime-local"></label><label>原始描述<input name="raw_desc" placeholder="承运商原始节点"></label></div>`,
    onSubmit: async (form) => {
      if (form.node_time) form.node_time = form.node_time.replace("T", " ") + ":00";
      await api(`/api/tracking/${encodeURIComponent(form.waybill_no)}/nodes`, { body: form });
      closeModal();
      toast("轨迹节点已写入", "success");
      await renderTracking();
    },
  });
}

function operationsTrackNodes() {
  return ["已揽收", "已上网", "干线运输", "到达目的国", "清关中", "派送中", "派送失败", "已签收", "退回", "丢失"];
}

async function showTracking(waybillNo) {
  const data = await api(`/api/tracking/${encodeURIComponent(waybillNo)}`);
  openModal({
    title: data.waybill_no,
    subtitle: `${data.customer_name} · ${data.channel_name}`,
    wide: true,
    body: `<div class="split"><div><dl class="kv"><dt>订单号</dt><dd>${esc(data.order_no)}</dd><dt>运单状态</dt><dd>${badge(data.status)}</dd><dt>承运商单号</dt><dd>${esc(data.carrier_no)}</dd><dt>打印次数</dt><dd>${data.printed_count}</dd></dl></div><div><a class="btn" target="_blank" href="${esc(data.label_path)}">打开面单</a> <button class="btn" onclick="printWaybillPrompt('${esc(data.waybill_no)}')">登记打印</button></div></div>
      <h3 style="font-size:14px;margin:22px 0 10px">归一化轨迹</h3>
      <div class="timeline">${data.tracks.map((track) => `<div class="timeline-row"><i class="timeline-dot"></i><div class="timeline-content"><strong>${esc(track.node_code)}</strong><span>${esc(track.node_time)} · ${esc(track.raw_desc)} · ${esc(track.source)}</span></div></div>`).join("") || `<div class="empty">尚未抓取轨迹节点</div>`}</div>`,
  });
}

window.printWaybillPrompt = (waybillNo) => {
  const reason = window.prompt("首次打印可留空；补打请填写原因：", "");
  if (reason === null) return;
  api(`/api/waybills/${encodeURIComponent(waybillNo)}/print`, { body: { reason } })
    .then(() => { toast("打印记录已登记", "success"); closeModal(); })
    .catch((error) => toast(error.message, "error"));
};

function openTicket(ticket) {
  openModal({
    title: ticket.ticket_no,
    subtitle: ticket.title,
    submitLabel: "保存工单",
    body: `<div class="subtle-note">${esc(ticket.description)}</div>
      <div class="form-grid" style="margin-top:14px"><label>状态<select name="status">${["待处理", "处理中", "已关闭"].map((status) => `<option ${status === ticket.status ? "selected" : ""}>${status}</option>`).join("")}</select></label><label>处理人<input name="assignee" value="${esc(ticket.assignee || "")}"></label><label class="full">处理结果<textarea name="resolution">${esc(ticket.resolution || "")}</textarea></label></div>`,
    onSubmit: async (form) => {
      await api(`/api/tickets/${ticket.id}`, { method: "PUT", body: form });
      closeModal();
      toast("工单已更新", "success");
      await renderTracking();
    },
  });
}

async function renderBilling() {
  const [fees, bills] = await Promise.all([api("/api/fees"), api("/api/bills")]);
  const revenue = fees.items.filter((x) => x.direction === 1).reduce((sum, x) => sum + Number(x.amount), 0);
  const payable = fees.items.filter((x) => x.direction === 2).reduce((sum, x) => sum + Number(x.amount), 0);
  $("#content").innerHTML = `
    ${pageHead("计费结算", "按计费重、首重续重与附加费规则生成费用明细，按周期汇总应收/应付账单并锁定对账。",
      `<button class="btn" data-calc-fee>计算包裹费用</button><button class="btn primary" data-new-bill>生成账单</button>`)}
    <div class="metric-grid" style="grid-template-columns:repeat(4,minmax(0,1fr))">
      ${statsCard("应收费用", money(revenue), "¥", `${fees.items.filter((x) => x.direction === 1).length} 条明细`)}
      ${statsCard("应付成本", money(payable), "↘", `${fees.items.filter((x) => x.direction === 2).length} 条明细`)}
      ${statsCard("未出账明细", num(fees.items.filter((x) => !x.bill_id).length), "◷", "可在生成账单时汇总")}
      ${statsCard("账单数量", num(bills.items.length), "▤", `已锁定 ${bills.items.filter((x) => x.locked).length}`)}
    </div>
    <section class="panel table-panel" style="margin-top:16px">
      <div class="panel-head" style="padding:16px 16px 0"><div><h3>账单列表</h3><p>确认后锁定，后续调整须通过差异审批流程</p></div></div>
      <div class="table-wrap"><table><thead><tr><th>账单号</th><th>对象</th><th>周期</th><th>金额</th><th>状态</th><th>明细</th><th>操作</th></tr></thead>
      <tbody>${bills.items.map((bill) => `<tr>
        <td class="table-primary">${esc(bill.bill_no)}</td><td>${esc(bill.owner_name)}<span class="table-secondary">${bill.owner_type === 1 ? "应收客户" : "应付承运商"}</span></td>
        <td>${esc(bill.period)}</td><td class="amount">${money(bill.total_amount)}</td><td>${badge(bill.status)}</td><td>${bill.fee_count}</td>
        <td><div class="row-actions"><button class="btn small" data-bill-detail="${esc(bill.bill_no)}">详情</button>${!bill.locked && bill.status === "待确认" ? `<button class="btn small primary" data-bill-confirm="${esc(bill.bill_no)}">确认锁定</button>` : ""}<a class="btn small" href="/api/bills/${encodeURIComponent(bill.bill_no)}/export">导出</a></div></td>
      </tr>`).join("") || `<tr><td colspan="7"><div class="empty"><div><strong>暂无账单</strong>先计算包裹费用，再按周期生成账单。</div></div></td></tr>`}</tbody></table></div>
    </section>
    <section class="panel table-panel" style="margin-top:16px">
      <div class="panel-head" style="padding:16px 16px 0"><div><h3>费用明细</h3><p>方向 1 为应收，方向 2 为应付成本</p></div></div>
      <div class="table-wrap"><table><thead><tr><th>业务单号</th><th>客户</th><th>渠道</th><th>费用项</th><th>方向</th><th>金额</th><th>账单</th><th>时间</th></tr></thead>
      <tbody>${fees.items.map((fee) => `<tr><td class="table-primary">${esc(fee.biz_no)}</td><td>${esc(fee.customer_name || "—")}</td><td>${esc(fee.channel_name || "—")}</td><td>${esc(fee.fee_item)}</td><td>${fee.direction === 1 ? badge("应收") : badge("应付")}</td><td class="amount">${money(fee.amount)}</td><td>${esc(fee.bill_no || "未出账")}</td><td>${esc(shortDate(fee.created_at))}</td></tr>`).join("") || `<tr><td colspan="8"><div class="empty">暂无费用明细</div></td></tr>`}</tbody></table></div>
    </section>`;
  $("[data-calc-fee]").addEventListener("click", openCalcFee);
  $("[data-new-bill]").addEventListener("click", () => openGenerateBill());
  $$("[data-bill-confirm]").forEach((button) => button.addEventListener("click", () => {
    openConfirm("确认并锁定账单", `账单 ${button.dataset.billConfirm} 确认后将禁止直接修改，调整须走差异审批。`, async () => {
      await api(`/api/bills/${encodeURIComponent(button.dataset.billConfirm)}/confirm`, { body: {} });
      toast("账单已确认锁定", "success");
      await renderBilling();
    }, "确认锁定");
  }));
  $$("[data-bill-detail]").forEach((button) => button.addEventListener("click", () => showBill(button.dataset.billDetail)));
}

function openCalcFee() {
  openModal({
    title: "计算包裹应收与应付",
    subtitle: "按当前客户折扣、渠道运价、燃油附加费与预计成本生成明细",
    submitLabel: "开始计费",
    body: `<label>包裹编号<input name="package_no" required></label><div class="subtle-note" style="margin-top:12px">仅已出库且尚未计费的包裹可提交，重复提交会被幂等规则拦截。</div>`,
    onSubmit: async (form) => {
      const result = await api(`/api/fees/${encodeURIComponent(form.package_no)}/calculate`, { body: {} });
      closeModal();
      toast(result.duplicate ? "该包裹已完成计费" : `费用计算完成：${result.items.length} 条明细`, "success");
      await renderBilling();
    },
  });
}

async function openGenerateBill() {
  const options = await loadOptions();
  const customerOptions = optionsHTML(options.customers, "name", "id");
  const channelOptions = optionsHTML(options.channels, "name", "id");
  openModal({
    title: "生成应收 / 应付账单",
    subtitle: "汇总指定对象和月份内未出账的费用明细",
    submitLabel: "生成账单",
    body: `<div class="form-grid"><label>账单类型<select name="owner_type" id="bill-owner-type"><option value="1">应收客户账单</option><option value="2">应付承运商账单</option></select></label><label>对象<select name="owner_id" id="bill-owner-id">${customerOptions}</select></label><label class="full">结算周期<input name="period" type="month" value="${new Date().toISOString().slice(0, 7)}" required></label></div>`,
    onSubmit: async (form) => {
      form.owner_type = Number(form.owner_type);
      form.owner_id = Number(form.owner_id);
      const result = await api("/api/bills", { body: form });
      closeModal();
      toast(`${result.bill_no} 已生成，共 ${result.fee_count} 条明细`, "success");
      await renderBilling();
    },
  });
  $("#bill-owner-type").addEventListener("change", () => {
    $("#bill-owner-id").innerHTML = $("#bill-owner-type").value === "1" ? customerOptions : channelOptions;
  });
}

async function showBill(billNo) {
  const bill = await api(`/api/bills/${encodeURIComponent(billNo)}`);
  openModal({
    title: bill.bill_no,
    subtitle: `${bill.owner_name} · ${bill.period} · ${bill.status}`,
    wide: true,
    body: `<div class="split"><div><dl class="kv"><dt>账单总额</dt><dd class="amount">${money(bill.total_amount)}</dd><dt>锁定状态</dt><dd>${bill.locked ? "已锁定" : "未锁定"}</dd><dt>费用明细</dt><dd>${bill.fees.length} 条</dd></dl></div><div class="page-actions"><a class="btn" href="/api/bills/${encodeURIComponent(bill.bill_no)}/export">导出 CSV</a>${bill.locked ? `<button class="btn" data-add-diff>登记差异</button>` : ""}</div></div>
      <div class="table-wrap" style="margin-top:18px"><table><thead><tr><th>业务单号</th><th>费用项</th><th>方向</th><th>金额</th></tr></thead><tbody>${bill.fees.map((fee) => `<tr><td>${esc(fee.biz_no)}</td><td>${esc(fee.fee_item)}</td><td>${fee.direction === 1 ? "应收" : "应付"}</td><td class="amount">${money(fee.amount)}</td></tr>`).join("")}</tbody></table></div>
      <h3 style="font-size:14px;margin:22px 0 8px">对账差异</h3>
      <div class="compact-list">${bill.differences.map((diff) => `<div class="compact-row"><div><strong>${money(diff.diff_amount)} · ${esc(diff.reason)}</strong><span>${esc(diff.status)} · ${esc(diff.created_by)}</span></div>${diff.status === "待审批" ? `<div class="row-actions"><button class="btn small primary" data-diff-resolve="${diff.id}" data-approved="true">通过</button><button class="btn small danger" data-diff-resolve="${diff.id}" data-approved="false">驳回</button></div>` : ""}</div>`).join("") || `<div class="empty">暂无差异</div>`}</div>`,
  });
  $("[data-add-diff]")?.addEventListener("click", () => {
    closeModal();
    openModal({
      title: "登记对账差异",
      subtitle: bill.bill_no,
      submitLabel: "提交审批",
      body: `<div class="form-grid"><label>差异金额<input name="diff_amount" type="number" step="0.01" value="0" required></label><label class="full">差异原因<textarea name="reason" required></textarea></label></div>`,
      onSubmit: async (form) => {
        await api(`/api/bills/${encodeURIComponent(bill.bill_no)}/differences`, { body: form });
        closeModal();
        toast("差异已提交审批", "success");
        await renderBilling();
      },
    });
  });
  $$("[data-diff-resolve]").forEach((button) => button.addEventListener("click", () => {
    openConfirm("审批对账差异", "确认记录本次审批结果？", async () => {
      await api(`/api/bill-differences/${button.dataset.diffResolve}/resolve`, {
        method: "PUT",
        body: { approved: button.dataset.approved === "true", result: "财务复核完成" },
      });
      toast("差异审批完成", "success");
      await renderBilling();
    }, "确认审批");
  }));
}

async function renderReports() {
  const data = await api("/api/reports/overview");
  const totalRevenue = data.by_channel.reduce((sum, row) => sum + Number(row.revenue), 0);
  const totalCost = data.by_channel.reduce((sum, row) => sum + Number(row.cost), 0);
  $("#content").innerHTML = `
    ${pageHead("统计报表", "按渠道、客户与目的国分析业务量、收入、成本、毛利与时效。",
      `<button class="btn" data-refresh-report>刷新报表</button>`)}
    <div class="metric-grid" style="grid-template-columns:repeat(4,minmax(0,1fr))">
      ${statsCard("渠道收入", money(totalRevenue), "¥", "已计费应收汇总")}
      ${statsCard("渠道成本", money(totalCost), "↘", "承运商预计成本")}
      ${statsCard("毛利润", money(totalRevenue - totalCost), "↗", `毛利率 ${num(totalRevenue ? (totalRevenue - totalCost) / totalRevenue * 100 : 0, 1)}%`)}
      ${statsCard("覆盖目的国", num(data.by_country.length), "◎", "当前订单目的国")}
    </div>
    <div class="split" style="margin-top:16px">
      <section class="panel"><div class="panel-head"><div><h3>渠道经营分析</h3><p>收入、成本和利润</p></div></div>
        <div class="table-wrap"><table><thead><tr><th>渠道</th><th>订单</th><th>收入</th><th>成本</th><th>毛利</th></tr></thead><tbody>${data.by_channel.map((row) => `<tr><td class="table-primary">${esc(row.channel_name)}</td><td>${row.order_count}</td><td>${money(row.revenue)}</td><td>${money(row.cost)}</td><td class="amount" style="color:var(--teal)">${money(row.profit)}</td></tr>`).join("")}</tbody></table></div>
      </section>
      <section class="panel"><div class="panel-head"><div><h3>客户贡献</h3><p>订单量与已计费收入</p></div></div>
        <div class="table-wrap"><table><thead><tr><th>客户</th><th>订单</th><th>申报货值</th><th>收入</th></tr></thead><tbody>${data.by_customer.map((row) => `<tr><td class="table-primary">${esc(row.name)}</td><td>${row.order_count}</td><td>${money(row.declared_value)}</td><td>${money(row.revenue)}</td></tr>`).join("")}</tbody></table></div>
      </section>
    </div>
    <div class="split" style="margin-top:16px">
      <section class="panel"><div class="panel-head"><div><h3>目的国订单分布</h3><p>订单量和申报货值</p></div></div>
        ${data.by_country.length ? barChart(data.by_country, "dest_country", "order_count") : `<div class="empty">暂无数据</div>`}
      </section>
      <section class="panel"><div class="panel-head"><div><h3>渠道时效</h3><p>按渠道与目的国聚合</p></div></div>
        <div class="table-wrap"><table><thead><tr><th>渠道</th><th>目的国</th><th>运单</th><th>平均上网</th><th>平均全程</th><th>超期率</th></tr></thead><tbody>${data.timeliness.map((row) => `<tr><td>${esc(row.channel_name)}</td><td>${esc(row.dest_country)}</td><td>${row.waybill_count}</td><td>${row.avg_online_hours ?? "—"} h</td><td>${row.avg_total_hours ?? "—"} h</td><td>${num(row.overdue_rate, 1)}%</td></tr>`).join("") || `<tr><td colspan="6"><div class="empty">暂无足够轨迹</div></td></tr>`}</tbody></table></div>
      </section>
    </div>`;
  $("[data-refresh-report]").addEventListener("click", (event) => withBusy(event.currentTarget, renderReports));
}

const masterMeta = {
  customers: {
    title: "客户档案",
    columns: [["code", "客户编码"], ["name", "客户名称"], ["country", "国别"], ["currency", "结算币种"], ["credit_days", "账期(天)"], ["discount_rate", "折扣率"], ["status", "状态"]],
    fields: [["code", "客户编码", "text"], ["name", "客户名称", "text"], ["country", "国别代码", "text", "CN"], ["currency", "结算币种", "text", "CNY"], ["credit_days", "账期(天)", "number", "30"], ["discount_rate", "折扣率", "number", "1"], ["status", "状态", "select", "启用", ["启用", "停用"]]],
  },
  consignees: {
    title: "收件人",
    columns: [["name", "姓名"], ["phone", "电话"], ["country", "国家"], ["city", "城市"], ["postcode", "邮编"], ["address", "地址"], ["status", "状态"]],
    fields: [["customer_id", "所属客户", "customer"], ["name", "姓名", "text"], ["phone", "电话", "text"], ["email", "邮箱", "text"], ["country", "国家代码", "text", "US"], ["state", "州/省", "text"], ["city", "城市", "text"], ["postcode", "邮编", "text"], ["address", "地址", "textarea"], ["is_default", "默认地址", "number", "0"], ["status", "状态", "select", "启用", ["启用", "停用"]]],
  },
  goods: {
    title: "货品与 SKU",
    columns: [["sku", "SKU"], ["name_cn", "中文品名"], ["name_en", "英文品名"], ["hs_code", "HS 编码"], ["unit_weight", "单件重量"], ["declared_price", "申报单价"], ["status", "状态"]],
    fields: [["sku", "SKU", "text"], ["name_cn", "中文品名", "text"], ["name_en", "英文品名", "text"], ["material", "材质", "text"], ["usage_desc", "用途", "text"], ["brand", "品牌", "text"], ["unit_weight", "单件重量(kg)", "number", "0"], ["declared_price", "申报单价", "number", "0"], ["hs_code", "HS 编码", "text"], ["unit", "单位", "text", "件"], ["restricted_countries", "禁运国家(逗号分隔)", "text"], ["status", "状态", "select", "启用", ["启用", "停用"]]],
  },
  warehouses: {
    title: "仓库与口岸",
    columns: [["code", "仓库编码"], ["name", "名称"], ["city", "城市"], ["port", "出口口岸"], ["status", "状态"]],
    fields: [["code", "仓库编码", "text"], ["name", "名称", "text"], ["city", "城市", "text"], ["address", "地址", "textarea"], ["port", "出口口岸", "text"], ["status", "状态", "select", "启用", ["启用", "停用"]]],
  },
  channels: {
    title: "承运商与渠道",
    columns: [["code", "渠道代码"], ["carrier_name", "承运商"], ["name", "渠道名称"], ["countries", "可发国家"], ["transit_days", "时效(天)"], ["on_time_rate", "准时率"], ["status", "状态"]],
    fields: [["code", "渠道代码", "text"], ["carrier_code", "承运商代码", "text"], ["carrier_name", "承运商名称", "text"], ["name", "渠道名称", "text"], ["countries", "可发国家(逗号分隔)", "text"], ["min_weight", "最小重量", "number", "0"], ["max_weight", "最大重量", "number", "30"], ["max_length", "最大长度", "number", "120"], ["volume_factor", "体积系数", "number", "5000"], ["rounding_rule", "进位规则", "select", "ceil_0.5", ["ceil_0.1", "ceil_0.5", "round_0.5"]], ["min_chargeable", "最低计费重", "number", "0.5"], ["transit_days", "承诺时效(天)", "number", "7"], ["on_time_rate", "准时率", "number", "0.95"], ["status", "状态", "select", "启用", ["启用", "停用"]]],
  },
  rates: {
    title: "运价规则",
    columns: [["channel_code", "渠道"], ["country", "国家"], ["first_weight", "首重"], ["first_price", "首重价"], ["add_step", "续重单位"], ["add_price", "续重价"], ["effective_date", "生效日期"], ["status", "状态"]],
    fields: [["channel_id", "渠道", "channel"], ["country", "目的国", "text"], ["first_weight", "首重(kg)", "number", "0.5"], ["first_price", "首重价格", "number", "45"], ["add_step", "续重单位(kg)", "number", "0.1"], ["add_price", "续重价格", "number", "6"], ["min_chargeable", "最低计费重", "number", "0.5"], ["rounding_rule", "进位规则", "select", "ceil_0.5", ["ceil_0.1", "ceil_0.5", "round_0.5"]], ["fuel_rate", "燃油费率", "number", "0.08"], ["remote_fee", "偏远附加费", "number", "12"], ["overweight_fee", "超重附加费", "number", "20"], ["currency", "币种", "text", "CNY"], ["discount_rate", "折扣率", "number", "0.95"], ["effective_date", "生效日期", "date", new Date().toISOString().slice(0, 10)], ["status", "状态", "select", "启用", ["启用", "停用"]]],
  },
};

async function renderBase() {
  const meta = masterMeta[state.masterTab];
  const data = await api(`/api/master/${state.masterTab}`);
  $("#content").innerHTML = `
    ${pageHead("基础数据", "维护全系统共享的主数据；已被业务引用的数据通过逻辑停用保留历史关联。",
      `<button class="btn primary" data-master-new>新增${esc(meta.title)}</button>`)}
    <div class="tabs">${Object.entries(masterMeta).map(([key, item]) => `<button class="tab ${state.masterTab === key ? "active" : ""}" data-master-tab="${key}">${item.title}</button>`).join("")}</div>
    <section class="panel table-panel">
      <div class="table-wrap"><table><thead><tr>${meta.columns.map(([, label]) => `<th>${esc(label)}</th>`).join("")}<th>操作</th></tr></thead>
      <tbody>${data.items.map((item) => `<tr>${meta.columns.map(([key]) => `<td>${key === "status" ? badge(item[key]) : esc(item[key] ?? "—")}</td>`).join("")}<td><div class="row-actions"><button class="btn small" data-master-edit="${item.id}">编辑</button><button class="btn small ${item.status === "启用" ? "danger" : ""}" data-master-toggle="${item.id}">${item.status === "启用" ? "停用" : "启用"}</button></div></td></tr>`).join("") || `<tr><td colspan="${meta.columns.length + 1}"><div class="empty">暂无数据</div></td></tr>`}</tbody></table></div>
    </section>`;
  $$("[data-master-tab]").forEach((button) => button.addEventListener("click", () => {
    state.masterTab = button.dataset.masterTab;
    renderBase();
  }));
  $("[data-master-new]").addEventListener("click", () => openMasterForm(null, data.items));
  $$("[data-master-edit]").forEach((button) => button.addEventListener("click", () => {
    const item = data.items.find((row) => row.id === Number(button.dataset.masterEdit));
    openMasterForm(item, data.items);
  }));
  $$("[data-master-toggle]").forEach((button) => button.addEventListener("click", () => {
    openConfirm("变更资料状态", "停用后不能用于新业务，但已引用记录仍保留。", async () => {
      await api(`/api/master/${state.masterTab}/${button.dataset.masterToggle}/toggle`, { body: {} });
      toast("状态已更新", "success");
      await renderBase();
    }, "确认变更");
  }));
}

async function openMasterForm(item, items) {
  const meta = masterMeta[state.masterTab];
  const options = await loadOptions();
  const body = meta.fields.map(([name, label, type, defaultValue, choices]) => {
    const value = item?.[name] ?? defaultValue ?? "";
    if (type === "select") {
      return `<label>${esc(label)}<select name="${name}">${choices.map((choice) => `<option ${choice === value ? "selected" : ""}>${esc(choice)}</option>`).join("")}</select></label>`;
    }
    if (type === "textarea") {
      return `<label class="full">${esc(label)}<textarea name="${name}">${esc(value)}</textarea></label>`;
    }
    if (type === "customer") {
      return `<label>${esc(label)}<select name="${name}">${optionsHTML(options.customers, "name", "id", value)}</select></label>`;
    }
    if (type === "channel") {
      return `<label>${esc(label)}<select name="${name}">${optionsHTML(options.channels, "name", "id", value)}</select></label>`;
    }
    return `<label>${esc(label)}<input name="${name}" type="${type}" value="${esc(value)}" ${["number", "date"].includes(type) ? 'step="any"' : ""}></label>`;
  }).join("");
  openModal({
    title: `${item ? "编辑" : "新增"}${meta.title}`,
    submitLabel: item ? "保存修改" : "创建",
    wide: true,
    body: `<div class="form-grid">${body}</div>`,
    onSubmit: async (form) => {
      ["customer_id", "channel_id"].forEach((key) => {
        if (key in form && form[key] !== "") form[key] = Number(form[key]);
      });
      const path = `/api/master/${state.masterTab}${item ? `/${item.id}` : ""}`;
      await api(path, { method: item ? "PUT" : "POST", body: form });
      closeModal();
      toast(`${meta.title}已保存`, "success");
      await renderBase();
    },
  });
}

async function renderSystem() {
  const tabs = [["users", "用户与权限"], ["params", "系统参数"], ["logs", "审计日志"], ["interfaces", "接口监控"], ["backup", "备份与完整性"]];
  let body = "";
  if (state.systemTab === "users") body = await systemUsersHTML();
  if (state.systemTab === "params") body = await systemParamsHTML();
  if (state.systemTab === "logs") body = await systemLogsHTML();
  if (state.systemTab === "interfaces") body = await systemInterfacesHTML();
  if (state.systemTab === "backup") body = await systemBackupHTML();
  $("#content").innerHTML = `
    ${pageHead("系统管理", "按最小权限原则维护账号，配置业务参数，审计关键操作并执行数据备份。")}
    <div class="tabs">${tabs.map(([key, label]) => `<button class="tab ${state.systemTab === key ? "active" : ""}" data-system-tab="${key}">${label}</button>`).join("")}</div>
    <div id="system-body">${body}</div>`;
  $$("[data-system-tab]").forEach((button) => button.addEventListener("click", () => {
    state.systemTab = button.dataset.systemTab;
    renderSystem();
  }));
  bindSystemEvents();
}

async function systemUsersHTML() {
  const [users, roles] = await Promise.all([api("/api/system/users"), api("/api/system/roles")]);
  state.systemRoles = roles.items;
  return `<section class="panel table-panel"><div class="panel-head" style="padding:16px 16px 0"><div><h3>用户账号</h3><p>密码使用 PBKDF2 加盐散列，连续五次失败锁定 15 分钟</p></div><button class="btn primary" data-new-user>新增用户</button></div>
    <div class="table-wrap"><table><thead><tr><th>登录名</th><th>姓名 / 部门</th><th>角色</th><th>绑定客户</th><th>状态</th><th>最近登录</th><th>操作</th></tr></thead>
    <tbody>${users.items.map((item) => `<tr><td class="table-primary">${esc(item.username)}</td><td>${esc(item.display_name)}<span class="table-secondary">${esc(item.department)} · ${esc(item.position)}</span></td><td>${esc(item.role_name)}</td><td>${esc(item.customer_name || "—")}</td><td>${badge(item.status)}</td><td>${esc(shortDate(item.last_login))}</td><td><div class="row-actions"><button class="btn small" data-edit-user='${esc(JSON.stringify(item))}'>编辑</button><button class="btn small" data-reset-user="${item.id}" data-username="${esc(item.username)}">重置密码</button></div></td></tr>`).join("")}</tbody></table></div></section>`;
}

async function systemParamsHTML() {
  const data = await api("/api/system/params");
  return `<section class="panel"><div class="panel-head"><div><h3>业务参数</h3><p>修改即时生效，异常阈值用于自动识别规则</p></div></div><div class="table-wrap"><table><thead><tr><th>参数</th><th>说明</th><th>当前值</th><th>更新人</th><th>操作</th></tr></thead><tbody>${data.items.map((item) => `<tr><td class="table-primary">${esc(item.param_key)}</td><td>${esc(item.description)}</td><td><input data-param-value="${esc(item.param_key)}" value="${esc(item.param_value)}" style="max-width:150px"></td><td>${esc(item.updated_by || "—")}</td><td><button class="btn small" data-save-param="${esc(item.param_key)}">保存</button></td></tr>`).join("")}</tbody></table></div></section>`;
}

async function systemLogsHTML() {
  const data = await api("/api/system/logs");
  return `<div class="toolbar"><label>关键字<input id="log-keyword" placeholder="用户 / 动作 / 业务编号"></label><button class="btn" id="log-search">检索</button><a class="btn" href="/api/system/logs/export">导出审计日志</a></div>
    <section class="panel table-panel"><div class="table-wrap"><table><thead><tr><th>时间</th><th>操作人</th><th>模块</th><th>动作</th><th>业务编号</th><th>变更摘要</th><th>IP</th></tr></thead><tbody id="log-rows">${data.items.map((item) => `<tr><td>${esc(shortDate(item.created_at))}</td><td>${esc(item.operator)}</td><td>${esc(item.module)}</td><td>${esc(item.action)}</td><td>${esc(item.biz_no)}</td><td style="max-width:400px;white-space:normal">${esc(item.before_after)}</td><td>${esc(item.ip)}</td></tr>`).join("")}</tbody></table></div></section>`;
}

async function systemInterfacesHTML() {
  const [logs, monitor] = await Promise.all([
    api("/api/system/interface-logs"),
    api("/api/system/interface-monitor"),
  ]);
  return `<div class="cards-grid">${monitor.items.map((item) => `<div class="mini-card"><h4>${esc(item.interface_code)}</h4><dl class="kv"><dt>调用次数</dt><dd>${item.total}</dd><dt>成功率</dt><dd>${num(item.success_rate, 2)}%</dd><dt>平均耗时</dt><dd>${num(item.avg_duration_ms, 1)} ms</dd></dl></div>`).join("") || `<div class="empty">暂无接口调用</div>`}</div>
    <section class="panel table-panel" style="margin-top:16px"><div class="table-wrap"><table><thead><tr><th>时间</th><th>接口</th><th>方向</th><th>业务单号</th><th>结果</th><th>耗时</th><th>响应摘要</th></tr></thead><tbody>${logs.items.map((item) => `<tr><td>${esc(shortDate(item.created_at))}</td><td>${esc(item.interface_code)}</td><td>${esc(item.direction)}</td><td>${esc(item.biz_no)}</td><td>${badge(item.result)}</td><td>${item.duration_ms} ms</td><td style="max-width:320px;white-space:normal">${esc(item.response_summary)}</td></tr>`).join("")}</tbody></table></div></section>`;
}

async function systemBackupHTML() {
  const [backups, integrity] = await Promise.all([
    api("/api/system/backups"),
    api("/api/system/integrity"),
  ]);
  return `<div class="split"><section class="panel"><div class="panel-head"><div><h3>数据库备份</h3><p>${esc(backups.directory)}</p></div><button class="btn primary" data-create-backup>立即备份</button></div>
    <div class="compact-list">${backups.items.map((item) => `<div class="compact-row"><div><strong>${esc(item.file)}</strong><span>${esc(item.created_at)} · ${num(item.size_bytes / 1024, 1)} KB</span></div><span class="status green">可恢复</span></div>`).join("") || `<div class="empty">暂无备份</div>`}</div>
    <div class="subtle-note" style="margin-top:14px">恢复操作须停止服务后使用 SQLite 工具执行，生产部署时应接入每日定时任务并保留至少 30 天。</div></section>
    <section class="panel"><div class="panel-head"><div><h3>数据完整性</h3><p>关键业务关联快速核验</p></div><span class="status ${integrity.ok ? "green" : "red"}">${integrity.ok ? "检查通过" : "存在异常"}</span></div>
    <dl class="kv">${Object.entries(integrity.counts).map(([key, value]) => `<dt>${esc(key)}</dt><dd>${num(value)}</dd>`).join("")}${Object.entries(integrity.checks).map(([key, value]) => `<dt>${esc(key)}</dt><dd style="color:${value ? "var(--red)" : "var(--teal)"}">${value}</dd>`).join("")}</dl></section></div>`;
}

function bindSystemEvents() {
  $("[data-new-user]")?.addEventListener("click", () => openUserForm(null));
  $$("[data-edit-user]").forEach((button) => button.addEventListener("click", () => openUserForm(JSON.parse(button.dataset.editUser))));
  $$("[data-reset-user]").forEach((button) => button.addEventListener("click", () => openResetPassword(button.dataset.resetUser, button.dataset.username)));
  $$("[data-save-param]").forEach((button) => button.addEventListener("click", () => withBusy(button, async () => {
    const key = button.dataset.saveParam;
    const value = $(`[data-param-value="${CSS.escape(key)}"]`).value;
      await api(`/api/system/params/${encodeURIComponent(key)}`, { method: "PUT", body: { value } });
      toast(`${key} 已更新`, "success");
  })));
  $("#log-search")?.addEventListener("click", (event) => withBusy(event.currentTarget, async () => {
    const data = await api(`/api/system/logs?keyword=${encodeURIComponent($("#log-keyword").value)}`);
    $("#log-rows").innerHTML = data.items.map((item) => `<tr><td>${esc(shortDate(item.created_at))}</td><td>${esc(item.operator)}</td><td>${esc(item.module)}</td><td>${esc(item.action)}</td><td>${esc(item.biz_no)}</td><td style="max-width:400px;white-space:normal">${esc(item.before_after)}</td><td>${esc(item.ip)}</td></tr>`).join("");
  }));
  $("[data-create-backup]")?.addEventListener("click", (event) => withBusy(event.currentTarget, async () => {
      const result = await api("/api/system/backup", { body: {} });
      toast(`备份已创建：${result.file}`, "success");
      await renderSystem();
  }));
}

async function openUserForm(item) {
  const options = await loadOptions();
  openModal({
    title: item ? "编辑系统用户" : "新增系统用户",
    submitLabel: item ? "保存修改" : "创建用户",
    body: `<div class="form-grid">
      <label>登录名<input name="username" value="${esc(item?.username || "")}" ${item ? "disabled" : ""} required></label>
      <label>姓名<input name="display_name" value="${esc(item?.display_name || "")}" required></label>
      <label>部门<input name="department" value="${esc(item?.department || "")}"></label>
      <label>岗位<input name="position" value="${esc(item?.position || "")}"></label>
      <label>角色<select name="role_id">${optionsHTML(state.systemRoles || [], "name", "id", item?.role_id)}</select></label>
      <label>绑定客户<select name="customer_id"><option value="">非客户账号</option>${optionsHTML(options.customers, "name", "id", item?.customer_id || "")}</select></label>
      ${item ? `<label>状态<select name="status">${["启用", "停用"].map((x) => `<option ${x === item.status ? "selected" : ""}>${x}</option>`).join("")}</select></label>` : `<label>初始密码<input name="password" type="password" required placeholder="至少 8 位，含字母和数字"></label>`}
    </div>`,
    onSubmit: async (form) => {
      form.role_id = Number(form.role_id);
      form.customer_id = form.customer_id ? Number(form.customer_id) : null;
      if (item) {
        delete form.username;
        await api(`/api/system/users/${item.id}`, { method: "PUT", body: form });
      } else {
        await api("/api/system/users", { body: form });
      }
      closeModal();
      toast("用户信息已保存", "success");
      await renderSystem();
    },
  });
}

function openResetPassword(id, username) {
  openModal({
    title: "重置用户密码",
    subtitle: username,
    submitLabel: "重置密码",
    body: `<label>新密码<input name="password" type="password" required placeholder="至少 8 位，含字母和数字"></label><div class="subtle-note" style="margin-top:12px">重置后该用户全部已有会话立即失效。</div>`,
    onSubmit: async (form) => {
      await api(`/api/system/users/${id}/reset-password`, { body: form });
      closeModal();
      toast("密码已重置", "success");
    },
  });
}

const pageRenderers = {
  dashboard: renderDashboard,
  orders: renderOrders,
  warehouse: renderWarehouse,
  transport: renderTransport,
  customs: renderCustoms,
  tracking: renderTracking,
  billing: renderBilling,
  reports: renderReports,
  base: renderBase,
  system: renderSystem,
};

$("#login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = formObject(event.target);
  const submit = $("button[type=submit]", event.target);
  $("#login-error").hidden = true;
  submit.disabled = true;
  submit.classList.add("is-loading");
  submit.textContent = "正在验证…";
  try {
    await loginRequest(form.username, form.password);
  } catch (error) {
    $("#login-error").textContent = error.message;
    $("#login-error").hidden = false;
  } finally {
    submit.disabled = false;
    submit.classList.remove("is-loading");
    submit.innerHTML = "进入系统 <span>→</span>";
  }
});

$$("[data-account]").forEach((button) => button.addEventListener("click", () => {
  const [username, password] = button.dataset.account.split("|");
  $("[name=username]", $("#login-form")).value = username;
  $("[name=password]", $("#login-form")).value = password;
}));

$("#logout-btn").addEventListener("click", async () => {
  await withBusy($("#logout-btn"), async () => {
    try { await api("/api/logout", { body: {} }); } catch (_) { /* 会话失效同样退出 */ }
    showLogin();
  });
});

$("#menu-toggle").addEventListener("click", () => setSidebar(!$(".sidebar").classList.contains("open")));
$("#sidebar-backdrop").addEventListener("click", () => setSidebar(false));
$("#user-menu").addEventListener("click", () => toast(`${state.user.display_name} · ${state.user.role_name} · 数据范围：${state.user.data_scope}`));

$("#global-search").addEventListener("submit", (event) => {
  event.preventDefault();
  if (!state.user) return;
  const keyword = $("#global-search-input").value.trim();
  state.pendingOrderKeyword = keyword;
  state.pendingOrderStatus = "";
  navigate("orders");
  $("#global-search-input").blur();
});

$("#shortcut-help").addEventListener("click", openShortcutHelp);

$("#content").addEventListener("click", (event) => {
  if (!state.user) return;
  const goto = event.target.closest("[data-goto]");
  if (goto) {
    state.pendingOrderStatus = goto.dataset.status || "";
    navigate(goto.dataset.goto);
    return;
  }
  const order = event.target.closest("[data-order-keyword]");
  if (order) {
    state.pendingOrderKeyword = order.dataset.orderKeyword;
    state.pendingOrderStatus = "";
    navigate("orders");
  }
});

function openShortcutHelp() {
  openModal({
    title: "键盘快捷键",
    subtitle: "高频操作可以直接用键盘完成",
    body: `
      <div class="shortcut-list">
        <div><kbd>/</kbd><span>聚焦全局订单搜索</span></div>
        <div><kbd>Ctrl</kbd><kbd>K</kbd><span>聚焦全局订单搜索</span></div>
        <div><kbd>Esc</kbd><span>关闭弹窗、移动端侧栏或错误提示</span></div>
        <div><kbd>Alt</kbd><kbd>1</kbd><span>打开第一个有权限的菜单，数字依次递增</span></div>
        <div><kbd>Enter</kbd><span>在订单表格中打开当前行详情</span></div>
      </div>`,
  });
}

document.addEventListener("keydown", (event) => {
  const modal = $("#modal-root");
  const active = document.activeElement;
  const typing = active && ["INPUT", "TEXTAREA", "SELECT"].includes(active.tagName);
  if (event.key === "Escape") {
    if (!modal.hidden && !state.modalSubmitting) closeModal();
    else if ($(".sidebar").classList.contains("open")) setSidebar(false);
    else if (!$("#global-error").hidden) $("#global-error").hidden = true;
    else if (typing) active.blur();
    return;
  }
  if (!modal.hidden && event.key === "Tab") {
    const focusable = $$('button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),a[href],[tabindex]:not([tabindex="-1"])', modal);
    if (!focusable.length) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && active === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && active === last) {
      event.preventDefault();
      first.focus();
    }
    return;
  }
  if (!state.user || !modal.hidden) return;
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    $("#global-search-input")?.focus();
    return;
  }
  if (event.key === "/" && !typing) {
    event.preventDefault();
    $("#global-search-input")?.focus();
    return;
  }
  if (event.key === "?" && !typing) {
    event.preventDefault();
    openShortcutHelp();
    return;
  }
  if (event.altKey && /^[1-9]$/.test(event.key)) {
    const allowed = navConfig.filter((item) => state.user.permissions.includes("*") || state.user.permissions.includes(item.permission));
    const target = allowed[Number(event.key) - 1];
    if (target) {
      event.preventDefault();
      navigate(target.key);
    }
  }
});

window.addEventListener("resize", () => {
  if (window.innerWidth > 850) setSidebar(false);
});

setInterval(() => {
  $("#current-time").textContent = new Date().toLocaleString("zh-CN", { hour12: false });
}, 1000);
$("#current-time").textContent = new Date().toLocaleString("zh-CN", { hour12: false });

(async function init() {
  try {
    const result = await api("/api/me");
    if (result.user) bootApp(result.user);
    else showLogin();
  } catch (_) {
    showLogin();
  }
})();
