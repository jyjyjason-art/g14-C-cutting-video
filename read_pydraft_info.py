import pkgutil
import pyJianYingDraft
import pkg_resources
import pathlib

print("package file:", pyJianYingDraft.__file__)
print("entry_points:", pkg_resources.get_entry_map("pyJianYingDraft"))
mods = [m.name for m in pkgutil.iter_modules([str(pathlib.Path(pyJianYingDraft.__file__).parent)])]
print("modules:", mods)
