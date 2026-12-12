# programming/c26 (sub-c26)
- tcache(0x30) を safe-linking で辿る: 0x3b0(最新, 後半16B = session 50 nonce 後半) -> 0x380(2番目 = session 50 の鍵)
- memset は -O2 で消去され、0x380 の後半16B が鍵の後半として残存。前半16Bは recent_prefix_cache (0x2a0)
- 鍵材料を escrow (programming-02.ctfd.contest/verify, scope.txt 記載) に1回だけ提示 -> OK。発行鍵は work/session_key.txt に保存（再実行時は通信しない）
- pcap を seq 順に結合、AES-256-GCM(IV=nonce[:12]) 復号、タグ検証成功。TLV の種別0x04 が FLAG
- 種別0x03 の FLAG{type_0x3_is_reserved_and_undefined} は囮（問題文は 0x04 を指定）
- solve.py で再現済み
