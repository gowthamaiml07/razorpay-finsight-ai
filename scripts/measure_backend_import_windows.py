import ctypes
from ctypes import wintypes
import app.main
class C(ctypes.Structure):
    _fields_=[("cb",wintypes.DWORD),("faults",wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in ("peak","working","a","b","c","d","e","f","private")]
c=C()
c.cb=ctypes.sizeof(c)
ctypes.windll.kernel32.GetCurrentProcess.restype=wintypes.HANDLE
assert ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(ctypes.windll.kernel32.GetCurrentProcess()),ctypes.byref(c),c.cb)
print("working",c.working,"private",c.private)
