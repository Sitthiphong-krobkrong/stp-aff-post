// STP Picks dashboard Worker (read-only monitor)
//   POST /api/sync  Bearer SYNC_TOKEN -> replace snapshot ใน D1 (Mac เท่านั้น)
//   GET  /api/data  Bearer DASH_TOKEN -> snapshot ทั้งหมดให้ UI
// ไม่มี endpoint ที่สั่ง action ใด ๆ; ไม่เก็บ FB token / affiliate URL (sync script whitelist มาแล้ว + validate ซ้ำที่นี่)

const MAX_BODY = 1_000_000;
const MAX_ROWS = 2000;
const JSON_HEADERS = { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" };

export const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: JSON_HEADERS });

// เทียบ secret แบบ constant-time (เทียบ SHA-256 digest ความยาวเท่ากันเสมอ); ไม่ตั้ง secret = ปฏิเสธทุกอย่าง
export async function tokenOk(request, expected) {
  if (!expected || expected.length < 8) return false;
  const given = (request.headers.get("authorization") || "").replace(/^Bearer\s+/i, "");
  const enc = new TextEncoder();
  const [a, b] = await Promise.all([
    crypto.subtle.digest("SHA-256", enc.encode(given)),
    crypto.subtle.digest("SHA-256", enc.encode(expected)),
  ]);
  const x = new Uint8Array(a), y = new Uint8Array(b);
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x[i] ^ y[i];
  return diff === 0;
}

const str = (v, n) => (typeof v === "string" ? v.slice(0, n) : null);
const int = (v) => (Number.isFinite(v) ? Math.trunc(v) : null);
const nz = (v) => int(v) ?? 0;
const num = (v) => (Number.isFinite(v) ? v : null);
const URL_LIKE = /https?:\/\/|shopee\.|shope\.ee/i;

// validate + normalize payload; throw Error(msg) ถ้าไม่ผ่าน
export function normalize(s) {
  if (!s || typeof s !== "object") throw new Error("body must be object");
  for (const k of ["posts", "usage", "jobs"]) {
    if (!Array.isArray(s[k]) || s[k].length > MAX_ROWS) throw new Error(`${k} must be array <= ${MAX_ROWS}`);
  }
  const posts = s.posts.map((p) => {
    if (!str(p.folder, 120) || !/^\d{4}-\d{2}-\d{2}$/.test(p.date) || !/^\d{2}:\d{2}$/.test(p.slot)) throw new Error("bad post row");
    if (!["ready", "scheduled", "published"].includes(p.status)) throw new Error("bad status");
    const row = [str(p.folder, 120), p.date, p.slot, p.status, str(p.item_id, 20), str(p.name, 40), str(p.variant, 2),
      str(p.sub_id, 60), str(p.hook, 50), nz(p.clicks_real), nz(p.clicks_total), int(p.views), int(p.reactions), int(p.comments)];
    if (row.some((v) => typeof v === "string" && URL_LIKE.test(v))) throw new Error("url-like text rejected");
    return row;
  });
  // คอลัมน์คลิกใน D1 เป็น NOT NULL: เก็บ "ไม่มีข้อมูล" เป็นรายชื่อ folder ใน meta (ไม่ต้อง migrate)
  const unknown = s.posts.filter((p) => p.clicks_real === null).map((p) => str(p.folder, 120));
  const usage = s.usage.map((u) => [str(u.day, 10), nz(u.claude_tokens), nz(u.claude_active_min), num(u.script_min) ?? 0, nz(u.script_runs), nz(u.codex_tokens)]);
  if (usage.some((r) => !/^\d{4}-\d{2}-\d{2}$/.test(r[0]))) throw new Error("bad usage day");
  const jobs = s.jobs.map((j) => [str(j.job, 40), str(j.last_run, 30), num(j.age_h), j.ok ? 1 : 0]);
  if (jobs.some((r) => !r[0])) throw new Error("bad job");
  const kinds = s.click_kinds === null ? null : {};
  if (kinds) for (const k of ["real", "pre", "other", "self"]) kinds[k] = nz((s.click_kinds || {})[k]);
  const subs = (Array.isArray(s.sub_clicks) ? s.sub_clicks : []).slice(0, 30).map((x) => ({ sub_id: str(x.sub_id, 60) || "", clicks: nz(x.clicks) }));
  const insights = normalizeInsights(s.insights);
  return { posts, unknown, usage, jobs, kinds, subs, insights, generated_at: str(s.generated_at, 40) || "" };
}

// insights (hook/A-B/tune): whitelist ทีละ field + ตัด URL-like ทิ้งทั้งก้อน; ไม่มี/พัง = ว่าง (ไม่ทำให้ sync ล้ม)
const txt = (v, n) => { const t = str(v, n); if (t && URL_LIKE.test(t)) throw new Error("url-like text rejected"); return t; };
const mix = (m) => Object.fromEntries(Object.entries(m && typeof m === "object" ? m : {}).slice(0, 12).filter(([, v]) => Number.isFinite(v)).map(([k, v]) => [txt(k, 20), v]));
const arm = (a) => ({ arm: txt(a.arm, 20), posts: nz(a.posts), posts_with_views: nz(a.posts_with_views), views: nz(a.views), clicks: int(a.clicks),
  clicks_all: int(a.clicks_all), per_1k: num(a.per_1k), p_best: num(a.p_best), enough: !!a.enough });
export function normalizeInsights(i) {
  if (!i || typeof i !== "object") return null;
  const list = (v, f) => (Array.isArray(v) ? v.slice(0, 30).map(f) : []);
  const t = i.tune && typeof i.tune === "object" ? i.tune : {};
  const act = t.active || {}, pen = t.pending;
  return {
    hooks: list(i.hooks, arm), ab: list(i.ab, arm),
    recent: list(i.recent, (r) => ({ date: txt(r.date, 10), slot: txt(r.slot, 5), name: txt(r.name, 40), variant: txt(r.variant, 2),
      hook_type: txt(r.hook_type, 20), hook: txt(r.hook, 50), views: int(r.views), clicks: int(r.clicks) })),
    tune: {
      active: { rev: nz(act.rev), hook_mix: mix(act.hook_mix), slot_best: txt(act.slot_best, 5) },
      pending: pen && typeof pen === "object" ? { id: txt(pen.id, 12), changed: !!pen.changed, hook_mix: mix(pen.hook_mix), slot_best: txt(pen.slot_best, 5),
        created: txt(pen.created, 30), reason_hook: txt(pen.reason_hook, 120), reason_slot: txt(pen.reason_slot, 120) } : null,
    },
    thresholds: { min_posts: nz((i.thresholds || {}).min_posts), min_views: nz((i.thresholds || {}).min_views), min_clicks: nz((i.thresholds || {}).min_clicks) },
  };
}

export async function handleSync(request, env) {
  if (!(await tokenOk(request, env.SYNC_TOKEN))) return json({ error: "unauthorized" }, 401);
  const len = Number(request.headers.get("content-length") || 0);
  if (len > MAX_BODY) return json({ error: "too large" }, 413);
  let n;
  try {
    const text = await request.text();
    if (text.length > MAX_BODY) return json({ error: "too large" }, 413);
    n = normalize(JSON.parse(text));
  } catch (e) {
    return json({ error: "invalid payload", detail: String(e.message).slice(0, 100) }, 400);
  }
  const db = env.DB;
  const st = [db.prepare("DELETE FROM posts"), db.prepare("DELETE FROM usage"), db.prepare("DELETE FROM jobs")];
  for (const r of n.posts) st.push(db.prepare("INSERT INTO posts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)").bind(...r));
  for (const r of n.usage) st.push(db.prepare("INSERT INTO usage VALUES (?,?,?,?,?,?)").bind(...r));
  for (const r of n.jobs) st.push(db.prepare("INSERT INTO jobs VALUES (?,?,?,?)").bind(...r));
  const meta = { generated_at: n.generated_at, synced_at: new Date().toISOString(), click_kinds: JSON.stringify(n.kinds), click_unknown: JSON.stringify(n.unknown), sub_clicks: JSON.stringify(n.subs), insights: JSON.stringify(n.insights || {}) };
  for (const [k, v] of Object.entries(meta)) st.push(db.prepare("INSERT OR REPLACE INTO meta VALUES (?,?)").bind(k, v));
  await db.batch(st); // D1 batch = transaction: ล้มกลางทาง = rollback ข้อมูลเก่ายังอยู่
  return json({ ok: true, posts: n.posts.length });
}

export async function handleData(request, env) {
  if (!(await tokenOk(request, env.DASH_TOKEN))) return json({ error: "unauthorized" }, 401);
  const db = env.DB;
  const [posts, usage, jobs, meta] = await db.batch([
    db.prepare("SELECT * FROM posts ORDER BY date, slot"),
    db.prepare("SELECT * FROM usage ORDER BY day"),
    db.prepare("SELECT * FROM jobs ORDER BY job"),
    db.prepare("SELECT key, value FROM meta"),
  ]);
  const m = Object.fromEntries(meta.results.map((r) => [r.key, r.value]));
  const parse = (v, d) => { try { return JSON.parse(v); } catch { return d; } };
  const unknown = new Set(parse(m.click_unknown, []));
  const rows = posts.results.map((p) => (unknown.has(p.folder) ? { ...p, clicks_real: null, clicks_total: null } : p));
  return json({
    generated_at: m.generated_at || null, synced_at: m.synced_at || null,
    click_kinds: parse(m.click_kinds, {}), sub_clicks: parse(m.sub_clicks, []), insights: parse(m.insights, null),
    posts: rows, usage: usage.results, jobs: jobs.results.map((j) => ({ ...j, ok: !!j.ok })),
  });
}

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);
    try {
      if (pathname === "/api/sync") return request.method === "POST" ? await handleSync(request, env) : json({ error: "method" }, 405);
      if (pathname === "/api/data") return request.method === "GET" ? await handleData(request, env) : json({ error: "method" }, 405);
      if (pathname.startsWith("/api/")) return json({ error: "not found" }, 404);
    } catch (e) {
      console.error("worker error", e && e.message);
      return json({ error: "internal" }, 500);
    }
    return env.ASSETS.fetch(request);
  },
};
