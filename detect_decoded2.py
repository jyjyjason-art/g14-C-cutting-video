import base64
import gzip
import zlib
import json
import pathlib

# 读取 C:\Users\Junzhang\decoded2.json
p = pathlib.Path(r"C:\Users\Junzhang\decoded2.json")
data = p.read_bytes()
print("raw len", len(data), "head16", data[:16].hex())

encs = ["utf-8", "utf-8-sig", "utf-16-le", "utf-16-be", "gbk", "latin1"]
for e in encs:
    try:
        txt = data.decode(e)
        print("decode ok:", e, "preview:", txt[:120].replace("\n", " "))
        try:
            obj = json.loads(txt)
            print("json ok, keys:", list(obj.keys())[:5])
        except Exception as je:
            print("json fail for", e, je)
        break
    except Exception as ex:
        print(e, "fail:", ex)

# 再试 gzip/zlib/base64
for name, fn in [("gzip", gzip.decompress), ("zlib", zlib.decompress)]:
    try:
        buf = fn(data)
        print(name, "len", len(buf), "head16", buf[:16].hex())
    except Exception as ex:
        print(name, "decompress fail:", ex)

try:
    b64 = base64.b64decode(data)
    print("b64 len", len(b64), "head16", b64[:16].hex())
    try:
        txt = b64.decode("utf-8")
        print("b64 utf8 preview:", txt[:120])
    except Exception as ex:
        print("b64 utf8 fail:", ex)
    for name, fn in [("b64+gzip", gzip.decompress), ("b64+zlib", zlib.decompress)]:
        try:
            buf = fn(b64)
            print(name, "len", len(buf), "head16", buf[:16].hex())
        except Exception as ex:
            print(name, "decompress fail:", ex)
except Exception as ex:
    print("base64 decode fail:", ex)
