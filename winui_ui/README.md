# AI Workflow Center - WinUI 3 concept

This is a standalone, unpackaged WinUI 3 prototype. It does not replace or modify the existing Python application. Functionality porting is paused while the Dark Glass visual design is refined.

## Included in this iteration

- Controller-based `DesktopAcrylicKind.Thin` with `IsInputActive` kept true when the window loses focus.
- Live controller diagnostics showing **Active**, **Fallback**, or **HighContrast** state.
- Windows version and acrylic-support diagnostics inside the dashboard.
- A custom `TitleBar` using the same panel glass as the sidebar and cards.
- A slightly deeper page shell with closer element tints and no separate page-body tint behind the cards.
- Lighter, exactly matched sidebar/card glass using a restrained shared overlay and a reusable `GlassCard` control.
- A reusable EvenOdd-masked 2 px ring shadow with the outer radius increased by the shadow offset so the bottom-right arc follows the card cleanly.
- A shared 45-degree `ConceptGlassBorderBrush` used by the service cards, telemetry card, placeholder card, and diagnostic card.
- Vector-rendered pill buttons with smoother corners, transparent resting and hover backgrounds, blue pressed fill, and a persistent blue fill for the active navigation item.
- A button that switches between Acrylic Thin and an explicit solid background.
- Three fixed 200 x 200 service cards in one horizontal row, with a horizontal scroller at narrow window widths. Their linear dimensions are 30.6% smaller than the previous 288 x 288 cards.
- Local-only 26 x 26 preview start, stop, and restart buttons at the top-right of each card, with play, cross, and refresh icons; these do not control real services.
- Preview uptime in the row beneath the title, formatted as seconds below one minute, minutes below one hour, and hours plus minutes thereafter.
- Reusable 82-pixel-high donut gauges with 52 x 52 gauge surfaces and interior card margins: CPU/RAM for llama.cpp and OpenWebUI, plus GPU for ComfyUI.
- A custom-painted telemetry graph with four dropdown modes, deterministic sample history, service colors, a 0-100% axis, time labels, and solid RAM/dotted CPU/dashed GPU lines.
- A 221-pixel graph surface, 15% shorter than the previous 260 pixels. The graph keeps 600 samples and shows a 150-sample window; drag left/right to navigate history and double-click to return to the latest samples.
- An 800 x 600 minimum window size using presenter preferences plus a guarded `AppWindow.Changed` resize clamp.
- Per-monitor DPI awareness and no third-party UI, charting, or MVVM packages.

## Deliberately not included yet

- Python backend integration or IPC.
- Service startup, adoption, shutdown, or process-tree termination.
- Live CPU, RAM, GPU, log, or HTTP-ready monitoring; all current gauge and graph values are deterministic samples.
- Tools, settings persistence, or the existing theme collection.

## Run on Windows

Use Command Prompt from the repository root. Install the prerequisites if they are not already present:

```bat
winget install --id Microsoft.DotNet.SDK.10 --exact --source winget
winget install --id Microsoft.WinAppCli --exact --source winget
```

Close and reopen Command Prompt after installation, then run:

```bat
winapp run .\winui_ui\AIWorkflowCenter.WinUI.csproj --arch x64 --devtools off
```

`winapp run` restores the pinned NuGet packages, builds the project, installs the matching Windows App SDK runtime when needed, and launches the app. Follow any Developer Mode prompt from Windows or WinApp CLI.

## How to read the diagnostic result

- **Acrylic Thin: Active** means the Windows compositor accepted the acrylic controller. If the window still looks opaque, the remaining causes are the tint, panel brushes, or title-bar styling.
- **Acrylic Thin: Fallback** or **HighContrast** means Windows is deliberately substituting a solid material. Changing XAML colors will not fix that state.
- **Acrylic Thin: unsupported by Windows** means the current operating system does not support the controller.
- **Acrylic Thin: initialization failed** means the controller was supported but could not be attached to the window.

The dashboard also prints the Windows version and whether `DesktopAcrylicController.IsSupported()` returns true.

## What to check

- Click outside the app while it remains visible over the wallpaper. The acrylic should remain visible and the controller should remain **Active**.
- Move the window so a bright part of the wallpaper or another window is directly behind its center.
- Confirm that the page background is darker while the sidebar and cards are lighter and match each other exactly.
- Check that the title bar matches the sidebar/cards, element tints remain close but distinct, each shadow stays outside its card and curves cleanly at the bottom-right, and every card uses the shared 45-degree border gradient.
- Check that pill corners are smooth. Hover over an inactive pill: its fill should remain transparent. Press it: it should fill blue. The selected navigation pill should remain blue.
- Drag and resize the window and look for stale frames or ghosting.
- Use **Use solid fallback** and then **Use Acrylic Thin** to compare the two paths.
- Confirm that all service values are samples and that the preview buttons never start or stop real processes.
- Use each card's play button, then stop and restart: only the local preview state and uptime should change. Confirm that the buttons are at the top-right and uptime is beneath the title.
- Check uptime at 59/60 seconds and 59/60 minutes, and confirm that no card text, gauge, percentage, or GB value is clipped.
- Select all four graph modes and compare the service colors and RAM/CPU/GPU line styles.
- Drag the graph left and right to inspect older and newer samples; double-click it to return to the latest samples. Confirm that its surface is shorter than before.
- Try to resize the window below 800 x 600 and confirm that it is clamped back to that minimum. At the minimum size, confirm that the three square cards remain on one row with horizontal scrolling.

## Verification status

The current changes have passed narrow static checks in the Linux sandbox: XAML parsing, exact layout/value assertions, event-wiring checks, graph pan-boundary checks, minimum-size boundary checks, C# brace checks, and `git diff --check`.

The sandbox cannot compile or render this WinUI project. A real Windows build and the visual checks above are still required; static validation is not a Windows build.

## Suggested next iteration

Build and visually verify this checkpoint on Windows, then continue refining the dashboard layout and control states against the reference image. Backend and functionality porting remains paused until the visual design is approved.
