import base64
import gzip
import zlib
import pathlib

# Path to the timeline draft_content.json (use Unicode directly)
p = "C:\\Users\\Junzhang\\AppData\\Local\\JianyingPro\\User Data\\Projects\\com.lveditor.draft\\试运行草稿\\Timelines\\5FC5D42A-1498-45ed-9B71-73D00FC05F76\\draft_content.json"

raw = pathlib.Path(p).read_bytes()
print("base64 length:", len(raw))

data = base64.b64decode(raw)
print("decoded len:", len(data), "head hex:", data[:8].hex())

for name, fn in [("gzip", gzip.decompress), ("zlib", zlib.decompress)]:
    try:
        out = fn(data)
        print(name, "ok, startswith:", out[:80])
    except Exception as e:
        print(name, "fail:", e)
