# AI Workflow Center - WinUI 3 concept

This is a standalone, unpackaged WinUI 3 prototype. It does not replace or modify the existing Python application.

## Included in this iteration

- Controller-based `DesktopAcrylicKind.Thin` instead of the simpler, more opaque default backdrop.
- Live controller diagnostics showing **Active**, **Fallback**, or **HighContrast** state.
- Windows version and acrylic-support diagnostics inside the dashboard.
- A custom transparent `TitleBar`, so the standard white native title bar no longer covers the backdrop.
- Lower-opacity sidebar and card brushes to make desktop show-through easier to evaluate.
- A button that switches between Acrylic Thin and an explicit solid background.
- Static service cards and a static telemetry layout sample.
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

## How to read the diagnostic result

- **Acrylic Thin: Active** means the Windows compositor accepted the acrylic controller. If the window still looks opaque, the remaining causes are the tint, panel brushes, or title-bar styling.
- **Acrylic Thin: Fallback** or **HighContrast** means Windows is deliberately substituting a solid material. Changing XAML colors will not fix that state.
- **Acrylic Thin: unsupported by Windows** means the current operating system does not support the controller.
- **Acrylic Thin: initialization failed** means the controller was supported but could not be attached to the window.

The dashboard also prints the Windows version and whether `DesktopAcrylicController.IsSupported()` returns true.

## What to check

- Move the window so a bright part of the wallpaper or another window is directly behind its center.
- Read the acrylic state printed beneath the backdrop button.
- Drag and resize the window and look for stale frames or ghosting.
- Use **Use solid fallback** and then **Use Acrylic Thin** to compare the two paths.
- Open each navigation item. Services, Tools, and Settings intentionally show placeholders.
- Confirm that all service values are placeholders; this iteration must not start or stop anything.

## Suggested next iteration

If the controller reports **Active**, tune tint and panel readability. If it reports **Fallback**, investigate the Windows policy or hardware path instead of adding more transparency styling. Once the backdrop is proven, connect one real service and add a custom telemetry graph/gauge.
