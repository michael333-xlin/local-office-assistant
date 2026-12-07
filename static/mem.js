/* 记忆：只保存在本机浏览器（localStorage），提问时取出生效中的记忆随问题发送，服务器不保存。
   第一期：手动增删改、明说“记住”时保存、标注来源、暂停开关。
   第二期：每轮回答后自动提炼“待确认”候选；攒够条件时只给一次合并提醒（领取批次在本机各窗口间互斥）。
   时钟和存储可替换，便于用可控时钟做确定性测试（eval/memory_remind_test.js）。 */
(function (root) {
  var KEY = "oa_memory", ON = "oa_memory_off", AUTO = "oa_memory_auto_off";
  var CAND = "oa_mem_cand", STATE = "oa_mem_remind", SUPP = "oa_mem_supp", DONE = "oa_mem_done";
  var MAX_ITEMS = 20, MAX_CHARS = 600, ITEM_MAX = 200, HOUR = 3600000, DAY = 86400000;
  // 默认阈值；页面启动时用服务器 config.json 里的 memory_remind_* 覆盖
  var CFG = { remindMin: 3, waitHours: 48, cooldownHours: 72, ignoreDays: 30, reviewDays: 180, autoExtract: true };

  var S = {
    get: function (k) { try { return root.localStorage.getItem(k); } catch (e) { return null; } },
    set: function (k, v) { try { root.localStorage.setItem(k, v); } catch (e) {} },
    del: function (k) { try { root.localStorage.removeItem(k); } catch (e) {} }
  };
  var M = {};
  M.now = function () { return Date.now(); };
  function now() { return M.now(); }
  function read(k, d) { try { var v = JSON.parse(S.get(k) || "null"); return v == null ? d : v; } catch (e) { return d; } }
  function write(k, v) { S.set(k, JSON.stringify(v)); }
  function uid(p) { return (p || "m") + now().toString(36) + Math.random().toString(36).slice(2, 7); }
  function norm(t) { return String(t || "").replace(/\s+/g, " ").trim().slice(0, ITEM_MAX); }
  function flat(t) { return String(t || "").replace(/[\s，,。.！!？?、；;：:“”"'‘’（）()]/g, "").toLowerCase(); }
  function same(a, b) { return flat(a) === flat(b); }

  // ---------- 正式记忆 ----------
  function all() { var a = read(KEY, []); return Array.isArray(a) ? a : []; }
  function setAll(a) { write(KEY, a); }
  function find(id) { return all().filter(function (m) { return m.id === id; })[0] || null; }
  // 新增一条；内容相同的已有记忆不重复保存，只刷新时间。extra 带结构化字段（字段、值、客户、文档范围、截止日期）
  function add(text, source, extra) {
    text = norm(text);
    if (!text) return null;
    var a = all(), t = now();
    var hit = a.filter(function (m) { return m.status !== "deleted" && same(m.text, text); })[0];
    if (hit) { hit.updated = t; if (hit.status === "paused") hit.status = "active"; setAll(a); return hit; }
    var m = { id: uid("m"), text: text, type: "note", source: source || { kind: "manual" }, created: t, updated: t,
      lastUsed: 0, uses: 0, status: "active" };
    if (extra) ["type", "field", "value", "customer", "doc", "until", "single"].forEach(function (k) { if (extra[k]) m[k] = extra[k]; });
    a.push(m); setAll(a);
    return m;
  }
  // 编辑：传入编辑开始时的 updated，若别的窗口已改过则不覆盖，返回 null
  function update(id, text, expect) {
    text = norm(text);
    var a = all(), m = a.filter(function (x) { return x.id === id; })[0];
    if (!m || !text) return null;
    if (expect != null && m.updated !== expect) return null;
    m.text = text; m.updated = now(); setAll(a);
    return m;
  }
  function patch(id, fields) {
    var a = all(), m = a.filter(function (x) { return x.id === id; })[0];
    if (!m) return null;
    for (var k in fields) { if (fields[k] === undefined) delete m[k]; else m[k] = fields[k]; }
    setAll(a);
    return m;
  }
  function remove(id) { setAll(all().filter(function (x) { return x.id !== id; })); }
  function expired(m, t) { return !!(m.until && Date.parse(m.until + "T23:59:59") < (t || now())); }
  function active() { var t = now(); return all().filter(function (m) { return m.status === "active" && !expired(m, t); }); }
  function needsReview(m) { return m.status === "active" && !m.until && now() - (m.reviewed || m.created || 0) >= CFG.reviewDays * DAY; }

  // 适用范围：带客户或文档范围的记忆，只在提问（或本对话近几句）提到该客户、该类文档时使用
  function hasName(text, name) {
    if (!name) return true;
    var t = String(text || "").toLowerCase(), n = String(name).toLowerCase().replace(/(客户|公司|集团)$/, "");
    if (!n) return true;
    if (/^[a-z0-9]{1,2}$/.test(n)) return new RegExp("(^|[^a-z0-9])" + n + "(?![a-z0-9])", "i").test(t) && /客户|公司|customer|client/i.test(t);
    return t.indexOf(n) >= 0;
  }
  function inScope(m, ctx) {
    if (m.customer && !hasName(ctx, m.customer)) return false;
    if (m.doc && String(ctx || "").indexOf(String(m.doc).slice(0, 2)) < 0) return false;
    return true;
  }
  // 本次提问带入的记忆：只用已确认、有效、范围匹配的；最近用过或最近添加的优先，最多 20 条、600 字
  function pick(ctx, exclude) {
    var list = active().filter(function (m) { return m.id !== exclude && inScope(m, ctx); }).sort(function (a, b) {
      return Math.max(b.lastUsed || 0, b.updated || 0, b.created || 0) - Math.max(a.lastUsed || 0, a.updated || 0, a.created || 0);
    });
    var out = [], used = 0;
    for (var i = 0; i < list.length && out.length < MAX_ITEMS; i++) {
      if (used + list[i].text.length > MAX_CHARS) continue;
      used += list[i].text.length;
      out.push(list[i]);
    }
    return out;
  }
  function touch(ids) {
    if (!ids.length) return;
    var a = all(), t = now();
    a.forEach(function (m) { if (ids.indexOf(m.id) >= 0) { m.lastUsed = t; m.uses = (m.uses || 0) + 1; } });
    setAll(a);
  }

  // ---------- 明说“记住”：固定关键词，不调用模型 ----------
  var ZH_SAVE = /^(?:好的?[，,\s]*)?(?:请你?|麻烦你?|你)?(?:帮我)?(?:记住|记一下|记下来?|记着|牢记)(?:一下)?[：:，,\s]*(.+)$/;
  var EN_SAVE = /^(?:please\s+|pls\s+|can you\s+|could you\s+)?(?:remember|memorize|note|keep in mind)(?:\s+that)?[\s:,]+(.+)$/i;
  var QUESTION = /([吗么呢]|什么|哪些|多少)[？?。.\s]*$|[？?]\s*$/;
  function intent(text) {
    var t = String(text || "").replace(/\s+/g, " ").trim(), m;
    if (!t || t.length > 300 || /\n/.test(text)) return "";
    if ((m = ZH_SAVE.exec(t)) || (m = EN_SAVE.exec(t))) {
      if (QUESTION.test(t) && !/[。.!！]$/.test(t)) return "";
      return clip(m[1]);
    }
    // “以后都……”这类说法不再直接保存，交给自动提炼进“待确认”，由用户在合并提醒里确认
    return "";
  }
  function clip(s) {
    s = String(s || "").replace(/^[：:，,\s]+/, "").replace(/[，,\s]*(谢谢|thanks|thank you)[!！。.]*$/i, "").trim();
    if (/^(这个|那个|这些|那些|这点|这一点|这件事|this|that|it|these|those)[。.!！]?$/i.test(s)) return "";
    return s.length >= 2 ? norm(s) : "";
  }

  // ---------- 开关 ----------
  function enabled() { return !S.get(ON); }
  function setEnabled(v) { if (v) S.del(ON); else S.set(ON, "1"); }
  function autoOn() { return CFG.autoExtract && !S.get(AUTO); }
  function setAuto(v) { if (v) S.del(AUTO); else S.set(AUTO, "1"); }

  // ---------- 候选（待确认） ----------
  // 候选：{id, key, type, field, value, customer, doc, op, until, text, evidence:[{text, conv, title, msg, at}],
  //        created, status: pending|confirmed|ignored, reminded, batch, old:{id, text, updated}}
  function cands() { var a = read(CAND, []); return Array.isArray(a) ? a : []; }
  function setCands(a) { write(CAND, a); }
  function keyOf(c) { return [c.field, c.customer, c.doc, c.value, c.op || "set"].map(flat).join("|"); }
  function slotOf(c) { return [c.field, c.customer, c.doc].map(flat).join("|"); }
  function memKey(m) { return m.field ? keyOf({ field: m.field, customer: m.customer, doc: m.doc, value: m.value, op: "set" }) : ""; }
  function suppressed(key, t) {
    return read(SUPP, []).some(function (s) { return s.key === key && s.until > t; });
  }
  // 同一条消息只处理一次（重试提炼不会重复生成）
  function seen(msgId) { return !!msgId && read(DONE, []).indexOf(msgId) >= 0; }
  function markSeen(msgId) {
    if (!msgId) return;
    var d = read(DONE, []);
    if (d.indexOf(msgId) < 0) { d.push(msgId); write(DONE, d.slice(-500)); }
  }
  // 写入提炼结果。src = {conv, title, msg}
  function addCandidates(list, src) {
    src = src || {};
    if (seen(src.msg)) return { added: 0, merged: 0, paused: 0 };
    var a = cands(), mems = all(), t = now(), added = 0, merged = 0, paused = 0;
    (list || []).slice(0, 2).forEach(function (x) {
      var c = { field: norm(x.field), value: norm(x.value), customer: norm(x.customer), doc: norm(x.doc), op: x.op === "unset" ? "unset" : "set",
        until: /^\d{4}-\d{2}-\d{2}$/.test(x.until || "") ? x.until : "", type: x.type === "fact" ? "fact" : "preference",
        text: norm(x.text || x.value), single: x.single !== false };
      if (!c.value || !c.text) return;
      c.key = keyOf(c);
      var ev = { text: norm(x.evidence), conv: src.conv || "", title: src.title || "", msg: src.msg || "", at: t };
      if (c.op === "unset") {
        // 撤销：只有能精确对上的旧记忆才暂停引用，等用户在记忆页确认
        var k = keyOf({ field: c.field, customer: c.customer, doc: c.doc, value: c.value });
        var target = mems.filter(function (m) { return m.status === "active" && m.field && memKey(m) === k; })[0];
        if (target) { target.status = "paused"; target.pausedAt = t; target.pauseEvidence = ev.text; paused++; }
        return;
      }
      if (suppressed(c.key, t)) return;
      if (mems.some(function (m) { return m.status !== "deleted" && (memKey(m) === c.key || same(m.text, c.text)); })) return;
      var hit = a.filter(function (y) { return y.key === c.key && y.status === "pending"; })[0];
      if (hit) {  // 重复提及：合并原话，不增加数量
        if (!hit.evidence.some(function (e) { return e.msg && e.msg === ev.msg; })) hit.evidence.push(ev);
        merged++;
        return;
      }
      // 单值字段（如默认报价币种）值变了：带上旧值，确认时替换
      var old = c.single && mems.filter(function (m) { return m.status === "active" && m.field && slotOf(m) === slotOf(c) && flat(m.value) !== flat(c.value); })[0];
      if (old) c.old = { id: old.id, text: old.text, updated: old.updated };
      c.id = uid("c"); c.evidence = [ev]; c.created = t; c.status = "pending"; c.reminded = false; c.batch = null;
      a.push(c); added++;
    });
    setAll(mems); setCands(a); markSeen(src.msg);
    return { added: added, merged: merged, paused: paused };
  }
  function pending() { return cands().filter(function (c) { return c.status === "pending"; }); }
  // 确认（可带编辑后的文字）。重复确认不会重复保存
  function confirm(id, text) {
    var a = cands(), c = a.filter(function (x) { return x.id === id; })[0];
    if (!c) return null;
    if (c.status !== "pending") return c.memory ? find(c.memory) : null;
    var src = c.evidence[0] || {};
    var m = add(text || c.text, { kind: "auto", conv: src.conv, title: src.title },
      { type: c.type, field: c.field, value: c.value, customer: c.customer, doc: c.doc, until: c.until, single: c.single });
    if (!m) return null;
    if (c.old) {  // 旧值只在没被改过时替换
      var o = find(c.old.id);
      if (o && o.updated === c.old.updated && o.id !== m.id) remove(o.id);
    }
    a = cands(); c = a.filter(function (x) { return x.id === id; })[0];
    c.status = "confirmed"; c.memory = m.id; c.decided = now(); setCands(a);
    return m;
  }
  // 忽略：默认 30 天内不再建议同一字段、范围、值和操作
  function ignore(id) {
    var a = cands(), c = a.filter(function (x) { return x.id === id; })[0], t = now();
    if (!c || c.status !== "pending") return;
    c.status = "ignored"; c.decided = t; setCands(a);
    var s = read(SUPP, []).filter(function (x) { return x.until > t && x.key !== c.key; });
    s.push({ key: c.key, until: t + CFG.ignoreDays * DAY }); write(SUPP, s);
  }

  // ---------- 合并提醒 ----------
  // 资格：未提醒过的待确认候选 ≥ remindMin 条，或最早一条已等 waitHours；且距上次提醒满 cooldownHours。只读，不占用次数
  function eligible(t) {
    t = t == null ? now() : t;
    var st = read(STATE, {}), items = pending().filter(function (c) { return !c.reminded; });
    if (!items.length) return { ok: false, items: [] };
    var oldest = Math.min.apply(null, items.map(function (c) { return c.created; }));
    var enough = items.length >= CFG.remindMin || t - oldest >= CFG.waitHours * HOUR;
    var cooled = !st.last || t - st.last >= CFG.cooldownHours * HOUR;
    return { ok: enough && cooled, items: items, enough: enough, cooled: cooled };
  }
  // 本机所有窗口共用一把锁：Web Locks API；不支持时退回直接执行
  M.lock = function (name, fn) {
    var L = root.navigator && root.navigator.locks;
    if (L && L.request) return L.request(name, function () { return fn(); });
    return Promise.resolve().then(fn);
  };
  // 领取批次：在锁内复查资格，同时记下冷却起点并固定本批候选。req 相同的重试返回同一批
  function claim(req, t) {
    return M.lock("oa_mem_remind", function () {
      var st = read(STATE, {}), tt = t == null ? now() : t;
      st.batches = st.batches || {};
      for (var id in st.batches) if (st.batches[id].req === req) return st.batches[id];
      var e = eligible(tt);
      if (!e.ok) return null;
      var b = { id: uid("b"), req: req, at: tt, items: e.items.map(function (c) { return c.id; }) };
      var a = cands();
      a.forEach(function (c) { if (b.items.indexOf(c.id) >= 0) { c.reminded = true; c.batch = b.id; } });
      setCands(a);
      st.last = tt; st.batches[b.id] = b;
      var keep = Object.keys(st.batches).sort(function (x, y) { return st.batches[y].at - st.batches[x].at; }).slice(0, 20), nb = {};
      keep.forEach(function (k) { nb[k] = st.batches[k]; });
      st.batches = nb;
      write(STATE, st);
      return b;
    });
  }
  function batchItems(b) {
    var ids = b && b.items || [];
    return cands().filter(function (c) { return ids.indexOf(c.id) >= 0; });
  }

  function setConfig(c) {
    if (!c) return;
    if (c.remind_min > 0) CFG.remindMin = +c.remind_min;
    if (c.remind_wait_hours > 0) CFG.waitHours = +c.remind_wait_hours;
    if (c.remind_cooldown_hours > 0) CFG.cooldownHours = +c.remind_cooldown_hours;
    if (c.ignore_days > 0) CFG.ignoreDays = +c.ignore_days;
    if (c.review_days > 0) CFG.reviewDays = +c.review_days;
    if (c.auto_extract === false) CFG.autoExtract = false;
  }

  // 候选条目的显示（聊天页的面板和记忆页共用）：可编辑的拟保存内容、可展开的原话、单值字段的旧值
  function esc(x) { return String(x == null ? "" : x).replace(/[&<>"']/g, function (ch) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]; }); }
  function scopeText(c) {
    var p = [];
    if (c.customer) p.push(c.customer);
    if (c.doc) p.push(c.doc);
    return p.length ? "仅" + p.join(" · ") : "";
  }
  function candHtml(c, opts) {
    opts = opts || {};
    var ev = (c.evidence || []).map(function (e) {
      return "<li>“" + esc(e.text) + "”" + (e.title ? '<span class="cand-from">' + esc(e.title) + "</span>" : "") + "</li>";
    }).join("");
    var meta = [];
    if (scopeText(c)) meta.push("<span>" + esc(scopeText(c)) + "</span>");
    if (c.until) meta.push("<span>到 " + esc(c.until) + "</span>");
    if ((c.evidence || []).length > 1) meta.push("<span>提到 " + c.evidence.length + " 次</span>");
    meta.push('<button type="button" class="cand-evb" data-ev aria-expanded="false">原话</button>');
    return '<div class="cand" data-cid="' + esc(c.id) + '">' +
      (opts.check ? '<input type="checkbox" class="cand-ck" checked aria-label="选中">' : "") +
      '<div class="cand-b"><input class="cand-t" value="' + esc(c.text) + '" maxlength="' + ITEM_MAX + '" aria-label="拟保存的内容">' +
      (c.old ? '<div class="cand-old">将替换：' + esc(c.old.text) + "</div>" : "") +
      '<div class="cand-m">' + meta.join("") + '</div><ul class="cand-ev" hidden>' + ev + "</ul></div>" +
      '<div class="cand-a"><button type="button" class="cand-ok" data-ok>记住</button><button type="button" class="cand-no" data-no>忽略</button></div></div>';
  }
  M.candHtml = candHtml;

  M.all = all; M.setAll = setAll; M.find = find; M.add = add; M.update = update; M.patch = patch; M.remove = remove;
  M.active = active; M.pick = pick; M.touch = touch; M.inScope = inScope; M.expired = expired; M.needsReview = needsReview;
  M.intent = intent; M.enabled = enabled; M.setEnabled = setEnabled; M.autoOn = autoOn; M.setAuto = setAuto;
  M.cands = cands; M.setCands = setCands; M.pending = pending; M.addCandidates = addCandidates; M.seen = seen; M.markSeen = markSeen;
  M.confirm = confirm; M.ignore = ignore; M.eligible = eligible; M.claim = claim; M.batchItems = batchItems;
  M.config = CFG; M.setConfig = setConfig; M.storage = S; M.ITEM_MAX = ITEM_MAX;
  root.OAMem = M;
})(typeof window !== "undefined" ? window : this);
