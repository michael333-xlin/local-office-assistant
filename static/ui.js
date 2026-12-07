/* 共用外壳：侧栏（导航、对话记录、服务状态）、收起与抽屉、页面切换动画。
   在 <aside id="sb"> 之后同步加载，侧栏在首次绘制前就已生成。 */
(function () {
  var root = document.documentElement, page = document.body.getAttribute("data-page") || "";
  var sb = document.getElementById("sb"), main = document.getElementById("main");
  function $(id) { return document.getElementById(id); }
  // 转义 HTML 特殊字符（含引号，放进属性值里也安全）。模型输出、文档内容、文件名、导入数据等外来内容拼进 HTML 前都要经过这里
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return ESC_MAP[c]; }); }
  var ESC_MAP = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

  try { if (localStorage.getItem("oa_side_folded")) root.classList.add("sb-folded"); } catch (e) {}
  if (!("CSSViewTransitionRule" in window)) root.classList.add("no-vt");

  function ico(d, w) {
    return '<svg width="' + (w || 18) + '" height="' + (w || 18) + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">' + d + "</svg>";
  }
  var LOGO = '<path d="M3 18.5Q12 13.5 21 18.5"/><path d="M7.6 15.4Q9.8 10.4 13.6 8.4" stroke-dasharray=".1 2.5"/><path transform="translate(15 7.4) rotate(-36)" d="M0-2.3H4.4Q8 0 4.4 2.3H0Z"/>';
  // 标签页图标：同一个图形放在渐变方块里
  (function () {
    var svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4b8dff"/><stop offset="1" stop-color="#7b6cf6"/></linearGradient></defs>' +
      '<rect width="24" height="24" rx="6" fill="url(#g)"/><g fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + LOGO + "</g></svg>";
    var l = document.createElement("link"); l.rel = "icon"; l.type = "image/svg+xml";
    l.href = "data:image/svg+xml," + encodeURIComponent(svg);
    document.head.appendChild(l);
  })();
  var I = {
    // 地平线升空：一段弧线是地面，虚线轨迹，末端一个只有轮廓的小火箭
    logo: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' + LOGO + "</svg>",
    fold: '<span class="sb-fold-ico" style="display:grid">' + ico('<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16M15.5 10l-2 2 2 2"/>') + "</span>",
    menu: ico('<path d="M4 7h16M4 12h16M4 17h10"/>'),
    neu: '<svg width="18" height="18" viewBox="0 0 24 24"><path fill="currentColor" d="M12 3a8.5 8.5 0 0 0-7.4 12.7L3.3 20.3a.6.6 0 0 0 .75.75l4.6-1.3A8.5 8.5 0 1 0 12 3z"/><circle cx="8.3" cy="11.6" r="1.25" fill="#fff"/><circle cx="12" cy="11.6" r="1.25" fill="#fff"/><circle cx="15.7" cy="11.6" r="1.25" fill="#fff"/></svg>',
    star: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"><path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z"/></svg>',
    mem: ico('<path d="M12 3.5l1.9 4.6 4.6 1.9-4.6 1.9L12 16.5l-1.9-4.6L5.5 10l4.6-1.9z"/><path d="M18.5 15.5l.8 1.9 1.9.8-1.9.8-.8 1.9-.8-1.9-1.9-.8 1.9-.8z"/>'),
    tools: ico('<rect x="3" y="3" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="2"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2"/>'),
    lib: ico('<path d="M4 6.5C4 5.1 7.6 4 12 4s8 1.1 8 2.5S16.4 9 12 9 4 7.9 4 6.5z"/><path d="M4 6.5v5.5c0 1.4 3.6 2.5 8 2.5s8-1.1 8-2.5V6.5"/><path d="M4 12v5.5C4 18.9 7.6 20 12 20s8-1.1 8-2.5V12"/>', 15),
    gear: ico('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>', 15)
  };
  var inTools = page === "tools" || page === "translate" || page === "spec";

  sb.className = "sb";
  sb.innerHTML =
    '<div class="sb-top"><a class="sb-brand" href="chat"><span class="sb-logo">' + I.logo + "</span></a>" +
    '<button type="button" class="sb-ib sb-fold" id="sbFold" title="收起侧栏" aria-label="收起侧栏">' + I.fold + "</button></div>" +
    '<nav class="sb-nav">' +
    '<a class="sb-it sb-new" id="sideNewBtn" href="chat" data-tip="新对话" aria-label="新对话">' + I.neu + '<span class="sb-label">新对话</span></a>' +
    '<a class="sb-it' + (inTools ? " on" : "") + '" href="tools" data-tip="工具箱" aria-label="工具箱">' + I.tools + '<span class="sb-label">工具箱</span></a>' +
    '<a class="sb-it' + (page === "memory" ? " on" : "") + '" href="memory" data-tip="记忆" aria-label="记忆">' + I.mem + '<span class="sb-label">记忆</span></a>' +
    "</nav>" +
    '<div class="sb-sec" title="对话只保存在本机浏览器">对话记录</div>' +
    '<div class="sb-list" id="convList"></div>' +
    '<div class="sb-foot"><button type="button" class="sb-stat" id="sbStat" title="正在检查服务…" aria-label="服务状态"><span class="sb-dot" id="sbDot"></span></button>' +
    '<span class="sb-acts"><a class="sb-ib" href="admin" title="资料库管理（管理员）" aria-label="资料库管理">' + I.lib + "</a>" +
    '<button type="button" class="sb-ib" id="sbSet" title="设置" aria-label="设置">' + I.gear + "</button></span></div>";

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

  // ---------- 设置：删除对话记录（可选是否包括置顶），二次确认 ----------
  function convStore(fn) {
    return new Promise(function (res) {
      if (!window.indexedDB) return res(null);
      var r = indexedDB.open("oa_chat", 1);
      r.onupgradeneeded = function () { r.result.createObjectStore("convs", { keyPath: "id" }); };
      r.onerror = function () { res(null); };
      r.onsuccess = function () { try { fn(r.result, res); } catch (e) { res(null); } };
    });
  }
  function allConvs() {
    return convStore(function (db, res) {
      var q = db.transaction("convs", "readonly").objectStore("convs").getAll();
      q.onsuccess = function () { res(q.result); }; q.onerror = function () { res(null); };
    }).then(function (list) {
      var ls = []; try { ls = JSON.parse(localStorage.getItem("oa_convs") || "[]"); } catch (e) {}
      return (list || []).concat(ls.filter(function (c) { return !(list || []).some(function (x) { return x.id === c.id; }); }));
    });
  }
  function dropConvs(ids) {
    var set = {}; ids.forEach(function (id) { set[id] = 1; });
    try {
      var ls = JSON.parse(localStorage.getItem("oa_convs") || "[]");
      localStorage.setItem("oa_convs", JSON.stringify(ls.filter(function (c) { return !set[c.id]; })));
    } catch (e) {}
    try { if (set[sessionStorage.getItem("oa_cur")]) sessionStorage.removeItem("oa_cur"); } catch (e) {}
    return convStore(function (db, res) {
      var tx = db.transaction("convs", "readwrite"), st = tx.objectStore("convs");
      ids.forEach(function (id) { st.delete(id); });
      tx.oncomplete = function () { res(true); }; tx.onerror = function () { res(false); };
    });
  }
  // ---------- 外观：深色模式、字体大小（页面头部的小脚本会在首次绘制前先应用一次） ----------
  var darkMq = window.matchMedia ? matchMedia("(prefers-color-scheme: dark)") : null;
  function lsGet(k) { try { return localStorage.getItem(k) || ""; } catch (e) { return ""; } }
  function lsSet(k, v) { try { if (v) localStorage.setItem(k, v); else localStorage.removeItem(k); } catch (e) {} }
  function applyLook() {
    var t = lsGet("oa_theme") || "light";
    if (t === "auto") t = darkMq && darkMq.matches ? "dark" : "light";
    root.setAttribute("data-theme", t);
    var f = lsGet("oa_fs");
    if (f && f !== "m") root.setAttribute("data-fs", f); else root.removeAttribute("data-fs");
  }
  applyLook();
  if (darkMq) {
    var onMq = function () { if (lsGet("oa_theme") === "auto") applyLook(); };
    if (darkMq.addEventListener) darkMq.addEventListener("change", onMq); else if (darkMq.addListener) darkMq.addListener(onMq);
  }
  window.addEventListener("storage", function (e) { if (e.key === "oa_theme" || e.key === "oa_fs") applyLook(); });

  // ---------- 服务状态（侧栏只留一个状态点，详情在“设置 · 关于”） ----------
  var status = { state: "", text: "正在检查…", model: "", modelOk: false, embed: "", embedOk: false };
  var statusP = fetch("api/health").then(function (r) { return r.json(); }).then(function (j) {
    status.model = j.model || ""; status.modelOk = !!(j.ollama && j.model_found);
    status.embed = j.embed_model || ""; status.embedOk = !!j.embed_model_found;
    status.state = status.modelOk ? "ok" : "err";
    status.text = status.modelOk ? "AI 服务正常" : j.ollama ? "未找到模型，请联系 IT" : "AI 服务未启动";
  }).catch(function () { status.state = "err"; status.text = "无法连接服务"; }).then(function () {
    $("sbDot").className = "sb-dot " + status.state;
    $("sbStat").title = status.text + "（点击查看详情）";
    $("sbStat").setAttribute("aria-label", status.text);
  });
  fetch("api/modes").then(function (r) { return r.json(); }).then(function (j) {
    if (window.OAMem && j.memory) OAMem.setConfig(j.memory);
  }).catch(function () {});

  // ---------- 设置面板：数据 / 外观 / 关于 ----------
  // 叠在设置上面的小确认框。need：需要手动输入的文字，输对之前确认按钮不可点
  function askBox(o) {
    return new Promise(function (resolve) {
      var m = document.createElement("div");
      m.className = "set-mask ask-mask";
      m.innerHTML = '<div class="ask" role="alertdialog" aria-modal="true"><div class="ask-h">' + esc(o.title) + '</div><p>' + esc(o.text) + "</p>" +
        (o.need ? '<label class="ask-in"><span>请输入“' + esc(o.need) + '”以继续</span><input class="field" autocomplete="off" spellcheck="false"></label>' : "") +
        '<div class="set-row"><button type="button" class="btn sm" data-v="0">取消</button><button type="button" class="btn sm red" data-v="1"' +
        (o.need ? " disabled" : "") + ">" + esc(o.ok || "删除") + "</button></div></div>";
      document.body.appendChild(m);
      var okB = m.querySelector('[data-v="1"]'), inp = m.querySelector("input");
      if (inp) { inp.oninput = function () { okB.disabled = inp.value.trim() !== o.need; }; inp.focus(); } else okB.focus();
      function done(v) {
        document.removeEventListener("keydown", onKey, true);
        m.classList.add("out"); setTimeout(function () { m.remove(); }, 180); resolve(v);
      }
      function onKey(e) {
        if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); done(false); }
        else if (e.key === "Enter" && !okB.disabled && (document.activeElement === inp || document.activeElement === okB)) { e.preventDefault(); e.stopPropagation(); done(true); }
      }
      document.addEventListener("keydown", onKey, true);
      m.addEventListener("click", function (e) {
        if (e.target === m || e.target.closest('[data-v="0"]')) return done(false);
        if (e.target.closest('[data-v="1"]') && !okB.disabled) done(true);
      });
    });
  }
  function wipeAll() {
    var drop = [];
    try { for (var i = 0; i < localStorage.length; i++) { var k = localStorage.key(i); if (k && k.indexOf("oa_") === 0) drop.push(k); } } catch (e) {}
    drop.forEach(function (k) { try { localStorage.removeItem(k); } catch (e) {} });
    try { for (var j = sessionStorage.length - 1; j >= 0; j--) { var sk = sessionStorage.key(j); if (sk && sk.indexOf("oa_") === 0) sessionStorage.removeItem(sk); } } catch (e) {}
    return new Promise(function (res) {
      if (!window.indexedDB) return res();
      var r = indexedDB.deleteDatabase("oa_chat");
      r.onsuccess = r.onerror = r.onblocked = function () { res(); };
      setTimeout(res, 1500);
    });
  }
  function seg(name, cur, opts) {
    return '<div class="seg" data-seg="' + name + '">' + opts.map(function (o) {
      return '<button type="button" data-v="' + o[0] + '"' + (o[0] === cur ? ' class="active"' : "") + ">" + o[1] + "</button>";
    }).join("") + "</div>";
  }
  function openSettings(tab) {
    if (document.querySelector(".set-mask")) return;
    var mask = document.createElement("div"), list = [];
    var tabs = [["data", "数据"], ["look", "外观"], ["about", "关于"]];
    tab = tab || "data";
    mask.className = "set-mask";
    mask.innerHTML = '<div class="set" role="dialog" aria-modal="true" aria-label="设置">' +
      '<nav class="set-nav"><div class="set-h">设置</div>' + tabs.map(function (t) {
        return '<button type="button" data-tab="' + t[0] + '">' + t[1] + "</button>";
      }).join("") + "</nav>" +
      '<div class="set-body"><button type="button" class="set-x" data-close aria-label="关闭">' +
      ico('<path d="M6 6l12 12M18 6L6 18"/>', 16) + "</button>" +
      // 数据
      '<section data-pane="data"><h4>数据</h4>' +
      '<div class="set-sec"><div class="set-t">对话记录</div><div class="set-d" id="setCount">正在读取…</div>' +
      '<label class="set-ck"><input type="checkbox" id="setPin"> 包括置顶的对话</label>' +
      '<div class="set-row"><button type="button" class="btn sm danger" id="setDel" disabled>删除所有对话</button></div></div>' +
      '<div class="set-sec"><div class="set-t">本机所有数据</div><div class="set-d">包括对话记录、记忆、待确认的内容和设置。只影响这台电脑上的这个浏览器，服务器上的资料库不受影响。</div>' +
      '<div class="set-row"><button type="button" class="btn sm danger" id="setWipe">删除所有数据</button></div></div></section>' +
      // 外观
      '<section data-pane="look"><h4>外观</h4>' +
      '<div class="set-sec"><div class="set-line"><div><div class="set-t">主题</div><div class="set-d">“跟随系统”会随电脑的深浅色设置切换。</div></div>' +
      seg("theme", lsGet("oa_theme") || "light", [["light", "浅色"], ["dark", "深色"], ["auto", "跟随系统"]]) + "</div></div>" +
      '<div class="set-sec"><div class="set-line"><div><div class="set-t">字体大小</div><div class="set-d">调整对话和页面内容的文字大小。</div></div>' +
      seg("fs", lsGet("oa_fs") || "m", [["s", "小"], ["m", "标准"], ["l", "大"]]) + "</div></div></section>" +
      // 关于
      '<section data-pane="about"><h4>关于</h4><div class="set-sec set-kv" id="setAbout"></div>' +
      '<div class="set-sec set-d set-note">提问和上传的文件只在公司内网的服务器上处理，不会发到外部。对话记录和记忆只保存在你自己的浏览器里。AI 回答可能有误，重要信息请人工核对。</div></section>' +
      "</div></div>";
    document.body.appendChild(mask);
    var pin = mask.querySelector("#setPin"), del = mask.querySelector("#setDel");

    function show(t) {
      Array.prototype.forEach.call(mask.querySelectorAll("[data-tab]"), function (b) { b.classList.toggle("on", b.dataset.tab === t); });
      Array.prototype.forEach.call(mask.querySelectorAll("[data-pane]"), function (p) { p.hidden = p.dataset.pane !== t; });
    }
    show(tab);

    function targets() { return list.filter(function (c) { return pin.checked || !c.pinned; }); }
    function sync() {
      var p = list.filter(function (c) { return c.pinned; }).length, n = targets().length;
      mask.querySelector("#setCount").textContent = list.length ? "共 " + list.length + " 条，其中置顶 " + p + " 条。" : "还没有对话。";
      del.disabled = !n;
      del.textContent = !list.length ? "没有对话" : !n ? "只有置顶的对话" : pin.checked || !p ? "删除所有对话" : "删除 " + n + " 条对话";
    }
    allConvs().then(function (l) { list = l || []; sync(); });
    pin.onchange = sync;

    function row(k, v, st) { return '<div class="kv"><span>' + k + '</span><b' + (st ? ' class="' + st + '"' : "") + ">" + esc(v) + "</b></div>"; }
    function drawAbout() {
      mask.querySelector("#setAbout").innerHTML =
        row("服务状态", status.text, status.state) +
        row("对话模型", status.model || "未知", status.model ? (status.modelOk ? "ok" : "err") : "") +
        row("检索方式", status.embedOk ? "关键词 + 向量（" + status.embed + "）" : "关键词" + (status.embed ? "（向量模型不可用）" : ""), "") +
        row("运行位置", "公司内网", "");
    }
    drawAbout(); statusP.then(drawAbout);

    function close() {
      document.removeEventListener("keydown", onKey, true);
      mask.classList.add("out"); setTimeout(function () { mask.remove(); }, 180);
    }
    function onKey(e) { if (e.key === "Escape" && !document.querySelector(".ask-mask")) { e.stopPropagation(); close(); } }
    document.addEventListener("keydown", onKey, true);
    mask.addEventListener("click", function (e) {
      var t = e.target, b;
      if (t === mask || t.closest("[data-close]")) return close();
      if ((b = t.closest("[data-tab]"))) return show(b.dataset.tab);
      if ((b = t.closest(".seg button"))) {
        var g = b.parentNode, key = g.dataset.seg === "theme" ? "oa_theme" : "oa_fs", v = b.dataset.v;
        Array.prototype.forEach.call(g.children, function (x) { x.classList.toggle("active", x === b); });
        lsSet(key, (key === "oa_theme" && v === "light") || (key === "oa_fs" && v === "m") ? "" : v);
        applyLook(); return;
      }
      if (t.closest("#setDel") && !del.disabled) {
        var n = targets().length, keep = list.length - n;
        askBox({ title: "删除对话", text: "将删除 " + n + " 条对话" + (keep ? "，保留 " + keep + " 条置顶的对话" : "") + "。删除后无法恢复。", ok: "删除" }).then(function (yes) {
          if (!yes) return;
          dropConvs(targets().map(function (c) { return c.id; })).then(function () { location.reload(); });
        });
        return;
      }
      if (t.closest("#setWipe")) {
        askBox({ title: "删除所有数据", text: "将删除这个浏览器里的全部对话记录、记忆、待确认内容和设置，无法恢复。建议先在记忆页导出记忆。", need: "确认", ok: "全部删除" }).then(function (yes) {
          if (!yes) return;
          wipeAll().then(function () { location.href = "chat"; });
        });
      }
    });
    var first = mask.querySelector('[data-tab="' + tab + '"]'); if (first) first.focus();
  }
  $("sbSet").onclick = function () { closeDrawer(); openSettings(); };
  $("sbStat").onclick = function () { closeDrawer(); openSettings("about"); };
  window.OA.openSettings = openSettings;
})();
