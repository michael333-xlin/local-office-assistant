/* 记忆：只保存在本机浏览器（localStorage），提问时取出生效中的记忆随问题发送，服务器不保存。
   字段为第二期预留：type、source、created、lastUsed、uses、status。 */
(function () {
  var KEY = "oa_memory", ON = "oa_memory_off", MAX_ITEMS = 20, MAX_CHARS = 600, ITEM_MAX = 200;

  function uid() { return "m" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6); }
  function all() {
    try { var a = JSON.parse(localStorage.getItem(KEY) || "[]"); return Array.isArray(a) ? a : []; } catch (e) { return []; }
  }
  function setAll(a) { try { localStorage.setItem(KEY, JSON.stringify(a)); } catch (e) {} }
  function norm(t) { return String(t || "").replace(/\s+/g, " ").trim().slice(0, ITEM_MAX); }
  function same(a, b) { return a.replace(/[\s，,。.！!？?]/g, "").toLowerCase() === b.replace(/[\s，,。.！!？?]/g, "").toLowerCase(); }

  // 新增一条；内容相同的已有记忆不重复保存，只刷新时间
  function add(text, source) {
    text = norm(text);
    if (!text) return null;
    var a = all(), now = Date.now();
    var hit = a.filter(function (m) { return m.status !== "deleted" && same(m.text, text); })[0];
    if (hit) { hit.updated = now; setAll(a); return hit; }
    var m = { id: uid(), text: text, type: "note", source: source || { kind: "manual" }, created: now, updated: now,
      lastUsed: 0, uses: 0, status: "active" };
    a.push(m); setAll(a);
    return m;
  }
  function update(id, text) {
    text = norm(text);
    var a = all(), m = a.filter(function (x) { return x.id === id; })[0];
    if (!m || !text) return null;
    m.text = text; m.updated = Date.now(); setAll(a);
    return m;
  }
  function remove(id) { setAll(all().filter(function (x) { return x.id !== id; })); }
  function active() { return all().filter(function (m) { return m.status === "active"; }); }

  // 本次提问带入的记忆：最近用过或最近添加的优先，最多 20 条、600 字
  function pick(exclude) {
    var list = active().filter(function (m) { return m.id !== exclude; }).sort(function (a, b) {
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
    var a = all(), now = Date.now();
    a.forEach(function (m) { if (ids.indexOf(m.id) >= 0) { m.lastUsed = now; m.uses = (m.uses || 0) + 1; } });
    setAll(a);
  }

  // 用户明说要记住：固定关键词，不调用模型。返回要保存的内容，不是则返回空
  var ZH_SAVE = /^(?:好的?[，,\s]*)?(?:请你?|麻烦你?|你)?(?:帮我)?(?:记住|记一下|记下来?|记着|牢记)(?:一下)?[：:，,\s]*(.+)$/;
  var ZH_RULE = /^(?:请你?|你)?(?:以后|今后|从现在开始|从现在起|从今以后|从今往后)[，,\s]*(?:你|请你?)?(?:都|一律|统一|总是|始终|默认|要|别|不要|用|回答|回复|称呼|叫我|给我)/;
  var EN_SAVE = /^(?:please\s+|pls\s+|can you\s+|could you\s+)?(?:remember|memorize|note|keep in mind)(?:\s+that)?[\s:,]+(.+)$/i;
  var EN_RULE = /^(?:please\s+)?(?:from now on|going forward|in the future|in future|always)[\s,:]+(.+)$/i;
  var QUESTION = /([吗么呢]|什么|哪些|多少)[？?。.\s]*$|[？?]\s*$/;
  function intent(text) {
    var t = String(text || "").replace(/\s+/g, " ").trim(), m;
    if (!t || t.length > 300 || /\n/.test(text)) return "";
    if ((m = ZH_SAVE.exec(t)) || (m = EN_SAVE.exec(t))) {
      if (QUESTION.test(t) && !/[。.!！]$/.test(t)) return "";
      return clip(m[1]);
    }
    if (ZH_RULE.test(t) || EN_RULE.test(t)) {
      if (QUESTION.test(t)) return "";
      return clip(t);
    }
    return "";
  }
  function clip(s) {
    s = String(s || "").replace(/^[：:，,\s]+/, "").replace(/[，,\s]*(谢谢|thanks|thank you)[!！。.]*$/i, "").trim();
    if (/^(这个|那个|这些|那些|这点|这一点|这件事|this|that|it|these|those)[。.!！]?$/i.test(s)) return "";
    return s.length >= 2 ? norm(s) : "";
  }

  function enabled() { try { return !localStorage.getItem(ON); } catch (e) { return true; } }
  function setEnabled(v) { try { if (v) localStorage.removeItem(ON); else localStorage.setItem(ON, "1"); } catch (e) {} }

  window.OAMem = { all: all, setAll: setAll, add: add, update: update, remove: remove, active: active, pick: pick, touch: touch,
    intent: intent, enabled: enabled, setEnabled: setEnabled, ITEM_MAX: ITEM_MAX };
})();
