// CTFd から問題一覧・問題文・配布ファイルを取り込む（GET のみ）。
// 使い方: 人間が CTFd にログインしたブラウザのタブで、Claude がこのファイルの中身を javascript_exec で実行する
//         （先頭に await を付ける）。新規問題だけ取るときは先に window.__CTFD_SKIP = <ctfd-sync.sh --ids の出力>。
// 結果: 全部を1つの zip（ctfd-bundle-<時刻>.zip、無圧縮）にまとめて1回だけダウンロードする。
//       内蔵ブラウザで保存ダイアログが出ても1回で済む。中身は ctfd-export.json と ctfd-file__<id>__<名前>.ctfdl
// その後: bash tools/ctfd-sync.sh（zip を展開して取り込み・scope.txt 追記まで自動）
// 禁止事項（docs/OPS.md §4）: attempt / unlocks などの POST は絶対に呼ばない。
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const get = async (path) => {
    const r = await fetch(path, { credentials: "same-origin", headers: { Accept: "application/json" } });
    if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
    return r.json();
  };
  // --- 無圧縮 zip を作る（外部ライブラリなし） ---
  const T = new Uint32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
  const crc32 = (u8) => { let c = 0xffffffff; for (let i = 0; i < u8.length; i++) c = T[(c ^ u8[i]) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  const zip = (entries) => {
    const enc = new TextEncoder(), parts = [], central = [];
    let off = 0;
    for (const e of entries) {
      const name = enc.encode(e.name), crc = crc32(e.data), n = e.data.length;
      const h = new DataView(new ArrayBuffer(30));
      h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true);
      h.setUint32(14, crc, true); h.setUint32(18, n, true); h.setUint32(22, n, true); h.setUint16(26, name.length, true);
      parts.push(h.buffer, name, e.data);
      const c = new DataView(new ArrayBuffer(46));
      c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(8, 0x0800, true);
      c.setUint32(16, crc, true); c.setUint32(20, n, true); c.setUint32(24, n, true); c.setUint16(28, name.length, true);
      c.setUint32(42, off, true);
      central.push(c.buffer, name);
      off += 30 + name.length + n;
    }
    const csize = central.reduce((s, b) => s + b.byteLength, 0);
    const end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true); end.setUint16(8, entries.length, true); end.setUint16(10, entries.length, true);
    end.setUint32(12, csize, true); end.setUint32(16, off, true);
    return new Blob([...parts, ...central, end.buffer], { type: "application/zip" });
  };
  const only = window.__CTFD_ONLY || null; // 例: window.__CTFD_ONLY = [12, 15] で一部だけ再取得
  const skip = new Set(window.__CTFD_SKIP || []); // 取り込み済みの id
  const list = (await get("/api/v1/challenges")).data;
  // 解いた問題の id（取り込み済みで skip する問題も含む。一覧の API に入っているので追加のアクセスなし）
  // → import-ctfd.py が board を自動で submitted ok にする（提出結果の記録漏れを防ぐ）
  const solved_ids = list.filter((c) => c.solved_by_me).map((c) => c.id);
  const out = { exported_at: new Date().toISOString(), origin: location.origin, solved_ids, challenges: [] };
  const entries = [], log = [];
  for (const c of list) {
    if (only && !only.includes(c.id)) continue;
    if (skip.has(c.id)) continue;
    const d = (await get(`/api/v1/challenges/${c.id}`)).data;
    const files = [];
    for (const f of d.files || []) {
      const url = new URL(f, location.origin);
      const base = decodeURIComponent(url.pathname.split("/").pop());
      const local = `ctfd-file__${d.id}__${base}.ctfdl`;
      const r = await fetch(url, { credentials: "same-origin" });
      if (r.ok) { entries.push({ name: local, data: new Uint8Array(await r.arrayBuffer()) }); files.push({ name: base, local }); }
      else { files.push({ name: base, error: r.status }); log.push(`file NG ${d.id} ${base} ${r.status}`); }
      await sleep(400);
    }
    out.challenges.push({
      id: d.id, name: d.name, category: d.category, value: d.value, type: d.type,
      description: d.description || "", connection_info: d.connection_info || "",
      tags: (d.tags || []).map((t) => t.value ?? t),
      hints: (d.hints || []).map((h) => ({ id: h.id, cost: h.cost })), // 内容は取得しない（解除しない）
      solves: d.solves ?? c.solves ?? null, solved_by_me: d.solved_by_me ?? c.solved_by_me ?? null,
      files,
    });
    await sleep(250);
  }
  entries.unshift({ name: "ctfd-export.json", data: new TextEncoder().encode(JSON.stringify(out, null, 2)) });
  const stamp = new Date().toTimeString().slice(0, 8).replace(/:/g, "");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(zip(entries));
  a.download = `ctfd-bundle-${stamp}.zip`;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  return { bundle: a.download, challenges: out.challenges.length, files: entries.length - 1, solved: solved_ids.length, errors: log };
})();
