d=open('files/enc.bin','rb').read()
k=bytes(a^b for a,b in zip(d,b'flag'))
print(k, bytes(c^k[i%4] for i,c in enumerate(d)).decode())
