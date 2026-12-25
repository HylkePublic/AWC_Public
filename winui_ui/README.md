# AI Workflow Center - WinUI 3 concept

This is a standalone, unpackaged WinUI 3 prototype. It does not replace or modify the existing Python application. The dashboard and Settings page are being ported incrementally; service control and live monitoring are still not connected.

## Current dashboard

- Native `DesktopAcrylicKind.Thin` with `IsInputActive` kept true when the window loses focus.
- Live Acrylic diagnostics and a **Use solid fallback / Use Acrylic Thin** toggle for glass themes.
- A custom title bar, shared glass brushes, vector pill/icon buttons, and the approved EvenOdd ring shadow.
- Three **250 x 250** service cards in one horizontal row. The content-measured minimum fits all three without horizontal scrolling; this is a 25% increase from the previous 200 x 200 compact layout.
- Local-only start/stop/restart buttons and uptime formatting (`23s`, `4m`, `3h 23m`). No real service is controlled.
- CPU/RAM gauges for llama.cpp and OpenWebUI, plus GPU for ComfyUI. Gauges are 103 pixels high with 65 x 65 surfaces.
- A top-sized telemetry card without the previous stretched bottom area.
- Deterministic telemetry that starts with one sample and appends one sample every two seconds of application runtime. Uptime is shown immediately above the plot; the sample count is not displayed.
- Viewport choices: **5 minutes, 15 minutes, 1 hour, 6 hours, 12 hours, 24 hours, and Total uptime**.
- Drag left/right to pan through available history; double-click to return to the latest samples. Long ranges are downsampled to at most about 600 painted points per series.
- Service and viewport dropdowns are in the telemetry card's top-right corner, with the existing service colors and solid RAM/dotted CPU/dashed GPU line styles.
- Instructional prototype badges, preview/sample-data caveats, placeholder explanations, and UI-hint tooltips have been removed. Functional labels, values, status, and error feedback remain.
- After the initial layout loads, the app measures Dashboard, Settings, and the placeholder page at their natural widths, plus the three-card row directly so its `ScrollViewer` cannot under-report the required width. The largest required content width and height, plus the sidebar, title bar, page padding, and native frame, become the outer window minimum. XAML measurements are converted from device-independent pixels with `XamlRoot.RasterizationScale` before being combined with physical `AppWindow` and work-area sizes. The initial window uses that size and is centered in the current work area.
- The measured minimum is capped to `DisplayArea.WorkArea` only when the content is larger than the available monitor area. This prevents an off-screen minimum on smaller monitors; scrolling can still be unavoidable there. No native subclass, sizing message, or window-position hooks are used.

## Settings ported from PySide6

The Settings navigation item now opens a real page containing the PySide6 sections:

- **Appearance:** all nine theme choices in the PySide6 order, including Glass variants and the two solid choices at the bottom. Removed solid Medieval/Bloodmoon/Violet Respawn/Matrix names migrate to their Glass variants. Dark Glass is the fresh-install default.
- **Quick-action style:** Text or Icons for the existing dashboard buttons.
- **Service Paths:** automatically detect llama.cpp, OpenWebUI, and ComfyUI `.bat` files in the same profile and C:/D:/E: candidate locations as PySide6. A shared path row provides Browse, bounded path display, and Found/Not found validation in both Settings and setup.
- **First-time setup:** when any effective path is missing or invalid, a modal ContentDialog appears after the main window loads. Browse saves a selected path immediately. Continue saves and opens the app even if paths remain missing; Exit, Escape, or closing the dialog exits the app. The prompt returns on the next launch while any path is still invalid.
- **Actions:** Open Logs, Restart Launcher, and Exit.
- **Hotkeys:** the PySide6 F1-F6 reference. WinUI service hotkeys are not bound yet; Restart Launcher provides the F6-equivalent action.
- **Changelog:** a compact WinUI changelog.

The existing five settings load in this order: built-in defaults → `Config/System_config.txt` → `Config/User_config.txt`, with later values winning. The tracked system template now uses `dark_glass` so configuration merging preserves the existing WinUI default rather than silently selecting the old solid Dark template value. Saving upserts the five raw values into `User_config.txt` and preserves its comments and unknown keys.

A nonempty configured path wins even when it is invalid, allowing the UI to report the problem. An empty configured path uses the auto-detected fallback. Detected fallbacks are effective paths only: they are not written into `User_config.txt` unless the user explicitly browses for or configures a path. Service paths are saved for Python configuration compatibility, but WinUI does not use them to start or stop services yet.

## Deliberately not included yet

- Python backend integration or IPC.
- Service startup, adoption, shutdown, process-tree termination, or real service hotkeys.
- Live CPU, RAM, GPU, log, or HTTP-ready monitoring; all gauge and graph values remain deterministic samples.
- Tools pages, diagnostics/Resource Guard, settings for tools, and the full Python changelog content.

## Run on Windows

Use Command Prompt from the repository root. Install prerequisites if needed:

```bat
winget install --id Microsoft.DotNet.SDK.10 --exact --source winget
winget install --id Microsoft.WinAppCli --exact --source winget
```

Close and reopen Command Prompt after installation, then run:

```bat
winapp run .\winui_ui\AIWorkflowCenter.WinUI.csproj --arch x64 --devtools off
```

## What to check

- Move the window freely up, left, and across the desktop. Try to drag every window edge below the measured minimum; the interactive size should stop without changing the window's position unexpectedly.
- At the initial measured size, confirm that Dashboard and Settings need no outer vertical scrollbar and that all three service cards fit without a horizontal scrollbar. On a monitor smaller than the measured content, the work-area cap can still require scrolling.
- Confirm that the service cards are 250 x 250 and their contents are not clipped after the explanatory labels were removed.
- Confirm the telemetry card ends after its content rather than stretching with a large empty bottom area.
- Watch the uptime increase immediately above the graph. Select every viewport from the top-right dropdowns, drag through history, and double-click to return to latest.
- Open Settings and try each service-path Browse button, Open Logs, Restart Launcher, and Exit. Found/Not found should update immediately after selection.
- With a missing or invalid path, confirm the setup dialog appears. Verify Browse, Continue, Exit, and Escape behavior, including that Continue allows missing paths and Exit closes the app.
- Confirm settings persist after restart, unknown keys and comments in `Config/User_config.txt` remain intact, and purely auto-detected fallback paths are not added as user overrides.
- Click outside the app while a glass theme is active; Acrylic should remain active and transparent.
- Confirm that service buttons and telemetry remain previews and never control real processes.

## Verification status

The current changes have passed narrow static checks in the Linux sandbox: XAML parsing, resource and event-handler checks, configuration-precedence and raw-save assertions, candidate-path and validation checks, setup-dialog wiring, stale-field assertions, content-sizing assertions, C# brace checks, and `git diff --check`.

The sandbox cannot compile or render this WinUI project. A real Windows build and the visual/functional checks above are still required; static validation is not a Windows build.
