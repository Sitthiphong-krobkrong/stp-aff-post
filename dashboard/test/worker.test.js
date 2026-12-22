import { test } from "node:test";
import assert from "node:assert/strict";
import worker, { normalize, tokenOk } from "../src/worker.js";

const post = { folder: "2026-12-12_2100-mop", date: "2026-12-12", slot: "21:00", status: "scheduled", item_id: "22222222",
  name: "mop", variant: "B", sub_id: "x-fb-B", hook: "hi", clicks_real: 1, clicks_total: 2, views: null, reactions: null, comments: null };
const snap = (over = {}) => ({ generated_at: "t", posts: [post], usage: [{ day: "2026-12-10", claude_tokens: 5 }], jobs: [{ job: "check-ready", ok: true }],
  click_kinds: { real: 1 }, sub_clicks: [], ...over });

function fakeDb() {
  const log = [];
  const stmt = (sql) => ({ bind: (...a) => ({ sql, a }), sql });
  return { log, prepare: (sql) => stmt(sql), batch: async (s) => { log.push(s.map((x) => x.sql)); return s.map(() => ({ results: [] })); } };
}
const env = (db = fakeDb()) => ({ DB: db, SYNC_TOKEN: "sync-secret-1", DASH_TOKEN: "view-secret-1", ASSETS: { fetch: () => new Response("asset") } });
const req = (path, { method = "GET", token, body } = {}) =>
  new Request("https://x.dev" + path, { method, headers: token ? { authorization: `Bearer ${token}` } : {}, body });

test("tokenOk rejects unset/short/wrong, accepts exact", async () => {
  assert.equal(await tokenOk(req("/", { token: "abc" }), undefined), false);
  assert.equal(await tokenOk(req("/", { token: "short" }), "short"), false);
  assert.equal(await tokenOk(req("/", { token: "wrong-secret-1" }), "view-secret-1"), false);
  assert.equal(await tokenOk(req("/", { token: "view-secret-1" }), "view-secret-1"), true);
});

test("sync requires SYNC_TOKEN; view token cannot write", async () => {
  const e = env();
  assert.equal((await worker.fetch(req("/api/sync", { method: "POST", body: "{}" }), e)).status, 401);
  assert.equal((await worker.fetch(req("/api/sync", { method: "POST", token: "view-secret-1", body: JSON.stringify(snap()) }), e)).status, 401);
  const ok = await worker.fetch(req("/api/sync", { method: "POST", token: "sync-secret-1", body: JSON.stringify(snap()) }), e);
  assert.equal(ok.status, 200);
  assert.equal(e.DB.log.length, 1); // batch เดียว = transaction
});

test("data requires DASH_TOKEN; sync token cannot read", async () => {
  const e = env();
  assert.equal((await worker.fetch(req("/api/data"), e)).status, 401);
  assert.equal((await worker.fetch(req("/api/data", { token: "sync-secret-1" }), e)).status, 401);
  assert.equal((await worker.fetch(req("/api/data", { token: "view-secret-1" }), e)).status, 200);
});

test("rejects url-like text, bad status, bad json, wrong method", async () => {
  const e = env();
  const send = (b) => worker.fetch(req("/api/sync", { method: "POST", token: "sync-secret-1", body: typeof b === "string" ? b : JSON.stringify(b) }), e);
  assert.equal((await send(snap({ posts: [{ ...post, hook: "see https://s.shopee.co.th/x" }] }))).status, 400);
  assert.equal((await send(snap({ posts: [{ ...post, status: "weird" }] }))).status, 400);
  assert.equal((await send("not json")).status, 400);
  assert.equal(e.DB.log.length, 0); // payload เสีย = ไม่แตะ DB
  assert.equal((await worker.fetch(req("/api/data", { method: "POST", token: "view-secret-1" }), e)).status, 405);
});

test("unknown /api path 404, other paths go to assets", async () => {
  const e = env();
  assert.equal((await worker.fetch(req("/api/nope"), e)).status, 404);
  assert.equal(await (await worker.fetch(req("/"), e)).text(), "asset");
});

test("normalize caps and coerces", () => {
  const n = normalize(snap({ posts: [{ ...post, clicks_real: "x", views: 3.9 }] }));
  assert.equal(n.posts[0][9], 0);
  assert.equal(n.posts[0][11], 3);
  assert.throws(() => normalize({ posts: [], usage: [], jobs: Array(2001).fill({ job: "a" }) }));
});

test("insights: normalized, stored in meta, url-like rejected", async () => {
  const ins = { hooks: [{ arm: "question", posts: 3, views: 100, clicks: 2, per_1k: 20, p_best: 0.5, enough: false }], ab: [],
    recent: [{ date: "2026-12-10", slot: "12:00", name: "x", variant: "A", hook_type: "other", hook: "hi", views: null, clicks: 0 }],
    tune: { active: { rev: 1, hook_mix: { question: 0.5 } }, pending: null }, thresholds: { min_posts: 6 }, evil: "https://x.y" };
  const n = normalize(snap({ insights: ins }));
  assert.equal(n.insights.hooks[0].arm, "question");
  assert.equal(n.insights.evil, undefined);
  assert.equal(normalize(snap()).insights, null);
  assert.throws(() => normalize(snap({ insights: { ...ins, hooks: [{ arm: "shopee.co.th/x" }] } })));
  assert.throws(() => normalize(snap({ insights: { ...ins, tune: { active: {}, pending: { reason_hook: "see https://s.shopee.co.th/x" } } } })));
  const e = env();
  const ok = await worker.fetch(req("/api/sync", { method: "POST", token: "sync-secret-1", body: JSON.stringify(snap({ insights: ins })) }), e);
  assert.equal(ok.status, 200);
});

test("no click data stays null through sync and read, real zero stays 0", async () => {
  const gap = { ...post, folder: "gap", clicks_real: null, clicks_total: null };
  const n = normalize(snap({ posts: [{ ...post, clicks_real: 0 }, gap], click_kinds: null,
    insights: { ab: [{ arm: "B", clicks: null, clicks_all: null }], recent: [{ clicks: null }] } }));
  assert.deepEqual(n.unknown, ["gap"]);
  assert.equal(n.kinds, null);
  assert.equal(n.insights.ab[0].clicks, null);
  assert.equal(n.insights.recent[0].clicks, null);
  const db = fakeDb();
  db.batch = async () => [
    { results: [{ folder: "gap", clicks_real: 0, clicks_total: 0 }, { folder: "zero", clicks_real: 0, clicks_total: 0 }] },
    { results: [] }, { results: [] }, { results: [{ key: "click_unknown", value: '["gap"]' }, { key: "click_kinds", value: "null" }] },
  ];
  const d = await (await worker.fetch(req("/api/data", { token: "view-secret-1" }), env(db))).json();
  assert.equal(d.posts[0].clicks_real, null);
  assert.equal(d.posts[1].clicks_real, 0);
  assert.equal(d.click_kinds, null);
});
