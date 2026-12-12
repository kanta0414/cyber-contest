# c20 notes (sub-net)
- 社外側(outside.pcap)を px01/px02 の鍵ログで復号。/report/submit の POST は3件
  - tcp.stream 12 SK-0110 総務部 group 4588 (X25519MLKEM768) R25-1007-9U7GYP
  - tcp.stream 16 SK-0730 品質保証部 group 4588 R25-1007-LLJDHU
  - tcp.stream 19 SK-0410 設計部 group 29 (X25519のみ, px02経由, ClientHelloも4588を提示せず) R25-1007-FJEWRV
- 相手 www.supplier-gate.jp は他接続で4588を選んでいるので監査基準3の除外には当たらない
- 社内側の POST 時刻(10.20.0.21 / .33 / .140)と社外側3件の POST 時刻が対応(ずれ約0.1秒以内)。10.20.0.42 は画面閲覧のみ
- 囮: 社内側で旧版Chrome(.42)が試験方式25497を提示して29になっているが、社内区間であり、社外側は4588
- 再現: ~/ctf/.venv/bin/python -I solve.py
