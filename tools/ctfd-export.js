// CTFd から問題一覧・問題文・配布ファイルを取り込む（GET のみ）。
// 使い方: 人間が CTFd にログインした内蔵ブラウザのタブで、Claude がこのファイルの中身を javascript_exec で実行する。
// 結果: ~/ダウンロード に ctfd-export.json と ctfd-file__<id>__<ファイル名>.ctfdl が保存される。
// その後: python3 tools/import-ctfd.py ~/ダウンロード/ctfd-export.json
// 禁止事項（AGENTS.md）: attempt / unlocks などの POST は絶対に呼ばない。
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const get = async (path) => {
    const r = await fetch(path, { credentials: "same-origin", headers: { Accept: "application/json" } });
    if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
    return r.json();
  };
  const save = (blob, name) => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  };
  const only = (window.__CTFD_ONLY || null); // 例: window.__CTFD_ONLY = [12, 15] で一部だけ再取得
  const list = (await get("/api/v1/challenges")).data;
  const out = { exported_at: new Date().toISOString(), origin: location.origin, challenges: [] };
  const log = [];
  for (const c of list) {
    if (only && !only.includes(c.id)) continue;
    const d = (await get(`/api/v1/challenges/${c.id}`)).data;
    const files = [];
    for (const f of d.files || []) {
      const url = new URL(f, location.origin);
      const base = decodeURIComponent(url.pathname.split("/").pop());
      const local = `ctfd-file__${d.id}__${base}.ctfdl`; // .exe などをブラウザに止められないよう拡張子を付ける
      const r = await fetch(url, { credentials: "same-origin" });
      if (r.ok) { save(await r.blob(), local); files.push({ name: base, local }); }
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
  save(new Blob([JSON.stringify(out, null, 2)], { type: "application/json" }), "ctfd-export.json");
  return { challenges: out.challenges.length, files: out.challenges.reduce((n, c) => n + c.files.length, 0), errors: log };
})();
