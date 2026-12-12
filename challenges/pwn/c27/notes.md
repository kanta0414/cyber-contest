
## S4 (13:04)
- record は malloc(0x10)、record[0]=unit ポインタ。cmd_advanced は record[0]+0x10=='S' を要求
- rank は OP では C→B→A までしか上がらない（S に到達しない）→ UAF/type confusion
- unit は malloc(0x38)。DISBAND で free 後、同サイズの NOTE で chunk 再利用 → offset 0x10='S'
- 宙ぶらりんの record 経由で ADVANCED が flag.txt を読む
- リモートは ws://pwn-04.ctfd.contest/websockify（websockify, subprotocol binary, stdio 中継）
- stdlib だけの最小 WS クライアントで solve.py 実装 → 成功
- FLAG{r3c0rd5_mu5t_n0t_0utl1v3_un1t5}
