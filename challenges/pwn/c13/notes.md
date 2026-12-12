
## S4 (12:56)
- self_diagnostic(0x4013c9): rbp-0x40 のバッファに read 0x100（canary なし）→ ret2win
- 戻り先を enter_maintenance(0x40130b) に上書き → flag.txt を open/read/write
- オフセット 0x40+8=72、メニューで "1" を送って self_diagnostic に入る
- ローカル(sandbox, dummy flag)で確認 → REMOTE で成功
- flag{r3t2w1n_f1eld_r4d10_c0ns0le}
