
## main (13:1x) 解決
- 脆弱性: REQUEST の TOCTOU 競合。used チェックと used=True セットの間に time.sleep(0.1) があり排他なし。
- 攻略: START→STATUS で必要二名確認→各々 CHALLENGE で nonce 取得→別々の接続2本で REQUEST を Barrier で同時送信。
  両スレッドが used=False を読んでから両方 approvals に追加される→ OPEN で二名承認成立。
- 一発成功。FLAG{r4ce_won_the_two_person_rule}（確信度: 高、OPEN がサーバから直接開示）
