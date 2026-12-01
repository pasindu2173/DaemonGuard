import os
import getpass
import psutil

CRITICAL = {'system','registry','memcompression','smss','csrss','wininit','winlogon','services','lsass','svchost','dwm','explorer','fontdrvhost','sihost','taskhostw','winlogon','init','systemd','kthreadd','gnome-shell','xorg','xwayland','plasmashell','dbus-daemon','sshd','networkmanager','launchd','windowserver','loginwindow','finder'}

def protection_reason(pid, created):
    try:
        own = psutil.Process()
        if pid <= 4 or pid == own.pid:
            return 'System / DaemonGuard'
        # An inaccessible ancestor must not make every target inaccessible.
        # Inspect the ancestry separately; retain the known ancestor IDs.
        ancestor_ids = set()
        cursor = own
        while True:
            try:
                parent_id = cursor.ppid()
                if parent_id <= 0 or parent_id in ancestor_ids:
                    break
                ancestor_ids.add(parent_id)
                cursor = psutil.Process(parent_id)
            except (psutil.Error, OSError):
                break
        if pid in ancestor_ids:
            return 'System / DaemonGuard ancestor'
        p = psutil.Process(pid)
        if abs(p.create_time()-created) > .01:
            return 'Process identity changed'
        name = p.name().lower().removesuffix('.exe')
        if name in CRITICAL or name.startswith(('systemd','kwin','wayland')):
            return 'Protected system process'
        if p.username() != own.username():
            return 'Other account / service'
        return ''
    except psutil.AccessDenied:
        return 'Access denied by OS'
    except psutil.NoSuchProcess:
        return 'Process exited'
    except (psutil.Error, OSError) as e:
        return 'Unavailable: ' + type(e).__name__

def terminate(pid, created):
    reason = protection_reason(pid, created)
    if reason:
        return False, reason
    try:
        p = psutil.Process(pid)
        if abs(p.create_time()-created) > .01:
            return False, 'Process identity changed'
        p.terminate()
        try:
            p.wait(timeout=2)
        except psutil.TimeoutExpired:
            return False, 'Termination requested; process still running. No force kill.'
        return True, 'Process exited'
    except (psutil.Error, OSError) as e:
        return False, str(e)

def end_group(rows):
    """Only explicitly confirmed identities; never chase newly started processes."""
    for r in rows:
        reason=protection_reason(r['pid'],r['created'])
        if reason and reason != 'Process exited':
            return [], [f"PID {r['pid']}: {reason}"], []
    # Request graceful close of visible Windows windows before termination.
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        import time
        user32=ctypes.windll.user32
        targets={r['pid'] for r in rows if not protection_reason(r['pid'],r['created'])}
        callback=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
        user32.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
        user32.IsWindowVisible.argtypes=[wintypes.HWND]
        user32.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
        user32.EnumWindows.argtypes=[callback,wintypes.LPARAM]
        @callback
        def visit(hwnd, _):
            pid=wintypes.DWORD(); user32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
            if pid.value in targets and user32.IsWindowVisible(hwnd):
                user32.PostMessageW(hwnd,0x0010,0,0)
            return True
        user32.EnumWindows(visit,0)
        time.sleep(3)
    ended=[]; failed=[]; remaining=[]
    for r in rows:
        reason=protection_reason(r['pid'],r['created'])
        if reason=='Process exited': ended.append((r['pid'],r['created']))
        elif reason: failed.append(f"PID {r['pid']}: {reason}")
        else: remaining.append(r)
    return ended,failed,remaining
