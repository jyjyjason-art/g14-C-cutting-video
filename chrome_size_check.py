import os
from collections import defaultdict
p=r'C:\Users\Junzhang\AppData\Local\Google\Chrome\User Data'
total=0
top=defaultdict(int)
for root, dirs, files in os.walk(p):
    rel=os.path.relpath(root,p)
    topname=rel.split(os.sep)[0] if rel != '.' else '.'
    for f in files:
        fp=os.path.join(root,f)
        try:
            s=os.path.getsize(fp)
            total+=s
            top[topname]+=s
        except OSError:
            pass
print(total)
for k,v in sorted(top.items(), key=lambda kv: kv[1], reverse=True)[:15]:
    print(k, v, sep='|')
