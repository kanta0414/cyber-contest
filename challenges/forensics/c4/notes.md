- 全UDP=MAVLink v2。3号機(192.168.50.103)は不正なGCS(192.168.50.66)から SET_POSITION_TARGET_GLOBAL_INT(msgid 86)を185点受信。
  その setpoint の緯度経度を順に結ぶと空に文字を描く(スカイライティング)。solve.py(work/setp.py)で描画 → FLAG{SKY_HIJACKER}。
  実際の飛行telemetry(GLOBAL_POSITION_INT=33)はGPSノイズで読みにくいが、攻撃者の指令setpointはクリーンで明瞭。確信度: 高
