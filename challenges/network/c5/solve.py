# ゲストAP-2F(VLAN10に誤収容)から総務システム 10.10.10.50 への HTTP 応答内の Base64 を復号する
import base64, re, os
from scapy.all import rdpcap, TCP, IP, Raw
for p in rdpcap(os.path.join(os.path.dirname(__file__), "files/capture.pcap")):
    if p.haslayer(Raw) and p.haslayer(IP) and p[IP].src == "10.10.10.50":
        for s in re.findall(rb"[A-Za-z0-9+/]{16,}={0,2}", bytes(p[Raw])):
            try: d = base64.b64decode(s)
            except Exception: continue
            if b"FLAG{" in d: print(d.decode())
