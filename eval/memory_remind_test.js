/* 记忆合并提醒的确定性测试：可控时钟 + 内存存储，不需要浏览器、不需要真的等几天。
   运行（macOS 自带 JavaScriptCore）：
     /System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc eval/memory_remind_test.js
*/
var HOUR = 3600000, log = typeof print === "function" ? print : function (s) { console.log(s); };
var store = {}, T0 = Date.UTC(2026, 11, 1, 1, 0, 0), clock = T0;
var root = (typeof window !== "undefined") ? window : this;
if (typeof window === "undefined") {
  root.localStorage = {
    getItem: function (k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
    setItem: function (k, v) { store[k] = String(v); },
    removeItem: function (k) { delete store[k]; }
  };
  load("static/mem.js");
}
var M = root.OAMem;
M.now = function () { return clock; };
// 模拟 Web Locks：同名锁排队执行，两个“窗口”同时领取时也是一个接一个
var chain = Promise.resolve();
M.lock = function (name, fn) { var p = chain.then(fn); chain = p.catch(function () {}); return p; };

var passed = 0, failed = 0;
function ok(cond, name) { if (cond) { passed++; log("  ✓ " + name); } else { failed++; log("  ✗ " + name); } }
function reset() { for (var k in store) delete store[k]; if (typeof window !== "undefined") ["oa_memory", "oa_mem_cand", "oa_mem_remind", "oa_mem_supp", "oa_mem_done", "oa_memory_off"].forEach(function (k) { localStorage.removeItem(k); }); clock = T0; }
function cand(field, value, extra) {
  var c = { type: "preference", field: field, value: value, text: field + "：" + value, evidence: value };
  for (var k in extra || {}) c[k] = extra[k];
  return c;
}
var n = 0;
function src(conv) { n++; return { conv: conv || "c1", title: "对话", msg: "msg" + n }; }

async function main() {
  log("场景 1：普通任务不产生候选；同一偏好重复三次只算一条");
  reset();
  for (var i = 0; i < 10; i++) M.addCandidates([], src("c1"));  // 普通任务：提炼结果为空
  ok(M.pending().length === 0 && !M.eligible().ok, "十条普通任务后没有候选、没有提醒资格");
  for (i = 0; i < 3; i++) M.addCandidates([cand("英文邮件风格", "简短")], src("c" + i));
  ok(M.pending().length === 1, "同一偏好说三次，只累计一条候选");
  ok(M.pending()[0].evidence.length === 3, "三次原话都保留在这一条里");
  var s = src("c9"); M.addCandidates([cand("部门", "质量部")], s); M.addCandidates([cand("部门", "质量部")], s);
  ok(M.pending().length === 2 && M.pending()[1].evidence.length === 1, "同一消息重试提炼不会重复生成");

  log("场景 2：跨三个聊天三条候选，只出一次合并提醒；两个窗口同时满足，只有一个能展示");
  reset();
  M.addCandidates([cand("部门", "质量部")], src("chatA"));
  ok(!M.eligible().ok, "第一条后没有提醒");
  M.addCandidates([cand("英文邮件风格", "简短")], src("chatB"));
  ok(!M.eligible().ok, "第二条后没有提醒");
  M.addCandidates([cand("常用抽样标准", "GB/T 2828.1")], src("chatC"));
  ok(M.eligible().ok && M.eligible().items.length === 3, "第三条后取得资格，数量为 3");
  ok(M.eligible().ok, "只检查资格不会占用提醒次数");
  var r = await Promise.all([M.claim("winA-1"), M.claim("winB-1")]);
  ok((r[0] ? 1 : 0) + (r[1] ? 1 : 0) === 1, "两个窗口同时领取，只有一个领到");
  var b = r[0] || r[1];
  ok(b.items.length === 3, "领到的批次包含 3 条");
  var again = await M.claim(r[0] ? "winA-1" : "winB-1");
  ok(again && again.id === b.id, "同一请求重试返回同一批（幂等）");
  ok(!(await M.claim("winA-2")), "冷却期内另一次领取失败");

  log("场景 3：最早一条等待 47 小时 59 分不提醒，满 48 小时后在下一个时机提醒");
  reset();
  M.addCandidates([cand("报价单位", "米")], src("c1"));
  clock = T0 + 47 * HOUR + 59 * 60000;
  ok(!M.eligible().ok && !(await M.claim("w-3a")), "47:59 时没有资格");
  clock = T0 + 48 * HOUR;
  var b3 = await M.claim("w-3b");
  ok(b3 && b3.items.length === 1, "满 48 小时领到批次（1 条）");

  log("场景 4：上次提醒后 71 小时，有三条新候选也不提醒；满 72 小时只含新候选");
  reset();
  M.addCandidates([cand("a", "1")], src()); M.addCandidates([cand("b", "2")], src()); M.addCandidates([cand("c", "3")], src());
  var first = await M.claim("w-4a");
  ok(first && first.items.length === 3, "第一次提醒 3 条");
  M.addCandidates([cand("d", "4")], src()); M.addCandidates([cand("e", "5")], src()); M.addCandidates([cand("f", "6")], src());
  clock = T0 + 71 * HOUR;
  ok(!M.eligible().ok && !(await M.claim("w-4b")), "第 71 小时不提醒");
  clock = T0 + 72 * HOUR;
  var second = await M.claim("w-4c");
  var ids = M.batchItems(second).map(function (c) { return c.field; }).sort().join("");
  ok(second && ids === "def", "满 72 小时，下一次只包含从未提醒过的 d、e、f");

  log("场景 5：“稍后”后旧批次不再出现，记忆页仍能找到；只确认一条，检索只用这一条");
  reset();
  M.addCandidates([cand("部门", "质量部", { text: "我在质量部" })], src("A"));
  M.addCandidates([cand("英文邮件风格", "简短", { text: "英文邮件写简短" })], src("B"));
  M.addCandidates([cand("常用抽样标准", "GB/T 2828.1", { text: "常用 GB/T 2828.1" })], src("C"));
  var b5 = await M.claim("w-5a");
  // 点“稍后”：什么也不改，批次已标记提醒过
  clock += 80 * HOUR;
  ok(!M.eligible().ok, "刷新或换聊天后，旧批次不再出现（即使冷却已过）");
  ok(M.pending().length === 3, "记忆页“待确认”仍有这 3 条");
  M.confirm(b5.items[0]);
  M.confirm(b5.items[0]);
  ok(M.all().length === 1, "只确认一条，重复点确认也只保存一次");
  var used = M.pick("帮我写邮件").map(function (m) { return m.text; });
  ok(used.length === 1 && used[0] === "我在质量部", "下一轮检索只使用这一条已确认的记忆");
  M.ignore(b5.items[1]);
  M.addCandidates([cand("英文邮件风格", "简短")], src("D"));
  ok(M.pending().length === 1, "忽略后 30 天内不再建议同一内容");
  clock += 31 * 24 * HOUR;
  M.addCandidates([cand("英文邮件风格", "简短")], src("E"));
  ok(M.pending().length === 2, "30 天后可以重新建议");

  log("场景 6：客户范围；单值字段换值；撤销暂停引用");
  reset();
  M.addCandidates([cand("报价币种", "欧元", { customer: "A客户", doc: "报价单", text: "给A客户的报价单都用欧元" })], src());
  M.confirm(M.pending()[0].id);
  ok(M.pick("给A客户做一份报价单").length === 1, "A 客户报价单任务会用到");
  ok(M.pick("给B客户做一份报价单").length === 0, "B 客户任务不会用到 A 客户的偏好");
  M.addCandidates([cand("报价币种", "美元", { customer: "A客户", doc: "报价单", text: "给A客户的报价单都用美元" })], src());
  var c6 = M.pending()[0];
  ok(c6.old && /欧元/.test(c6.old.text), "单值字段换值：候选带上旧值");
  M.confirm(c6.id);
  ok(M.all().length === 1 && /美元/.test(M.all()[0].text), "确认后旧值被替换");
  M.addCandidates([cand("负责区域", "华东", { single: false, text: "我负责华东区" })], src()); M.confirm(M.pending()[0].id);
  M.addCandidates([cand("负责区域", "华南", { single: false, text: "我负责华南区" })], src());
  ok(!M.pending()[0].old, "多值字段允许新增，不当作替换");
  M.addCandidates([cand("负责区域", "华东", { op: "unset" })], src());
  var hd = M.all().filter(function (m) { return m.value === "华东"; })[0];
  ok(hd.status === "paused" && M.pick("华东区的事").every(function (m) { return m.value !== "华东"; }), "精确撤销：旧记忆暂停引用，等待确认");

  log("场景 7：记忆总开关关闭时，聊天页不提炼、不展示（由聊天页判断，这里只核对开关读写）");
  reset();
  M.setEnabled(false);
  ok(!M.enabled(), "总开关可以关闭");
  M.setEnabled(true);
  ok(M.intent("记住，以后回复我用中文") === "以后回复我用中文", "明说“记住”识别出要保存的内容");

  log("\n结果：" + passed + " 通过，" + failed + " 失败");
  if (typeof window !== "undefined") document.getElementById("out").textContent = out.join("\n");
}
var out = [];
if (typeof window !== "undefined") { var _log = log; log = function (s) { out.push(s); }; }
main().catch(function (e) { log("出错：" + e + "\n" + e.stack); failed++; });
