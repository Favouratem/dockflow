# Builds dist\dockflow.exe, a single-file Windows executable of the headless simulator.
# Run from the repository root:  powershell -ExecutionPolicy Bypass -File packaging\build_exe.ps1
# scipy is left out on purpose: the Hungarian method then uses the own implementation,
# which the tests prove gives the same optimum. This keeps the exe small.
$ErrorActionPreference = "Stop"
python -m pip install --quiet pyinstaller
python -m PyInstaller --onefile --console --name dockflow `
    --paths src `
    --exclude-module scipy --exclude-module numpy --exclude-module pygame `
    --exclude-module tkinter --exclude-module pytest `
    packaging\dockflow_launcher.py
Write-Host "Built dist\dockflow.exe"
