# AI Workflow Center — WinUI 3 handoff

## Current checkpoint

- **Repository:** `HylkeHuijgen/AI-Workflow-Center`
- **Branch:** `vibe/winui3-concept-17d8db`
- **Code baseline before this documentation commit:** `bae0961d26ba472b8fd8331a7273429ea6962d61`
- This commit contains the full service-control port plus documentation updates; inspect `HEAD` for the current commit hash.
- **Windows repository:** `C:\DEV\Custom Programs\AI Workflow Center`
- **Project:** `winui_ui/AIWorkflowCenter.WinUI.csproj`
- **Delivery:** direct pushes to `origin/vibe/winui3-concept-17d8db`; no pull request.

Recent code commits:

- `bae0961` — `Update compressed WinUI handoff`
- `7a0c5fc` — `Add missing-path setup dialog`
- `f5ae36f` — `Merge settings and detect service paths`
- `e8a0837` — `Fit window minimum to cleaned UI content`
- `73d4209` / `aef0e49` — rejected Full-HD sizing; superseded and must not be restored.

The current uncommitted-at-checkpoint work (now committed on top of `bae0961`) ports real service control, the Services page, the activity feed, launch tiles, notice banners, and layout/theme refinements from the PySide6 app. All of it was built clean (0 warnings/0 errors) and confirmed working by the user in the running app.

## Latest user feedback — deferred

The user said:

> “it isn't reaching the services cards yet, it is still bigger. But that isn't for you to solve.”

Record this as a **deferred window-sizing/layout issue** (the measured window minimum is still larger than the user expects). Do not investigate or change sizing unless the user explicitly asks.

## Approved scope and backend boundary

The approved scope has grown well past the original configuration/path foundation. Currently implemented and user-confirmed:

1. Configuration merging, service-path detection/validation, missing-path setup (earlier commits).
2. **Real service control** for llama server, OpenWebUI, and ComfyUI, ported from PySide6 (`ServiceController.cs`): start via `cmd.exe /d /c call "<bat>"` with logs to `Logs/Active_logs/<service>.log`, HTTP readiness waits, `taskkill /PID /T /F` stop with command-line sweep, startup adoption scan, LLM stack sequencing, busy lock, Qt-style stop/restart confirmations. Services keep running on app exit.
3. **Real telemetry**: 2 s usage sampling (PowerShell CIM CPU/RAM, `nvidia-smi` GPU for ComfyUI) feeding the service-card gauges and the telemetry graph. Deterministic fake telemetry was removed.
4. **Dashboard Activity feed** (`ActivityFeed.xaml/.cs` + `ActivityLog.cs`) tailing `Logs/Active_logs/launcher-activity.log`, replacing the old dashboard telemetry graph.
5. **Services page** (`ServicesPage.xaml/.cs`): duplicate service cards + launch tiles, the moved telemetry graph, and a log live tail (`LogFeedView.xaml/.cs` + `LogTail.cs`) with source combo, Pause/Refresh, 500 ms poll, error highlighting, and a command bar (`status`, `start/stop <llama|openwebui|comfy|all>`, `killall`/`kill`, `notify <error|info|success>`, `clear`; leading `/` stripped).
6. **Launch tile column** (`LaunchTileColumn.xaml/.cs` + `GlassTileButton.cs`): three 78×78 glass tiles (LLM stack / ComfyUI / Everything) next to the cards on both pages; tiles become stop buttons (red border) while running; Everything is gold when idle and becomes Stop-all only when all three run (hidden otherwise).
7. **Notice banner** (`NoticeBanner.xaml/.cs` + `NoticeHub.cs`): red `!` error / blue lightbulb info / green check success notices, slide-down animation clipped to its row, 10 s auto-hide, 3 s throttle; error lines in tails raise red notices.
8. **Layout**: viewport-locked pages (`MainWindow.UpdatePageHeights()`), proportional star rows (280*:220*) with an 804 px page minimum — this fixed the flat-bottom-card-corner bug where equal star rows clipped taller cards' bottom borders. Small windows get a ScrollViewer scrollbar instead of compressed rows.
9. **Theme**: Dark Glass darkened 30% twice, surfaces only (text/muted/accent unchanged). Removed: acrylic toggle button + diagnostics text, Windows version text, dashboard "Services" title.

There is still no Python backend/IPC; service control is native WinUI code ported from the PySide6 launcher.

Do not start theme refinement beyond what is listed, Resource Guard, or real Python backend/IPC without a new explicit request.

## Completed configuration and path foundation

- `SettingsStore.Load()` merges settings in this order: built-in defaults → `Config/System_config.txt` → `Config/User_config.txt`; later values win.
- `SettingsStore.Save()` upserts raw values into `User_config.txt`, preserving comments, unknown keys, and unrelated values.
- The tracked system template uses `theme = dark_glass` so merging preserves the WinUI default.
- `ServicePaths.cs` ports the PySide6 candidate order (`%USERPROFILE%` first, then C:/D:/E: roots); validation requires an existing `.bat` file.
- A nonempty configured path wins even when invalid; an empty configured path uses the detected fallback via `AppSettings.GetEffectiveServicePath()`. Detected fallbacks are not written back unless explicitly configured.
- `RequiresSetup` is true when any effective path is missing or invalid; the setup ContentDialog (standard `ContentDialog` + `SetupView`) appears after load, Browse saves immediately, Continue opens the app with missing paths, Exit/Escape closes.
- Service path settings keys: `llama_bat`, `openwebui_bat`, `comfy_bat`. `AppSettings` also exposes `RootDirectory` and `ActiveLogsDirectory` for the log tails.

## Existing UI and current sizing implementation

- Settings contains Appearance (nine themes), quick-action style, service paths, actions (Open Logs, Restart Launcher, Exit), hotkeys reference (F1-F6, not bound), and changelog.
- Instructional prototype/preview/sample-data labels were removed. Keep functional labels, values, status, and action feedback; do not add text whose only purpose is to explain the UI.
- Current sizing in `MainWindow.xaml.cs`: measures Dashboard, Settings, placeholder content, and the service-card row (including the launch tile column) after loading; includes sidebar, title bar, padding, and frame; converts DIPs via `XamlRoot.RasterizationScale`; caps to the monitor work area and centers. `UpdatePageHeights()` locks the Dashboard/Services page height to the host viewport so no scrollbars appear at the measured size.
- The user reports the measured minimum is still too big. This is deferred; do not change it without a new request.

## Verification status

- Windows build: `dotnet build winui_ui/AIWorkflowCenter.WinUI.csproj -p:Configuration=Debug -p:Platform=x64` → 0 warnings, 0 errors.
- User-confirmed working in the running app: start buttons, stop/restart confirmations, gauges, telemetry graph, live tails (auto-scroll to latest), activity log, launch tiles, notice banners.
- Flat-bottom card corner bug: diagnosed via PrintWindow pixel captures (equal star rows ignored child MinHeight and clipped the taller cards' bottom borders), fixed with proportional 280*:220* star rows + 804 px page minimum, verified visually on Dashboard (Preview card) and Services (telemetry graph card).
- Do not run the old full Python suite for WinUI-only edits. A previous 65-test run took `991.907s` and the user rejected that wait.

## Next scope — not approved yet

- Window minimum-size refinement (explicitly deferred by the user).
- Themes beyond the applied Dark Glass darkening: previously “no themes for now, it needs more refined.”
- Resource Guard (consent, thresholds, potentially stopping processes).
- Python backend/IPC integration.
- Real service hotkeys (F1-F6).
- Wait for explicit scope before starting any of these.

## Key files

- `winui_ui/ServiceController.cs` — real service lifecycle + usage sampling (PySide6 port).
- `winui_ui/ActivityLog.cs` — launcher activity log writer/event.
- `winui_ui/LogTail.cs`, `winui_ui/LogFeedView.xaml/.cs` — offset-based file tail + live-tail UI.
- `winui_ui/ActivityFeed.xaml/.cs` — dashboard activity feed card.
- `winui_ui/ServicesPage.xaml/.cs` — Services page (cards, tiles, graph, log tail, command bar).
- `winui_ui/LaunchTileColumn.xaml/.cs`, `winui_ui/GlassTileButton.cs` — square glass launch/stop tiles.
- `winui_ui/NoticeHub.cs`, `winui_ui/NoticeBanner.xaml/.cs` — notice severity hub + animated banner.
- `winui_ui/GlassShadow.cs`, `winui_ui/GlassCard.cs` — shared ring shadow + glass card.
- `winui_ui/ServiceCard.xaml/.cs` — service card with real buttons and gauges.
- `winui_ui/TelemetryGraph.xaml/.cs` — real-history telemetry graph.
- `winui_ui/AppSettings.cs` — merged loading, raw/effective paths, persistence, log directories.
- `winui_ui/ServicePaths.cs`, `winui_ui/ServicePathRow.xaml/.cs`, `winui_ui/SetupView.xaml/.cs` — path detection/validation/setup.
- `winui_ui/SettingsPage.xaml/.cs` — Settings UI and local actions.
- `winui_ui/MainWindow.xaml.cs` — shell, sizing, page-height locking, setup dialog.
- `winui_ui/ThemeCatalog.cs`, `winui_ui/App.xaml` — theme presets (Dark Glass darkened) and shared brushes.
- `winui_ui/README.md` — current behavior and Windows verification steps.
- `winui_ui/HANDOFF.md` — this recovery guide.

## Delivery and recovery constraints

- Push only to `origin/vibe/winui3-concept-17d8db`; no PR.
- Never push WinUI work to `vibe/pyside6-port-e0e28a`.
- PySide6 reference: `origin/vibe/pyside6-port-e0e28a`; read it with `git show` and verify its current state before relying on it.
- Stage explicit paths only; never `git add -A` or `git add .`. Exclude `bin/` and `obj/`.
- No force-push or routine `git reset --hard`.
- The user works in **cmd**, not PowerShell. Quote the Windows path because it contains spaces.
- Prefer one single-line command; multiline pasting previously caused accidental command concatenation.
- The user enjoys being asked for design/approach decisions with options — ask via structured questions, but do NOT ask about command permissions (blanket command access in this folder is granted).
- After every push, end the user-facing response with the pull-and-run command below.

For a new session:

```bash
cd "/c/DEV/Custom Programs/AI Workflow Center"
git status --short --branch
git log -6 --oneline --decorate
git rev-parse HEAD
git ls-remote origin refs/heads/vibe/winui3-concept-17d8db
```

## Approaches not to retry

- Native `WindowSizeLimits`, `WM_GETMINMAXINFO`, `WM_SIZING`, or `WM_WINDOWPOSCHANGING` hooks; these previously caused stuck positioning.
- After-the-fact `AppWindow.Changed` minimum clamping.
- Assuming experimental `Window.MinWidth/MinHeight` exists in the installed package.
- Reintroducing the graph `PointerDeviceType` filter; it produced SDK build errors.
- Deriving a custom ContentDialog without addressing WinUI’s default-style issue. The current standard `ContentDialog` + `SetupView` approach avoids it.
- Relying on child `MinHeight` inside equal `*` star rows — WinUI splits the space equally and clips the child. Use proportional star rows (e.g. `280*`/`220*`) plus a page-level minimum height.
- `CopyFromScreen` window captures for verification — unreliable while the user drags the window. Use PrintWindow via the window handle (renders without acrylic).
- Synthetic `mouse_event` clicks for navigation — unreliable when another window holds foreground. Use UI Automation `InvokePattern` on the nav buttons instead.
- Backslashes in `winapp run` paths from Git Bash — use forward slashes: `winapp run ./winui_ui/AIWorkflowCenter.WinUI.csproj --arch x64 --devtools off`.
- Wine/Mono/local XAML compiler investigations or restoring old broken batches.

## Windows pull and run

Prerequisites previously installed: .NET SDK `10.0.405` and WinApp CLI `0.9.0`.

```bat
cd /d "C:\DEV\Custom Programs\AI Workflow Center" && git pull --ff-only origin vibe/winui3-concept-17d8db && winapp run .\winui_ui\AIWorkflowCenter.WinUI.csproj --arch x64 --devtools off
```
