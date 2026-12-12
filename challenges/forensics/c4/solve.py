import struct, math
from scapy.all import rdpcap, IP, Raw
from PIL import Image, ImageDraw
sp=[]
for p in rdpcap("files/drone_capture.pcap"):
    if not p.haslayer(Raw): continue
    d=bytes(p[Raw])
    if not d or d[0]!=0xfd: continue
    ln=d[1];msgid=d[7]|(d[8]<<8)|(d[9]<<16);pl=d[10:10+ln]
    if msgid==86 and len(pl)>=16:
        tb,lat,lon=struct.unpack_from("<Iii",pl,0)
        sp.append((lat/1e7,lon/1e7))
print("setpoints",len(sp))
if sp:
    la=[a for a,b in sp];lo=[b for a,b in sp]
    mlat=111000;mlon=111000*math.cos(math.radians(34.48))
    pts=[(b*mlon,a*mlat) for a,b in sp]
    import numpy as np
    a=np.array(pts);x0,x1=a[:,0].min(),a[:,0].max();y0,y1=a[:,1].min(),a[:,1].max()
    sc=6.0
    W=int((x1-x0)*sc)+40;H=int((y1-y0)*sc)+40
    img=Image.new("RGB",(W,H),"white");dr=ImageDraw.Draw(img)
    def xy(x,y):return(20+(x-x0)*sc,H-20-(y-y0)*sc)
    prev=None
    for x,y in pts:
        c=xy(x,y)
        if prev: dr.line([prev,c],fill="black",width=2)
        dr.ellipse([c[0]-2,c[1]-2,c[0]+2,c[1]+2],fill="red")
        prev=c
    img.save("work/setpoints.png")
    print("W,H",W,H)
