# DaemonGuard 2.0 — Desktop Resource Monitor

A native Python/Tkinter desktop application, not a browser dashboard. Python 3.9+ and psutil are required. Designed for Windows, Linux and macOS; platform-specific behavior needs testing.

## Windows setup
Extract the ZIP, open the DaemonGuard folder and double-click `Start_DaemonGuard.bat`. Python must be installed and on PATH. The launcher installs dependencies into a local virtual environment on first run. Alternatively:

```
python -m pip install -r requirements.txt
python app.py
```

On Linux/macOS use `python3` instead. Linux distributions may require a separate Tk package (e.g. `python3-tk` on Ubuntu). Do not run as administrator/root.

## Model
Resource pressure score = 100 × (0.45C + 0.35M + 0.20P), where C is average machine-wide process CPU share divided by 20%, M is RSS divided by 10% of physical memory, both capped at 1, and P is the fraction of recent CPU samples at or above 5%. Up to five samples are retained and at least three are required. These coefficients are provisional engineering design choices, not scientifically validated thresholds. A high score is not evidence of waste. RSS can include shared memory. Process purpose and foreground activity are not inferred.

## Features and safeguards
Live search and priority filters, light/dark themes, candidate preview, selected-process confirmation, CSV exports, SQLite history and CPU/RAM trend chart. History is kept in ~/.daemonguard/history_v2.db, with a 10,000-record limit. Old database is not migrated. Automatic bulk termination and forced kill were intentionally removed. System and other-account protections are best effort, not exhaustive. Ending any process can lose unsaved work. No background service or notifications when the application is closed.

Modules: app.py (GUI), collector.py (sampling), engine.py (score), actions.py (termination guard), database.py (history).

## Optional Windows executable
After installing requirements, install PyInstaller and run `python -m PyInstaller --onefile --windowed --name DaemonGuard app.py` on Windows. The executable will be in dist. No prebuilt executable is included.

## 2.6: Application groups
Applications view groups accessible processes by exact executable path and account, not window ownership. Protected or unverifiable processes remain individual rows. Expand a group for individual PIDs; group score is the maximum member score and memory is summed RSS (shared memory may be counted twice). End Task requests Windows window closure, then asks separately before terminating remaining confirmed PIDs. It does not target newly spawned processes or different executables. End Process targets one PID. Save work before either action. Windows-specific closure has not been tested on Windows. On other operating systems the first stage only checks the confirmed PIDs.
