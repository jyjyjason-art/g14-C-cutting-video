import os
THRESHOLD = 1 << 30
def dir_size(root):
    total = 0
    stack = [root]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                    except Exception:
                        pass
        except Exception:
            pass
    return total

results = []
for entry in os.scandir('C:\\'):
    try:
        if not entry.is_dir(follow_symlinks=False):
            continue
        size = dir_size(entry.path)
        if size > THRESHOLD:
            results.append((size, entry.path))
    except Exception:
        pass

for size, path in sorted(results, reverse=True):
    print(f'{path} 
