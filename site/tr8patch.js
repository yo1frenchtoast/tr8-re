// Roland TR-8 v1.61 update file patcher: a port of tools/tr8fw.py + tools/tr8patch.py.
// Runs in the browser and in Node (tests/site_check.mjs). No Roland data here: the user
// supplies the official TR8_UPD.BIN (or the zip); patches.json holds only our payloads.

const BASE = 0x60000000;
const APPA = 0x30000, APPB = 0x280000;             // main processor, second processor
const MODULE_BASES = [0x8000, 0x30000, 0x280000]; // updater, appA, appB
const NOP_W = [0xaf, 0xf3, 0x00, 0x80];
// The RTOS pool start (literal at 0x600104A8, stock 0x60280988): patches that use the image above
// the firmware bss move it. When two patches of one build move it, it goes to the higher start
// (tools/tr8patch.py, POOL_SITE).
const POOL_SITE = 0x600104a8, POOL_STOCK = 0x60280988, POOL_END = 0x62000000;

export class PatchError extends Error {}

const u32 = (b, o) => (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)) >>> 0;
const put32 = (b, o, v) => { b[o] = v & 255; b[o + 1] = (v >>> 8) & 255; b[o + 2] = (v >>> 16) & 255; b[o + 3] = (v >>> 24) & 255; };
const sum32 = (b) => { let s = 0; for (let i = 0; i < b.length; i++) s = (s + b[i]) >>> 0; return s; };
const hex = (b) => Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
const unhex = (s) => Uint8Array.from(s.match(/../g) || [], (x) => parseInt(x, 16));

function le32(v) {                                   // a 32-bit word, little-endian
  return new Uint8Array([v & 0xFF, (v >>> 8) & 0xFF, (v >>> 16) & 0xFF, (v >>> 24) & 0xFF]);
}
export function thumbBl(src, dst, link = true) {   // BL, or B.W (a tail call) without link
  const off = dst - (src + 4);
  const s = (off >> 24) & 1, i1 = (off >> 23) & 1, i2 = (off >> 22) & 1;
  const j1 = (~i1 ^ s) & 1, j2 = (~i2 ^ s) & 1;
  const h1 = 0xf000 | (s << 10) | ((off >> 12) & 0x3ff);
  const h2 = (link ? 0xd000 : 0x9000) | (j1 << 13) | (j2 << 11) | ((off >> 1) & 0x7ff);
  return [h1 & 255, h1 >> 8, h2 & 255, h2 >> 8];
}

// Okumura LZSS: 4096 ring, initial position 0xFEE, flag bit 1 = literal.
export function lzss(src, dsize) {
  const ring = new Uint8Array(4096), out = new Uint8Array(dsize);
  let r = 0xfee, n = 0, i = 0, flags = 0;
  while (n < dsize && i < src.length) {
    flags >>>= 1;
    if (!(flags & 0x100)) flags = src[i++] | 0xff00;
    if (flags & 1) {
      const c = src[i++]; out[n++] = c; ring[r] = c; r = (r + 1) & 0xfff;
    } else {
      const b0 = src[i], b1 = src[i + 1]; i += 2;
      const pos = b0 | ((b1 & 0xf0) << 4), ln = (b1 & 0xf) + 2;
      for (let k = 0; k <= ln && n < dsize; k++) {
        const c = ring[(pos + k) & 0xfff]; out[n++] = c; ring[r] = c; r = (r + 1) & 0xfff;
      }
    }
  }
  return { out: out.subarray(0, n), used: i };
}

// Same greedy encoder as tr8fw.lzss_compress (same choices, so the same bytes).
export function lzssCompress(data, onProgress) {
  const MAXD = 4096 - 18, MAXL = 18, n = data.length;
  const heads = new Map();
  const out = new Uint8Array(n + Math.ceil(n / 8) + 16);
  let o = 0, i = 0, nextReport = 0;
  const key = (j) => (data[j] << 16) | (data[j + 1] << 8) | data[j + 2];
  const add = (j) => {
    if (j + 3 <= n) {
      const k = key(j);
      let lst = heads.get(k);
      if (!lst) heads.set(k, (lst = []));
      lst.push(j);
      if (lst.length > 48) lst.shift();
    }
  };
  while (i < n) {
    const flagpos = o++;
    let flag = 0;
    for (let bit = 0; bit < 8; bit++) {
      if (i >= n) break;
      let bestLen = 0, bestJ = 0;
      if (i + 3 <= n) {
        const lst = heads.get(key(i));
        if (lst) {
          for (let x = lst.length - 1; x >= 0; x--) {
            const j = lst[x];
            if (i - j > MAXD) break;
            let l = 3;
            const maxl = Math.min(MAXL, n - i);
            while (l < maxl && data[j + l] === data[i + l]) l++;
            if (l > bestLen) { bestLen = l; bestJ = j; if (l === maxl) break; }
          }
        }
      }
      if (bestLen >= 3) {
        const pos = (0xfee + bestJ) & 0xfff;
        out[o++] = pos & 0xff;
        out[o++] = ((pos >> 4) & 0xf0) | (bestLen - 3);
        for (let k = 0; k < bestLen; k++) add(i + k);
        i += bestLen;
      } else {
        flag |= 1 << bit; out[o++] = data[i]; add(i); i++;
      }
    }
    out[flagpos] = flag;
    if (onProgress && i >= nextReport) { onProgress(i / n); nextReport = i + 65536; }
  }
  return out.slice(0, o);
}

function parseModule(img, base) {
  const name = new TextDecoder("latin1").decode(img.subarray(base, base + 0x28)).split("\0")[0];
  const hsz = u32(img, base + 0x2c), csz = u32(img, base + 0x30), csum = u32(img, base + 0x34), dsz = u32(img, base + 0x3c);
  const payload = img.subarray(base + hsz, base + hsz + csz);
  return { name, hsz, csz, csum, dsz, payload, sumOk: sum32(payload) === csum };
}

function trailer(img) {
  const t = img.length - 16;
  return { first: u32(img, t), last: u32(img, t + 4), bsz: u32(img, t + 8), total: u32(img, t + 12) };
}

// A patched file ends the updater's block range at 0x3AD so that a reflash keeps the logs of
// motion v2, the pattern memory, the conditional trigs and the bar chain (0x3AE000..0x3DFFFF,
// 0xFF padding in Roland's file); see tools/tr8patch.py keep_log.
const KEEP_FROM = 0x3ae;

export function checkContainer(img, lastBlock = 0x3df) {
  if (img.length < 0x300000) throw new PatchError("file too small: not a TR-8 TR8_UPD.BIN");
  const t = trailer(img);
  if (t.total !== img.length - 16 || t.first !== 0x30 || t.last !== lastBlock || t.bsz !== 0x1000)
    throw new PatchError("unexpected trailer: not a TR-8 v1.61 TR8_UPD.BIN");
  for (const b of MODULE_BASES)
    if (!parseModule(img, b).sumOk) throw new PatchError(`module at 0x${b.toString(16)}: byte-sum is wrong (corrupted file)`);
}

async function sha256(bytes) {
  return hex(new Uint8Array(await globalThis.crypto.subtle.digest("SHA-256", bytes)));
}

export async function loadApp(img, manifest) {
  const m = parseModule(img, APPA);
  if (!m.name.startsWith(manifest.app_name))
    throw new PatchError(`unsupported application "${m.name.trim()}": only system v${manifest.version} is supported`);
  const { out } = lzss(m.payload, m.dsz);
  if (out.length !== m.dsz || (await sha256(out)) !== manifest.app_sha256)
    throw new PatchError("the application does not match the official v1.61 (already patched, or another version)");
  return Uint8Array.from(out);
}

// A patch table (spec.tables, e.g. "efx-pick"): bytes of the payload that the user may choose,
// each checked, written over the payload's default (tools/tr8patch.py set_table).
function setTable(app, spec, name, values, log) {
  const t = spec.tables[name];
  if (!Array.isArray(values) || values.length !== t.size || values.some((v) => !Number.isInteger(v) || v < t.min || v > t.max))
    throw new PatchError(`${name}: give ${t.size} values from ${t.min} to ${t.max}`);
  const a = spec.symbols[t.symbol];
  if (!spec.regions.some((r) => r.addr <= a && a + t.size <= r.addr + r.data.length / 2))
    throw new PatchError(`${name}: the table is not in the payload`);
  app.set(values, a - BASE);
  log?.(`  table  ${name} = ${values.join(",")}`);
}

export function applyPatch(app, spec, log, tables = {}) {
  const syms = spec.symbols;
  for (const s of spec.sites) {
    const o = s.addr - BASE, orig = unhex(s.orig);
    if (s.addr === POOL_SITE && s.repl.bytes) {           // the pool start: the higher of the moves
      const cur = u32(app, o), want = u32(unhex(s.repl.bytes), 0);
      if (u32(orig, 0) !== POOL_STOCK || cur < POOL_STOCK || cur >= POOL_END || want < POOL_STOCK)
        throw new PatchError("unexpected bytes at the RTOS pool start");
      put32(app, o, Math.max(cur, want));
      continue;
    }
    for (let k = 0; k < 4; k++)
      if (app[o + k] !== orig[k]) throw new PatchError(`unexpected bytes at 0x${s.addr.toString(16)} (patches cannot be combined?)`);
    app.set(s.repl.bytes ? unhex(s.repl.bytes) : s.repl === "nop" ? NOP_W
            : s.repl.startsWith("ptr:") ? le32((syms[s.repl.slice(4)] | 1) >>> 0)   // a code pointer (Thumb)
            : s.repl.startsWith("b:") ? thumbBl(s.addr, syms[s.repl.slice(2)] & ~1, false)
            : thumbBl(s.addr, syms[s.repl] & ~1), o);
  }
  for (const r of spec.regions) {
    const data = unhex(r.data), a = r.addr;
    if (!spec.allowed.some(([lo, hi]) => lo <= a && a + data.length <= hi))
      throw new PatchError(`payload ${r.section} outside the free regions`);
    if (spec.keep.some(([lo, hi]) => a < hi && lo < a + data.length))
      throw new PatchError(`payload ${r.section} overlaps a protected range`);
    const end = a - BASE + data.length;
    if (end > app.length) {                     // image region above the bss: grow the image
      const grown = new Uint8Array(end);
      grown.set(app);
      app = grown;
    }
    app.set(data, a - BASE);
    log?.(`  ${r.section.padEnd(6)} 0x${a.toString(16)}  ${data.length} bytes`);
  }
  for (const [name, values] of Object.entries(tables))
    if (spec.tables?.[name]) setTable(app, spec, name, values, log);
  for (const r of spec.ram || []) log?.(`  ${r.section.padEnd(6)} 0x${r.addr.toString(16)}  ${r.size} bytes (patch RAM)`);
  for (const s of spec.sites) log?.(`  site   0x${s.addr.toString(16)} -> ${s.repl.bytes ? "0x" + s.repl.bytes : s.repl}`);
  return app;
}

// Recompress one module into out (tools/tr8fw.py pack()).
function packModule(out, base, data, onProgress) {
  const m = parseModule(out, base);
  const comp = lzssCompress(data, onProgress);
  const chk = lzss(comp, data.length);
  if (chk.used !== comp.length || chk.out.length !== data.length || chk.out.some((v, k) => v !== data[k]))
    throw new PatchError("internal error: compressor round trip failed");
  const t = trailer(out);
  const limit = (MODULE_BASES.find((b) => b > base) ?? out.length - 16) - base - m.hsz;
  if (base + m.hsz + comp.length > (t.last + 1) * t.bsz || comp.length > limit)
    throw new PatchError("patched application too big");
  put32(out, base + 0x30, comp.length);
  put32(out, base + 0x34, sum32(comp));
  put32(out, base + 0x3c, data.length);
  const start = base + m.hsz, end = start + Math.max(comp.length, m.csz);
  out.fill(0xff, start, end);
  out.set(comp, start);
}

export function pack(img, newApp, onProgress, newAppB = null) {
  const out = Uint8Array.from(img), t = trailer(img);
  packModule(out, APPA, newApp, newAppB ? (f) => onProgress?.(f / 2) : onProgress);
  if (newAppB) packModule(out, APPB, newAppB, (f) => onProgress?.(0.5 + f / 2));
  if (out.subarray(KEEP_FROM * t.bsz, (t.last + 1) * t.bsz).some((v) => v !== 0xff))
    throw new PatchError("internal error: the blocks kept for the logs are not padding");
  put32(out, out.length - 12, KEEP_FROM - 1);
  return out;
}

// The second processor's image, which only a patch with a "b" part changes (tools/tr8patch.py load_app_b()).
async function loadAppB(img, manifest) {
  const m = parseModule(img, APPB);
  const { out } = lzss(m.payload, m.dsz);
  if (!m.sumOk || (await sha256(out)) !== manifest.appb_sha256)
    throw new PatchError("the second application does not match the official v1.61");
  return Uint8Array.from(out);
}

// Full build: check the input, patch, recompress, re-check the output.
export async function build(img, manifest, names, { log, progress, tables } = {}) {
  checkContainer(img);
  let app = await loadApp(img, manifest);
  log?.("input: TR-8 v1.61 TR8_UPD.BIN, all checks OK");
  // Two patches must not share free memory: one per group, except the add-ons, which each have
  // their own part of the add-on region (checked byte range by byte range, as tools/tr8patch.py).
  const groups = new Set(), used = [];
  for (const name of names) {
    const spec = manifest.patches[name];
    if (!spec) throw new PatchError(`unknown patch ${name}`);
    const mine = spec.regions.map((r) => [r.addr, r.addr + r.data.length / 2]);
    if ((spec.group !== "addon" && groups.has(spec.group)) || mine.some(([lo, hi]) => used.some(([l, h]) => lo < h && l < hi)))
      throw new PatchError("these patches use the same free memory and cannot be combined");
    groups.add(spec.group);
    used.push(...mine);
    log?.(`patch ${name}`);
    app = applyPatch(app, spec, log, tables);
  }
  let appB = null;
  const usedB = [];
  for (const name of names) {
    const spec = manifest.patches[name].b;
    if (!spec) continue;
    const mine = spec.regions.map((r) => [r.addr, r.addr + r.data.length / 2]);
    if (mine.some(([lo, hi]) => usedB.some(([l, h]) => lo < h && l < hi)))
      throw new PatchError("these patches use the same free memory of the second processor and cannot be combined");
    usedB.push(...mine);
    log?.(`patch ${name}, second processor`);
    appB = applyPatch(appB || (await loadAppB(img, manifest)), spec, log);
  }
  log?.(appB ? "compressing the two applications..." : "compressing the application...");
  const out = pack(img, app, progress, appB);
  checkContainer(out, KEEP_FROM - 1);
  log?.("output checked: trailer and module sums OK");
  return out;
}

// Accept the official zip as well: find TR8_UPD.BIN inside it (stored or deflate).
export async function extractUpdate(bytes) {
  if (!(bytes[0] === 0x50 && bytes[1] === 0x4b)) return bytes;
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let eocd = -1;
  for (let i = bytes.length - 22; i >= Math.max(0, bytes.length - 65557); i--)
    if (dv.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
  if (eocd < 0) throw new PatchError("zip file not readable");
  let p = dv.getUint32(eocd + 16, true);
  const count = dv.getUint16(eocd + 10, true);
  for (let e = 0; e < count; e++) {
    const method = dv.getUint16(p + 10, true), csize = dv.getUint32(p + 20, true);
    const nlen = dv.getUint16(p + 28, true), xlen = dv.getUint16(p + 30, true), clen = dv.getUint16(p + 32, true);
    const local = dv.getUint32(p + 42, true);
    const name = new TextDecoder().decode(bytes.subarray(p + 46, p + 46 + nlen));
    p += 46 + nlen + xlen + clen;
    if (!/(^|\/)TR8_UPD\.BIN$/i.test(name)) continue;
    const start = local + 30 + dv.getUint16(local + 26, true) + dv.getUint16(local + 28, true);
    const data = bytes.subarray(start, start + csize);
    if (method === 0) return Uint8Array.from(data);
    if (method !== 8) throw new PatchError("zip compression method not supported");
    const stream = new Blob([data]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }
  throw new PatchError("no TR8_UPD.BIN inside this zip");
}
