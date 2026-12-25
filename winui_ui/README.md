# AI Workflow Center - WinUI 3 concept

This is a standalone, unpackaged WinUI 3 prototype. It does not replace or modify the existing Python application.

## Included in this iteration

- A native `DesktopAcrylicBackdrop` with a button that switches between acrylic and the solid Windows fallback.
- A dark, translucent dashboard shell with Dashboard, Services, Tools, and Settings navigation placeholders.
- Static service cards for llama.cpp, OpenWebUI, and ComfyUI.
- A static telemetry layout sample using built-in WinUI controls.
- Per-monitor DPI awareness and no third-party UI, charting, or MVVM packages.

## Deliberately not included yet

- Python backend integration or IPC.
- Service startup, adoption, shutdown, or process-tree termination.
- Live CPU, RAM, GPU, log, or HTTP-ready monitoring.
- Custom telemetry graphs, gauges, tools, settings persistence, or the existing theme collection.

## Run on Windows

Use Command Prompt from the repository root. Install the prerequisites if they are not already present:

```bat
winget install --id Microsoft.DotNet.SDK.10 --exact --source winget
winget install --id Microsoft.WinAppCli --exact --source winget
```

Close and reopen Command Prompt after installation, then run:

```bat
winapp run .\winui_ui\AIWorkflowCenter.WinUI.csproj --arch x64
```

`winapp run` restores the pinned NuGet packages, builds the project, installs the matching Windows App SDK runtime when needed, and launches the app. Follow any Developer Mode prompt from Windows or WinApp CLI.

## What to check

- Move the window over another application and confirm that Desktop Acrylic shows live content behind it.
- Drag and resize the window and look for stale frames or ghosting.
- Use **Use solid fallback** and then **Use Desktop Acrylic** to compare the two paths.
- Open each navigation item. Services, Tools, and Settings intentionally show placeholders.
- Confirm that all service values are placeholders; this iteration must not start or stop anything.

Windows can replace acrylic with a solid fallback when transparency effects are disabled, hardware is unsupported, or the session is over RDP/a virtual machine. That fallback is operating-system behavior, not a failed Python-style capture.

## Suggested next iteration

Connect one real service through a small backend interface, then add live status and one custom telemetry graph/gauge. Prove that vertical slice before porting the remaining pages and tools.
