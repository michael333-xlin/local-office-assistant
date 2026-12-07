/* 共用外壳：侧栏（导航、对话记录、服务状态）、收起与抽屉、页面切换动画。
   在 <aside id="sb"> 之后同步加载，侧栏在首次绘制前就已生成。 */
(function () {
  var root = document.documentElement, page = document.body.getAttribute("data-page") || "";
  var sb = document.getElementById("sb"), main = document.getElementById("main");
  function $(id) { return document.getElementById(id); }
  function esc(s) { var d = document.createElement("div"); d.textContent = s == null ? "" : s; return d.innerHTML; }

  try { if (localStorage.getItem("oa_side_folded")) root.classList.add("sb-folded"); } catch (e) {}
  if (!("CSSViewTransitionRule" in window)) root.classList.add("no-vt");

  function ico(d, w) {
    return '<svg width="' + (w || 18) + '" height="' + (w || 18) + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">' + d + "</svg>";
  }
  var I = {
    logo: ico('<rect x="4" y="4" width="6.5" height="6.5" rx="1.8"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.8"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.8"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.8"/>', 15),
    fold: '<span class="sb-fold-ico" style="display:grid">' + ico('<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16M15.5 10l-2 2 2 2"/>') + "</span>",
    menu: ico('<path d="M4 7h16M4 12h16M4 17h10"/>'),
    neu: '<svg width="18" height="18" viewBox="0 0 24 24"><path fill="currentColor" d="M12 3a8.5 8.5 0 0 0-7.4 12.7L3.3 20.3a.6.6 0 0 0 .75.75l4.6-1.3A8.5 8.5 0 1 0 12 3z"/><circle cx="8.3" cy="11.6" r="1.25" fill="#fff"/><circle cx="12" cy="11.6" r="1.25" fill="#fff"/><circle cx="15.7" cy="11.6" r="1.25" fill="#fff"/></svg>',
    star: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"><path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z"/></svg>',
    mem: ico('<path d="M12 3.5l1.9 4.6 4.6 1.9-4.6 1.9L12 16.5l-1.9-4.6L5.5 10l4.6-1.9z"/><path d="M18.5 15.5l.8 1.9 1.9.8-1.9.8-.8 1.9-.8-1.9-1.9-.8 1.9-.8z"/>'),
    tools: ico('<rect x="3" y="3" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="2"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2"/>'),
    gear: ico('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>', 15)
  };
  var inTools = page === "tools" || page === "translate" || page === "spec";

  sb.className = "sb";
  sb.innerHTML =
    '<div class="sb-top"><a class="sb-brand" href="chat"><span class="sb-logo">' + I.logo + '</span><span class="sb-label">办公助手</span></a>' +
    '<button type="button" class="sb-ib sb-fold" id="sbFold" title="收起侧栏" aria-label="收起侧栏">' + I.fold + "</button></div>" +
    '<nav class="sb-nav">' +
    '<a class="sb-it sb-new" id="sideNewBtn" href="chat" data-tip="新对话" aria-label="新对话">' + I.neu + '<span class="sb-label">新对话</span></a>' +
    '<a class="sb-it' + (inTools ? " on" : "") + '" href="tools" data-tip="工具箱" aria-label="工具箱">' + I.tools + '<span class="sb-label">工具箱</span></a>' +
    '<a class="sb-it' + (page === "memory" ? " on" : "") + '" href="memory" data-tip="记忆" aria-label="记忆">' + I.mem + '<span class="sb-label">记忆</span></a>' +
    "</nav>" +
    '<div class="sb-sec" title="对话只保存在本机浏览器">对话记录</div>' +
    '<div class="sb-list" id="convList"></div>' +
    '<div class="sb-foot" title="数据仅在内网处理"><span class="sb-dot" id="sbDot"></span><span class="sb-model" id="sbModel">内网运行</span>' +
    '<a class="sb-ib" href="admin" title="资料库管理" aria-label="资料库管理">' + I.gear + "</a></div>";

  var mask = document.createElement("div");
  mask.className = "sb-mask"; mask.id = "sbMask";
  sb.parentNode.insertBefore(mask, sb.nextSibling);
  if (main) {
    var ob = document.createElement("button");
    ob.type = "button"; ob.className = "sb-open"; ob.id = "sbOpen"; ob.setAttribute("aria-label", "打开侧栏"); ob.innerHTML = I.menu;
    main.insertBefore(ob, main.firstChild);
    ob.onclick = function () { sb.classList.add("open"); mask.classList.add("open"); };
  }
  function closeDrawer() { sb.classList.remove("open"); mask.classList.remove("open"); }
  mask.onclick = closeDrawer;
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeDrawer(); });
  // 只在收起成图标栏时显示悬停提示
  function syncTips() {
    var f = root.classList.contains("sb-folded");
    Array.prototype.forEach.call(sb.querySelectorAll("[data-tip]"), function (a) {
      if (f) a.title = a.getAttribute("data-tip"); else a.removeAttribute("title");
    });
  }
  $("sbFold").onclick = function () {
    var f = !root.classList.contains("sb-folded");
    root.classList.toggle("sb-folded", f);
    try { localStorage.setItem("oa_side_folded", f ? "1" : ""); } catch (e) {}
    syncTips();
  };
  syncTips();
  // 新对话：其他页面先清掉“当前对话”，再进入 AI 助手（AI 助手页自己处理）
  $("sideNewBtn").addEventListener("click", function () {
    if (page !== "chat") { try { sessionStorage.removeItem("oa_cur"); } catch (e) {} }
  });

  window.OA = { closeDrawer: closeDrawer };

  // ---------- 对话记录：AI 助手以外的页面只读显示，点击回到该对话 ----------
  if (page !== "chat") {
    var listEl = $("convList");
    var db = null, convs = [];
    var load = new Promise(function (res) {
      if (!window.indexedDB) return res(null);
      var r = indexedDB.open("oa_chat", 1);
      r.onupgradeneeded = function () { r.result.createObjectStore("convs", { keyPath: "id" }); };
      r.onerror = function () { res(null); };
      r.onsuccess = function () {
        db = r.result;
        try {
          var q = r.result.transaction("convs", "readonly").objectStore("convs").getAll();
          q.onsuccess = function () { res(q.result); }; q.onerror = function () { res(null); };
        } catch (e) { res(null); }
      };
    }).then(function (list) {
      if (list) return list;
      try { return JSON.parse(localStorage.getItem("oa_convs") || "[]"); } catch (e) { return []; }
    });
    function save(c) {
      try { db.transaction("convs", "readwrite").objectStore("convs").put(c); return; } catch (e) {}
      try { localStorage.setItem("oa_convs", JSON.stringify(convs)); } catch (e) {}
    }
    function draw() {
      var s = convs.slice().sort(function (a, b) { return (b.updated || 0) - (a.updated || 0); });
      var pinned = s.filter(function (c) { return c.pinned; }), rest = s.filter(function (c) { return !c.pinned; });
      function item(c) {
        return '<div class="ci" data-id="' + esc(c.id) + '"><span class="ci-t">' + esc(c.title) + '</span><button type="button" class="ci-star' + (c.pinned ? " on" : "") +
          '" data-star aria-label="' + (c.pinned ? "取消置顶" : "置顶") + '">' + I.star + '</button><span class="ci-gap"></span></div>';
      }
      var h = "";
      if (pinned.length) h += '<div class="side-g">置顶</div>' + pinned.map(item).join("");
      if (rest.length) h += (pinned.length ? '<div class="side-g">最近</div>' : "") + rest.map(item).join("");
      listEl.innerHTML = h || '<div class="side-empty">还没有对话</div>';
    }
    load.then(function (list) { convs = list || []; draw(); });
    window.OA.convs = load.then(function () { return convs; });
    listEl.addEventListener("click", function (e) {
      var row = e.target.closest(".ci");
      if (!row) return;
      if (e.target.closest("[data-star]")) {
        var c = convs.filter(function (x) { return x.id === row.dataset.id; })[0];
        if (c) { c.pinned = !c.pinned; save(c); draw(); }
        return;
      }
      try { sessionStorage.setItem("oa_cur", row.dataset.id); } catch (err) {}
      location.href = "chat";
    });
  }

  // ---------- 服务状态与模型名 ----------
  fetch("api/health").then(function (r) { return r.json(); }).then(function (j) {
    var ok = j.ollama && j.model_found;
    $("sbDot").className = "sb-dot " + (ok ? "ok" : "err");
    $("sbDot").title = ok ? "AI 服务正常" : j.ollama ? "未找到模型，请联系 IT" : "AI 服务未启动";
    if (!ok) $("sbModel").textContent = $("sbDot").title;
  }).catch(function () { $("sbDot").className = "sb-dot err"; $("sbModel").textContent = "无法连接服务"; });
  fetch("api/modes").then(function (r) { return r.json(); }).then(function (j) {
    if ($("sbDot").className.indexOf("err") < 0 && j.model) $("sbModel").textContent = j.model;
    if (window.OAMem && j.memory) OAMem.setConfig(j.memory);
  }).catch(function () {});
})();

