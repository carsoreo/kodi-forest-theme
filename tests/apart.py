"""Imported before anything of the theme: no test may read or write the settings of the machine it runs on. The theme's files are under
/userdata/system on a box, and on Windows that is C:\\userdata\\system, which can be there too. FOREST_ROOT puts a folder of the
tests in front of it, for this process and for every one it starts."""
import atexit, os, shutil, tempfile

ROOT = tempfile.mkdtemp(prefix="forest-tests-"); atexit.register(shutil.rmtree, ROOT, True)
os.environ.update(FOREST_KODI="no-kodi", FOREST_KODI_PORT="0")      # nor may one look for, talk to or close a Kodi that is open here: nothing answers at port 0
os.environ["FOREST_ROOT"] = ROOT.replace("\\", "/")
