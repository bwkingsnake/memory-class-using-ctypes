import os
import time
import ctypes
from ctypes import wintypes

#WINDOWSAPI

#user32
user32   = ctypes.WinDLL("user32", use_last_error=True)
user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND,ctypes.POINTER(ctypes.c_wchar),ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND,wintypes.LPDWORD]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
#kernel32
Kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
Kernel32.OpenProcess.argtypes = [wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
Kernel32.OpenProcess.restype = wintypes.HANDLE
Kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
Kernel32.CloseHandle.restype = wintypes.BOOL
Kernel32.ReadProcessMemory.argtypes = [wintypes.HANDLE,wintypes.LPCVOID,wintypes.LPVOID,ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)]
Kernel32.ReadProcessMemory.restype = wintypes.BOOL
Kernel32.WriteProcessMemory.argtypes = [wintypes.HANDLE,wintypes.LPVOID,wintypes.LPCVOID,ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)]
Kernel32.WriteProcessMemory.restype = wintypes.BOOL

#psapi
psapi = ctypes.WinDLL("psapi", use_last_error=True)
psapi.EnumProcessModulesEx.argtypes = [wintypes.HANDLE,ctypes.POINTER(wintypes.HMODULE),wintypes.DWORD,wintypes.LPDWORD,wintypes.DWORD]
psapi.EnumProcessModulesEx.restype = wintypes.BOOL
psapi.GetModuleFileNameExW.argtypes = [wintypes.HANDLE,wintypes.HMODULE,wintypes.LPWSTR,wintypes.DWORD]
psapi.GetModuleFileNameExW.restype = wintypes.DWORD


class Memory:
    def __init__(self, Title, Architecture):

        self.PROCESS_ALL_ACCESS = 0x1F0FFF
        self.LIST_MODULES_32BIT = 0x01
        self.LIST_MODULES_64BIT = 0x02

        self.Title = Title
        self.hwnd = None
        self.PID = None    
        self.processHandle = None
        self.Modules = (wintypes.HMODULE * 1024)()   
    
        if Architecture == "32bit":
            self.Architecture =  self.LIST_MODULES_32BIT
        elif Architecture == "64bit":
            self.Architecture = self.LIST_MODULES_64BIT 
        else:
            print(f"invalid Architecture input must either be'32bit' or '64bit")
    
    #INITIALIZATION

    def clearConsole(self):
        os.system("cls")

    def getTextLength(self, hwnd):
        return user32.GetWindowTextLengthW(hwnd)
        
    def get_window_text(self, hwnd):
        length = self.getTextLength(hwnd)
        if length == 0:
            return ""

        buffer = ctypes.create_unicode_buffer(length + 1)

        if not user32.GetWindowTextW(hwnd, buffer, length + 1):
            err = ctypes.get_last_error()
            raise OSError(f"GetWindowTextW failed with error code({err})")
        
        return buffer.value
    
    def get_foreground_window(self):
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            err = ctypes.get_last_error()
            raise OSError(f"GetForegroundWindow failed with error code({err})")
        return hwnd
    
    def getPID(self):
        pid = wintypes.DWORD()
        if not user32.GetWindowThreadProcessId(self.hwnd, ctypes.byref(pid)):
            err = ctypes.get_last_error()
            raise OSError(f"GetPID failed with error code({err})")
        return pid.value
    
    def openProcess(self):
        print("HANDLE:", self.processHandle)
        processHandle = Kernel32.OpenProcess(self.PROCESS_ALL_ACCESS, False, self.PID)
        if not processHandle:
            raise ctypes.WinError(ctypes.get_last_error())
        
        self.processHandle = processHandle
    
    def enumProcessModules(self):

        Modules = (wintypes.HMODULE * 1024)()
        Needed = wintypes.DWORD()

        if not psapi.EnumProcessModulesEx(self.processHandle,Modules,ctypes.sizeof(Modules),ctypes.byref(Needed),self.Architecture):
            err = ctypes.get_last_error()
            raise OSError(f"EnumProcessModulesEx failed with error code({err})")
        
        self.Modules = Modules
    
    def startScanning(self):
        while True:
            time.sleep(1)
            print("Scanning")
            hwnd = self.get_foreground_window()
            title = self.get_window_text(hwnd)

            if title == self.Title:
                self.clearConsole()

                self.hwnd = hwnd
                self.PID = self.getPID()
                self.openProcess()
                self.enumProcessModules()
                
                print(f"found ({self.Title})")
                print(f"PID = ({self.PID})")

                break
                
   #MEMORYFUNCTIONS

    def readProcessMemory(self, Address, Type):
        buffer = Type()
        bytes_read = ctypes.c_size_t()
        if not Kernel32.ReadProcessMemory(self.processHandle,ctypes.c_void_p(Address),ctypes.byref(buffer),ctypes.sizeof(Type),ctypes.byref(bytes_read)):
            err = ctypes.get_last_error()
            raise OSError(f"readProcessMemory failed with error code({err})")
        return buffer.value
    
    def writeProcessMemory(self, Address, value, Type):
        buffer = Type(value)
        bytes_written = ctypes.c_size_t()
        Kernel32.WriteProcessMemory(self.processHandle,ctypes.c_void_p(Address),ctypes.byref(buffer),ctypes.sizeof(Type),ctypes.byref(bytes_written))

    def getModuleFileName(self, MODULE):
        fileName = ctypes.create_unicode_buffer(260)
        if psapi.GetModuleFileNameExW(self.processHandle, MODULE, fileName, 260) == 0:
            return None
        return fileName.value
    
    def getModuleBase(self, target):
        for module in self.Modules:
            if not module:
                continue

            fileName = self.getModuleFileName(module)
            if not fileName:
                continue

            if os.path.basename(fileName).lower() == target.lower():
                return module
            
    def resolvePointer(self, base, offsets):
        address = base 
        for offset in offsets[:-1]:
            address = self.readProcessMemory(address + offset, ctypes.c_uint64)
        
        return address + offsets[-1]

    #Cleanup

    def closeHandle(self):
        Kernel32.CloseHandle(self.processHandle)
        
AMMOFFSETS = [0x0010F4F4, 0x150]

memory = Memory("AssaultCube", "32bit")
memory.startScanning()

base = (memory.getModuleBase("ac_client.exe"))
AmmoAdress = memory.resolvePointer(base, AMMOFFSETS,)
print(AmmoAdress)
Ammo = memory.readProcessMemory(AmmoAdress, ctypes.c_int)
print(Ammo)

memory.closeHandle()


