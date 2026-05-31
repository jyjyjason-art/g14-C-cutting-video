import pyJianYingDraft, pathlib, pprint

path = pathlib.Path(pyJianYingDraft.__file__)
print(path)
print(path.read_text(encoding="utf-8"))
