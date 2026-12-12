- 署名方式: k_i = A_i + e_i mod n（A_i = SHA-512("IFF-NONCE-SALT/v1"||challenge_i) mod n は計算可能、e_i は未知の乱数。
  曲線 brainpoolP256r1、公開鍵は pubkey.pem）。intercept.jsonl に20000件の (msg, r, s, t_sign, t_hash)。
  t_sign は e_i のビット長に応じて増える（短いほど速い）→ e_i のビット長(MSBがゼロ)が timing からおおよそ分かる
  バイアス付きノンスの Hidden Number Problem（格子攻撃）で秘密鍵 d を復元する設計と判断。
- 次の一手: t_sign のヒストグラム(51値、2075〜)から段差を数ビットの境界として較正し、各サンプルの e_i ビット長推定値を出す
  → ビット長が小さい(＝信頼度の高い)サンプルから数十〜百件選び、HNP の格子(fpylll等)で d を解く。
  fpylll は venv に未導入(pip install は保留。インストールしてよいか要確認)。sympy だけでの自作LLLは精度的に厳しい。
  その後 auth_capture.pcap の role=guest コマンドのタグと secret 長から HMAC長拡張 or 直接 secret 推定で role=master のタグを偽造し、
  SHA-256(d_bytes32 || forged_tag) を鍵に flag.enc(AES-256-GCM) を復号する2段構成。
- 判断: 本問は格子暗号解析＋タグ偽造の複合で、現状のツールのみでは短時間での再現が難しい。いったん stuck に戻す。

## main-crypto 再開 (11/29)
- 前任の分析を継承。transponder_spec.txt/receiver_spec.txt/patrol_memo.txt/auth_capture.pcap を精査。
- auth_capture.pcap: 4パケットのJSON(command,tag,secret_len)。パケット1のRaw末尾に4バイト長さ+zlib圧縮の"隠しJSON"がもう1件埋まっていた(secret_len=20)。
  パケット2には ident: "FLAG{1ff_h4ndshake_r3play_guest_0k}" が直接埋め込まれているが、これは明らかな囮(導出過程が無い・flog的トラップ)。採用しない。
  → guest候補は計5件(secret_len 20,16,20,20,20)、command文字列は全て同一 "cmd=iff_handshake;id=7F3A;role=guest" だがtagが異なる(=secretがsession毎に異なる random, 長さのみ固定)。
  → 長さ拡張攻撃(SHA-256, pure python実装 work/sha256ext.py で自己テスト済み)で各候補から ";role=master" 拡張のforged tagを計算し、
    SHA-256(d_bytes32||forged_tag) をAES-256-GCM鍵として試す(work/forge_and_decrypt.py)。どの候補が正しいかはGCMタグ検証で機械的に判定できる。
- d復元: HNPラティス攻撃を設計(work/hnp_attack.py)。
  e_i ≡ u_i + t_i*d (mod n), u_i=s_i^-1*h_i-A_i, t_i=s_i^-1*r_i。(m+1)次元整数格子
  (対角n、最終行=[t_1..t_m,1])をLLL/BKZ簡約し、fpylll CVP.closest_vector でtarget=(u_1..u_m,0)に対するCVPを解く。
  解ベクトルの最終成分がdになる(他行は最終列0、d行のみ1なので基底独立に成立)。d*G==Qで検証。
- t_sign(2075〜2350, 5刻み51値)のバイアス分類: ローカル(ts近傍401件)の最小値を「床」とし、excess=t_sign-局所最小 でビット長の相対順位付け
  (絶対ビット長は不明だが、Babai/CVPは相対的に小さいe_iを選べれば絶対境界Bを明示しなくても成立する設計のため、まずexcess最小150件で試行)。
- track.jsonl/patrol_memo: 高度6km→2kmの緩降下、距離60-150km。t_hashは2R/c込みで測距に使えない旨の記載があり、
  t_signは伝搬遅延相殺済み(クリーン)との注記。今回のバイアス分類にはt_signのみ使用し、track.jsonlは現時点では未使用
  (binned meanのドリフトが時間に対して非単調で、高度の単調降下と素朴には一致しないため、altitude回帰は保留)。
- 実行中: hnp_attack.py (W=401, m=150) で初回LLL+CVP試行。

## 中断時点のステータス (main-crypto)
- HNP格子攻撃 (work/hnp_attack.py, W=401, m=150) をバックグラウンドで実行中(PID 315012, ログ /tmp/claude-1000/hnp_run1.log)。
  curve sanity check (G,Qが曲線上, n*G=O) は実装済みだが未確認(出力バッファリングで未反映)。
  1回目の試行(timeout付き, exit code 0)はd_found.txtを生成せず失敗(LLL+BKZ双方とも d*G==Q に一致しなかった)。
  原因候補: (a) m=150/W=401のサンプル選定(excess最小)がまだ十分にe_iの小さいサンプルを捉えていない、
  (b) 格子構成(行m=[t_1..t_m,1], CVP target=(u_1..u_m,0))自体に誤りがある可能性、(c) BKZのblock_size=20が不十分。
- 次の一手: ログ確認後、mやWを変えて再試行(m=80,200など)。格子構成の正しさをまず「人工的に小さいeを使った自己テスト」
  (既知dで合成データを作り、同じ格子・CVPコードで復元できるか)で検証するのが最優先(本番データでの失敗がロジック誤りかサンプル選定の問題か切り分けるため)。
- pcap/HMAC長さ拡張(work/sha256ext.py)は自己テスト済みで準備完了。d復元後はwork/forge_and_decrypt.pyで
  5件のguestタグ候補全てを総当たりし、AES-GCMタグ検証で正しい候補を機械的に判定する設計。

## S4 (13:3x) 続き。HNP格子攻撃、構築は固まったが未成功
- 曲線 order n は ecdsa ライブラリの BRAINPOOLP256r1.order で取得可能（pycryptodome は brainpool 未対応）
- t_i = s^-1*r mod n, a_i = s^-1*h - A mod n として e_i ≡ t_i*d + a_i (mod n) の HNP 式を構築（work/lattice.py 等）
- 候補選定: t_sign を ts でソートし「suffix-min」（時刻tからNまでの最小値）を drift込みの下限ベースラインとして使用
  → resid=0（そのbase_sufに一致=ローカル最小）の47サンプルを最有力候補とした（work/hnp_data3.json）
- 格子構成でバグを特定・修正済み: a_i 行の符号は負号なし（+a_i）が正しい（work/sim_debug.py で代数的に検証済み）
- ただし (m+2)次元で d と embedding定数Qをそのまま座標に持つ構成は、ガウス予想のヒューリスティックで
  target ベクトルが「短い」とは限らないと判明（d がフルサイズのため）。正しくは Babai's Nearest Plane で
  CVP として解く必要がある（(m+1)次元の格子 + ターゲット (a_1..a_m,0) に対して babai 丸め）
- work/babai.py に Babai 実装を書いたが、sim_test2.py が import babai に失敗（スクリプトを同じ work/ に
  置いているのに ModuleNotFoundError。原因未確認 — venv の -I フラグが sys.path にカレントディレクトリを
  含めない可能性。`python -I` の `-I` は isolated mode で script のディレクトリを sys.path に入れない設計
  (PEP 579/572 ではなく CPython の isolated mode の既知の挙動)。次の一手は sys.path.insert(0,".") を
  追加するか、1ファイルにまとめる）
- 次にやること:
  1. sim_test2.py の import を直すか1ファイル化し、まず合成データ（既知 d, 既知 B）で Babai CVP が
     正しく d を復元できるか検証する
  2. 合成データで成功したら、実データ（resid=0 の47候補、m=10,20,30などで試す。B 不要、CVPなので
     候補選定の質がそのまま e_i の小ささに効く）で実行し、d を復元して pubkey と照合
  3. d 復元後: auth_capture.pcap から role=guest の (command, tag) を解析し、SHA-256 長さ拡張攻撃で
     role=master のタグを偽造（secret 長は既知とのこと、要 pcap 再確認）
  4. SHA256(d_bytes32 || forged_tag_bytes) を鍵に flag.enc(AES-256-GCM) を復号
- 時間がかかる複合問題。次のセッションは上記1から再開すること

## main (14:5x) 重要な再検討: バイアスの大きさの見直し + hnp_v2.py 自己テスト成功

- **hnp_v2.py**（新HNP構成: t0/a0 pivotで(m-1)次元に縮約、LLL+純Python Babai nearest-plane）の自己テストは
  m=5〜40, B=2^10〜2^40 の全パターンで **match=True**（格子構成・Babaiの実装は正しいと確認）。
  旧 selftest_hnp.py (別構成、58分CPU消費で全滅) は停止試行(kill拒否のため稼働継続中だが無視してよい、hnp_v2系に移行)。
- しかし real data (hnp_data3.json, resid==0 の47件、t_sign昇順ソート)に適用すると m=5..47 の全てで **不一致**。
- **原因を再検討**: transponder_spec.txt に明記: `e_i = <ハードウェアRNGの出力, [1, n) の範囲>`。
  つまり e_i は **n全体にわたる一様乱数**であり、最初の判断（"e_iは小さい値に限定される設計"）は誤り。
  - t_sign の分布(51個の離散値、2075刻み5)での各バケットのサンプル数: 2075→3件, 2080→14, 2085→58, 2090→129, 2095→361, 2100→464,...
  - これは「e_iのビット長が小さいほど珍しい」という一様分布の統計と整合する。が、問題は **どれだけ小さいか**:
    N=20000個の一様乱数(範囲[1,n), nは256bit)の中での「最小値のビット長」は期待値的に約 256 - log2(20000) ≈ 241.7 bit。
    つまり最速バケット(3件)が指す e_i の実際のビット長は **0近辺ではなく約240前後**(nから見て約15bitだけ小さい)の可能性が高い。
  - これが正しければ、1サンプルあたりの有効バイアスはごく小さい(15〜20bit程度)。HNP成立には
    m * (有効バイアスbit数) > bit長(n)=256 が目安なので、理論上は m≈15〜20件で足りるはずだが、
    実際にはLLLでは精度不足でBKZ(大きいblock_size)が必要になる可能性が高い。
  - **次の一手**: (a) resid==0の47件だけでなく、t_signが「ある閾値以下」の全データ(20000件中の低いバケットを広く)を
    使い、mを増やして(100件規模)再試行。(b) LLLでなくBKZ(block_size=30-40程度)で再試行。
    (c) 「ビット長バケット→実際のビット長」のマッピングを、上記の極値統計(期待値241.7)を使って定量的に
    キャリブレーションし直す(単純な「5bit刻み」仮説は誤りだった可能性が高い)。
  - 時間がかかる見積り: BKZ(block_size=30, dim~50-100)は数分〜数十分かかる可能性がある。事前に小さい次元で
    時間を見積もってから本番実行すること。
