// Sample mode vs all-rows mode with ClickStack's own TypeScript Drain
// (packages/common-utils/src/drain from upstream/main 0e99abaf9), configured the
// way minePatterns does it: new TemplateMiner(new TemplateMinerConfig()) and
// flattenBody on every body.
//
//   sample   10k random rows (3 seeds), Drain on each raw body
//   stream   Drain on every raw body in time order (no sampling)
//   key2     all rows: two-pass key, Drain on the distinct keys sorted
//   cheap    all rows: digit runs deleted, Drain on the distinct keys sorted
//   cheapR   as cheap, random key order (mean of 2): order sensitivity
//
// found = event types with a Drain group that holds only that type's lines and
// at least 2 lines (sampled lines for sample). GA = grouping accuracy.
import { createReadStream } from 'fs';
import { createInterface } from 'readline';

import { TemplateMinerConfig } from './packages/common-utils/src/drain/config';
import { TemplateMiner } from './packages/common-utils/src/drain/template-miner';

const SPLIT = /[\s=:,()[\]{}"']+/;
const key2 = (l: string) =>
  l
    .trim()
    .split(SPLIT)
    .filter(Boolean)
    .map(t => (/\d/.test(t) ? '<*>' : t))
    .join(' ');
const cheap = (l: string) => l.replace(/[0-9]+/g, '');
const flattenBody = (s: string) =>
  s.replace(/\n/g, ' ').replace(/\s{2,}/g, ' ').trim();

function rng(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function sampleIdx(n: number, k: number, seed: number): number[] {
  const r = rng(seed);
  const a = new Int32Array(n);
  for (let i = 0; i < n; i++) a[i] = i;
  const m = Math.min(k, n);
  for (let i = 0; i < m; i++) {
    const j = i + Math.floor(r() * (n - i));
    const t = a[i];
    a[i] = a[j];
    a[j] = t;
  }
  return Array.from(a.subarray(0, m));
}

function groups(idx: number[], cluster: (i: number) => number) {
  const g = new Map<number, number[]>();
  for (const i of idx) {
    const c = cluster(i);
    const arr = g.get(c);
    if (arr) arr.push(i);
    else g.set(c, [i]);
  }
  return g;
}

function found(g: Map<number, number[]>, truth: string[], minLines: number) {
  const out = new Set<string>();
  for (const idx of g.values()) {
    const t = truth[idx[0]];
    if (idx.length >= minLines && idx.every(i => truth[i] === t)) out.add(t);
  }
  return out.size;
}

function ga(g: Map<number, number[]>, truth: string[]) {
  const size = new Map<string, number>();
  for (const t of truth) size.set(t, (size.get(t) ?? 0) + 1);
  let ok = 0;
  for (const idx of g.values()) {
    const t = truth[idx[0]];
    if (idx.every(i => truth[i] === t) && size.get(t) === idx.length) ok += idx.length;
  }
  return ok / truth.length;
}

function allRows(lines: string[], keyFn: (l: string) => string, order: 'sorted' | number) {
  const keys = lines.map(keyFn);
  let distinct = [...new Set(keys)];
  if (order === 'sorted') distinct.sort();
  else {
    const r = rng(order);
    for (let i = distinct.length - 1; i > 0; i--) {
      const j = Math.floor(r() * (i + 1));
      [distinct[i], distinct[j]] = [distinct[j], distinct[i]];
    }
  }
  const miner = new TemplateMiner(new TemplateMinerConfig());
  const t0 = performance.now();
  const cid = new Map<string, number>();
  for (const k of distinct) cid.set(k, miner.addLogMessage(flattenBody(k)).clusterId);
  const ms = performance.now() - t0;
  const all = lines.map((_, i) => i);
  return { g: groups(all, i => cid.get(keys[i])!), ms, keys: distinct.length };
}

async function load(path: string) {
  const lines: string[] = [];
  const truth: string[] = [];
  const rl = createInterface({ input: createReadStream(path), crlfDelay: Infinity });
  for await (const row of rl) {
    const [e, c] = JSON.parse(row) as [string, string];
    truth.push(e);
    lines.push(c);
  }
  return { lines, truth };
}

async function main() {
  const pad = (s: string | number, w: number) => String(s).padStart(w);
  console.log(
    'dataset'.padEnd(10) +
      pad('types', 6) +
      pad('found:', 8) + pad('sample', 7) + pad('key2', 6) + pad('cheap', 6) +
      pad('GA:', 6) + pad('stream', 7) + pad('key2', 6) + pad('cheap', 6) + pad('cheapR', 7) +
      pad('ms:', 6) + pad('sample', 7) + pad('cheap', 7) + pad('keys', 8),
  );
  const tot = new Array(8).fill(0);
  const files = process.argv.slice(2);
  for (const f of files) {
    const { lines, truth } = await load(f);
    const T = new Set(truth).size;

    let sFound = 0;
    let sMs = 0;
    for (const seed of [1, 2, 3]) {
      const idx = sampleIdx(lines.length, 10_000, seed);
      const miner = new TemplateMiner(new TemplateMinerConfig());
      const t0 = performance.now();
      const cid = new Map<number, number>();
      for (const i of idx) cid.set(i, miner.addLogMessage(flattenBody(lines[i])).clusterId);
      sMs += (performance.now() - t0) / 3;
      sFound += found(groups(idx, i => cid.get(i)!), truth, 2) / T / 3;
    }

    const miner = new TemplateMiner(new TemplateMinerConfig());
    const streamCid = lines.map(l => miner.addLogMessage(flattenBody(l)).clusterId);
    const all = lines.map((_, i) => i);
    const streamGa = ga(groups(all, i => streamCid[i]), truth);

    const k2 = allRows(lines, key2, 'sorted');
    const ch = allRows(lines, cheap, 'sorted');
    let chR = 0;
    for (const seed of [11, 12]) chR += ga(allRows(lines, cheap, seed).g, truth) / 2;

    const v = [
      sFound, found(k2.g, truth, 2) / T, found(ch.g, truth, 2) / T,
      streamGa, ga(k2.g, truth), ga(ch.g, truth), chR,
    ];
    v.forEach((x, i) => (tot[i] += x));
    const p = (x: number) => pad(`${Math.round(x * 100)}%`, 6);
    const q = (x: number) => pad(x.toFixed(2), 6);
    console.log(
      f.split('/').pop()!.replace('.jsonl', '').padEnd(10) + pad(T, 6) + pad('', 8) +
        pad(`${Math.round(v[0] * 100)}%`, 7) + p(v[1]) + p(v[2]) + pad('', 6) +
        pad(v[3].toFixed(2), 7) + q(v[4]) + q(v[5]) + pad(v[6].toFixed(2), 7) + pad('', 6) +
        pad(Math.round(sMs), 7) + pad(Math.round(ch.ms), 7) + pad(ch.keys, 8),
    );
  }
  const n = files.length;
  const m = tot.map(x => x / n);
  console.log(
    'MEAN'.padEnd(10) + pad('', 6) + pad('', 8) +
      pad(`${Math.round(m[0] * 100)}%`, 7) + pad(`${Math.round(m[1] * 100)}%`, 6) + pad(`${Math.round(m[2] * 100)}%`, 6) +
      pad('', 6) + pad(m[3].toFixed(2), 7) + pad(m[4].toFixed(2), 6) + pad(m[5].toFixed(2), 6) + pad(m[6].toFixed(2), 7),
  );
}

main();
