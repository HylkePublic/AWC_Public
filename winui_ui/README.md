# AI Workflow Center - WinUI 3 concept

This is a standalone, unpackaged WinUI 3 prototype. It does not replace or modify the existing Python application. The dashboard, Services page, and Settings page are ported from PySide6; real service control and live monitoring are connected.

## Current dashboard

- Native `DesktopAcrylicKind.Thin` backdrop with automatic solid fallback when acrylic is unsupported. The old manual "Use solid fallback" toggle and diagnostics text were removed.
- A custom title bar, shared glass brushes, vector pill/icon buttons, and the approved EvenOdd ring shadow (`GlassShadow.cs`, shared by `GlassCard` and `GlassTileButton`).
- A notice banner above the page content (`NoticeBanner.xaml/.cs`, driven by `NoticeHub.cs`). It is hidden when there is no message and animates down from above, clipped to its own row. Severity colors: red `!` for errors (for example "An error was detected in llama server"), blue lightbulb for system/admin placeholder messages, green checkmark for successes (for example "Successfully extracted (9) images."). Notices auto-hide after 10 seconds with a 3-second global throttle.
- Three **250 x 250** service cards in one horizontal row, with real start/stop/restart buttons (start = green border, stop = red, restart = yellow) and Qt-style confirmation dialogs on stop and restart.
- A column of three 78 x 78 square glass launch tiles to the right of the cards (`LaunchTileColumn.xaml/.cs`): **LLM stack** (llama + OpenWebUI), **ComfyUI**, and **Everything**. Tiles act as launch buttons (green border; gold for Everything) and turn into stop buttons (red border) while their services run. The Everything tile becomes **Stop all** only when all three services are running; the Stop-all tile is hidden otherwise. The same tile column appears on the Services page.
- CPU/RAM gauges for llama.cpp and OpenWebUI, plus GPU for ComfyUI, fed by **real** usage sampling (see below).
- An **Activity** feed card (`ActivityFeed.xaml/.cs`) below the service cards, replacing the old dashboard telemetry graph. It tails `Logs/Active_logs/launcher-activity.log` and reports what the app is executing, including errors. New error lines also raise red notice banners.
- A **Preview** card between the service cards and the Activity feed, filling the remaining viewport space.
- Dashboard and Services pages are viewport-locked: `MainWindow.UpdatePageHeights()` sizes the page to the host ScrollViewer viewport so no scrollbars are needed at the measured window size. Below roughly 930 px of window height the page minimum (804 px) produces a ScrollViewer scrollbar instead of compressing rows. Page grids use proportional star rows (280*:220*) so flexible cards keep their minimum proportions at every size; this fixed a bug where star rows split space equally and clipped the bottom border/corner of the taller cards.

## Services page

`ServicesPage.xaml/.cs` duplicates the dashboard service cards and launch tile column, and adds:

- The **telemetry graph** (moved from the dashboard), fed by real usage history. Service and viewport dropdowns remain in the card's top-right corner with the existing service colors and solid RAM/dotted CPU/dashed GPU line styles. Viewports: **5 minutes, 15 minutes, 1 hour, 6 hours, 12 hours, 24 hours, and Total uptime**. Drag left/right to pan; double-click to return to latest; long ranges downsample to about 600 painted points per series.
- A **Service log** live tail (`LogFeedView.xaml/.cs` + `LogTail.cs`) with a source combo (llama server / OpenWebUI / ComfyUI), Pause and Refresh buttons, and a 500 ms poll timer. The feed auto-scrolls to the latest line and yields when the user scrolls up. Error lines (regex `error|exception|traceback|fatal|failed`, case-insensitive) are highlighted and raise red notice banners. A command bar accepts `status`, `start/stop <llama|openwebui|comfy|all>`, `killall`/`kill`, `notify <error|info|success>`, and `clear` (a leading `/` is stripped).

## Real service control (ported from PySide6)

`ServiceController.cs` implements the PySide6 service lifecycle:

- Start via `cmd.exe /d /c call "<bat>"` with output redirected to `Logs/Active_logs/<service>.log`.
- HTTP readiness waits: llama `http://127.0.0.1:1235/health` + `/v1/models` (600 s), OpenWebUI `http://127.0.0.1:8080/` (180 s), ComfyUI `http://127.0.0.1:8188/` (300 s), polled every 2 s.
- Stop via `taskkill /PID /T /F` plus a command-line sweep, with a 10 s verification.
- Startup adoption scan (already-running services are adopted), LLM stack sequencing (llama first, then OpenWebUI), a 2 s cooldown, and a busy lock.
- Usage sampling every 2 s: one PowerShell CIM query for all processes, CPU% from CPU-time deltas, RAM from working-set sums against total RAM (`GlobalMemoryStatusEx`), GPU via `nvidia-smi` (ComfyUI only). Events are raised on the dispatcher thread and feed the card gauges and the telemetry graph.
- Services keep running when the app exits (Qt behavior).

`ActivityLog.cs` appends timestamped `HH:mm:ss  message` lines to the shared `Logs/Active_logs/launcher-activity.log` and raises a dispatcher-marshaled `LineAppended` event.

Service paths come from the existing Settings page configuration (`Config/User_config.txt` keys `llama_bat`, `openwebui_bat`, `comfy_bat`); auto-detection and the missing-path setup dialog work as before.

## Settings ported from PySide6

- **Appearance:** all nine theme choices in the PySide6 order, including Glass variants and the two solid choices at the bottom. Dark Glass is the fresh-install default and was darkened (surfaces only) at the user's request; text/muted/accent colors are unchanged.
- **Quick-action style:** Text or Icons for the dashboard buttons.
- **Service Paths:** automatic detection of llama.cpp, OpenWebUI, and ComfyUI `.bat` files, with Browse and Found/Not found validation shared between Settings and setup.
- **First-time setup:** modal ContentDialog when any effective path is missing or invalid; Browse saves immediately, Continue opens the app even with missing paths, Exit/Escape closes the app.
- **Actions:** Open Logs, Restart Launcher, and Exit.
- **Hotkeys:** the PySide6 F1-F6 reference; WinUI service hotkeys are not bound yet.
- **Changelog:** a compact WinUI changelog.

Settings load in this order: built-in defaults → `Config/System_config.txt` → `Config/User_config.txt`, with later values winning. Saving upserts raw values into `User_config.txt` and preserves comments and unknown keys. A nonempty configured path wins even when invalid; an empty configured path uses the auto-detected fallback, and detected fallbacks are not written back unless the user explicitly configures a path.

## Deliberately not included yet

- Python backend integration or IPC (service control is implemented natively in WinUI, ported from the PySide6 launcher).
- Tools pages, diagnostics/Resource Guard, settings for tools, and the full Python changelog content.
- Real service hotkeys (F1-F6 reference only).
- Window minimum-size refinement: the user reported the measured minimum is still larger than expected and explicitly deferred it.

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

- Start/stop/restart each service from its card and from the launch tiles; confirm the Qt-style confirmation dialogs on stop and restart.
- Watch the gauges and the Services-page telemetry graph update with real CPU/RAM/GPU usage while services run.
- Watch the Activity feed and the Service log live tails auto-scroll to the latest line; scroll up and confirm auto-scroll yields.
- Trigger notices with the Services-page command bar (`notify error`, `notify info`, `notify success`) and confirm banner colors, icons, slide-down animation, and auto-hide.
- Resize the window below ~930 px height and confirm a scrollbar appears instead of compressed rows; at the measured size confirm no scrollbars on Dashboard or Services.
- Open Settings and try each service-path Browse button, Open Logs, Restart Launcher, and Exit.
- With a missing or invalid path, confirm the setup dialog appears and its Browse/Continue/Exit/Escape behavior.
- Confirm settings persist after restart and that comments/unknown keys in `Config/User_config.txt` remain intact.
- Click outside the app while a glass theme is active; Acrylic should remain active and transparent.

## Verification status

Built on Windows with `dotnet build winui_ui/AIWorkflowCenter.WinUI.csproj -p:Configuration=Debug -p:Platform=x64` — 0 warnings, 0 errors. Service start/stop/restart, confirmations, gauges, telemetry graph, live tails, activity log, launch tiles, and notice banners were confirmed working by the user in the running app. The flat-bottom card corner bug was diagnosed (star rows splitting space equally and clipping taller cards) and fixed with proportional star rows plus a page minimum height; verified visually on both pages via PrintWindow captures.
