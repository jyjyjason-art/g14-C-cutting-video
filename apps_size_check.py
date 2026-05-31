import os
p=r'C:\Users\Junzhang\AppData\Local\Apps'
total=0
files=0
dirs=0
for root, dirnames, filenames in os.walk(p):
    dirs += len(dirnames)
    for name in filenames:
        fp = os.path.join(root, name)
        try:
            total += os.path.getsize(fp)
            files += 1
        except OSError:
            pass
print(total)
print(files)
print(dirs)
