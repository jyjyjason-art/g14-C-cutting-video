import os 
root=r'C:\Users\Junzhang\AppData\Local\Google\Chrome\USERDA~1\Default\SERVIC~1\CACHES~1' 
res=[] 
for d in os.listdir(root): 
    p=os.path.join(root,d) 
    if os.path.isdir(p): 
        for dp,_,fs in os.walk(p): 
            for f in fs: 
                fp=os.path.join(dp,f) 
                try: total+=os.path.getsize(fp) 
                except OSError: pass 
        res.append((total,d)) 
res.sort(reverse=True) 
for total,d in res[:20]: print(f'{d}\t{total}') 
