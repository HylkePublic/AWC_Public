# AI Workflow Center — WinUI 3 handoff and recovery guide

## Current checkpoint — read this first

- **Updated (UTC):** 2026-12-25T18:15:28.454Z
- **Repository:** `HylkeHuijgen/AI-Workflow-Center`
- **Active branch:** `vibe/winui3-concept-17d8db`
- **Last user-confirmed buildable checkpoint:** `b459a418b763c934ca5e765691feac78729a9eb5` (`Document presenter-only window sizing recovery`). The user confirmed that movement was free again and reviewed the resulting minimum-size screenshot.
- **Current implementation:** HEAD contains the cleaned UI text, content-measured minimum window size, merged configuration loading, service-path detection/validation, and the missing-path setup dialog. The Full-HD commits `aef0e49` and `73d4209` remain superseded.
- **Build status:** The current changes have passed narrow static validation in the Linux sandbox. They have **not** been compiled or visually verified on Windows yet. Do not call the current HEAD a confirmed Windows build until the user runs it successfully.
- **Delivery:** Direct pushes to `origin/vibe/winui3-concept-17d8db`; no pull request is wanted.
- **Backend boundary:** Service buttons and telemetry remain local deterministic previews. Configuration merging, path detection/validation, setup persistence, and local app actions are implemented, but no Python backend/IPC or real service control exists. The user approved only the configuration/service-path foundation; do not start theme refinement or real service control without a new request.

**Do not confuse the checkpoints:**

- `b459a41` is the latest user-confirmed buildable version, not the current desired feature set.
- `aef0e49` and `73d4209` implemented the rejected Full-HD minimum. Do not restore them; current HEAD replaces that logic with content measurement.
- `6ec986f` and `c43b64e` were older user-confirmed dashboard bases.
- `bdf7f76` was an earlier unverified batch with a XAML build failure. Do not restore it wholesale.
- `dfad0d3` was a mistaken recovery and must not be used as the current base.
- `741e005` added native sizing/position hooks and was reverted by `edd82a4` after the user reported that the window became stuck toward the lower-right and could not move up or left. Do not reapply that hook.
- The earlier `WindowSizeLimits` subclass was also deleted by `c806071`. The current minimum-size implementation is presenter-only and uses no P/Invoke or native message subclass.

Inspect actual Git state after any session failure; branch history contains restorations and reverts.

## Paths

- **Sandbox repository:** `/workspace/github__HylkeHuijgen__AI-Workflow-Center`
- **User Windows repository:** `C:\DEV\Custom Programs\AI Workflow Center`
- **WinUI project:** `winui_ui/AIWorkflowCenter.WinUI.csproj`
- **Project documentation:** `winui_ui/README.md`
- **This handoff:** `winui_ui/HANDOFF.md`
- **PySide6 reference branch:** `origin/vibe/pyside6-port-e0e28a`; read it with `git show`, never push WinUI work to it.

The sandbox is not user-visible. Deliver work through GitHub; do not tell the user to open a sandbox-only path.

## Current application

### Configuration and service-path foundation

- `SettingsStore.Load()` merges the existing five settings in this order: built-in defaults → `Config/System_config.txt` → `Config/User_config.txt`. Later values win. The tracked system template was changed from `dark` to `dark_glass` so this merge preserves the existing WinUI default; no theme implementation was changed.
- `SettingsStore.Save()` upserts only the five raw values into `User_config.txt`. Existing comments, unknown keys, and unrelated values in that file remain intact.
- `ServicePathDetector` ports the PySide6 candidate order for llama.cpp, OpenWebUI, and ComfyUI: `%USERPROFILE%` candidates first, then existing C:/D:/E: roots in the same filename-group order. Validation requires an existing file with a case-insensitive `.bat` extension.
- A nonempty configured path wins even if invalid, so the UI can report it. An empty configured path uses the detected fallback through `AppSettings.GetEffectiveServicePath()`. `RequiresSetup` is true when any effective path is missing or invalid.
- Detected fallbacks are stored separately in `DetectedLlamaBat`, `DetectedOpenWebUiBat`, and `DetectedComfyBat`. Save writes the raw `LlamaBat`, `OpenWebUiBat`, and `ComfyBat` values, not effective paths, so detection alone does not create user overrides.
- `ServicePathRow` is shared by Settings and setup. It provides the label, bounded/wrapped path, Found/Not found status, and Browse button. Browse uses `FileOpenPicker` initialized with the owner window handle, validates the selected `.bat`, updates the shared `AppSettings`, refreshes the row, and saves immediately. Status and errors are sent through `StatusMessage`.
- `MainWindow.RootGrid_SetupLoaded` runs once after layout and only when `RequiresSetup` is true. It shows a standard `ContentDialog` containing `SetupView`; `XamlRoot` is explicitly assigned as required by WinUI 3. The standard dialog is used instead of deriving a custom ContentDialog, avoiding the derived-control default-style issue.
- Continue calls `SetupView.Save()` and cancels dialog closure if saving fails. Continue otherwise opens the app even with missing paths. Exit, Escape, or closing the dialog closes the app. Browsing saves immediately even if the user later exits. The prompt returns on the next launch while any effective path remains invalid.
- `SetupView` uses a vertical ScrollViewer capped at 360 pixels for long paths. No real service is started, stopped, restarted, or adopted by this work.

### Native window and minimum size

- `MainWindow` uses `DesktopAcrylicController` with `DesktopAcrylicKind.Thin` for glass presets.
- `SystemBackdropConfiguration.IsInputActive` remains `true` after focus loss.
- `DispatcherQueue.EnsureSystemDispatcherQueue()` is called before attachment.
- Attachment uses `AddSystemBackdropTarget(this.As<ICompositionSupportsSystemBackdrop>())` and `SetSystemBackdropConfiguration(...)`.
- Light presets use `SystemBackdropTheme.Light`; dark presets use `SystemBackdropTheme.Dark`.
- Solid presets remove the acrylic controller and use an opaque root background.
- **Use solid fallback / Use Acrylic Thin** remains available for glass presets. It is disabled for solid presets.
- The constructor applies a known presenter-only 800×600 temporary minimum and starts at 1180×760. Once `RootGrid.Loaded` fires, it unsubscribes the handler and measures the final layout.
- `MeasurePage` measures Dashboard, Settings, and the placeholder page separately. Each page is measured three times at its natural width so wrapping stabilizes. `ServiceCardRow` is also measured directly with infinite available width so its horizontal `ScrollViewer` cannot under-report the three-card requirement. The largest content width and height are retained, then the original page visibility and title are restored before the window is resized.
- The required outer size adds `SidebarBorder.ActualWidth`, `AppTitleBar` height, `PageContent` padding, and the native frame overhead from `AppWindow.Size - RootGrid.ActualWidth/ActualHeight`. Using the actual root layout size avoids counting the extended custom title bar twice. XAML DIPs are multiplied by `RootGrid.XamlRoot.RasterizationScale` before being combined with physical `AppWindow` and work-area pixels. Presenter minimums and `AppWindow.Resize` both use outer physical pixels.
- `MainWindow` creates a new presenter with `OverlappedPresenter.Create()`, assigns the measured minimums, applies it with `AppWindow.SetPresenter(presenter)`, reapplies `ExtendsContentIntoTitleBar` and `SetTitleBar`, and resizes to the measured outer size.
- The final window is centered within `DisplayArea.GetFromWindowId(AppWindow.Id, DisplayAreaFallback.Nearest)?.WorkArea`. The work area excludes the taskbar. The measured minimum is capped to that work area only when necessary, preventing an off-screen minimum on smaller monitors; scrolling can still be unavoidable there.
- Service-path text has `MaxWidth="420"` so a long saved path cannot force an excessively wide minimum.
- There is no `WindowSizeLimits` file, native subclass, P/Invoke sizing hook, `WM_SIZING`, or `WM_WINDOWPOSCHANGING` handling. The old `AppWindow.Changed` after-the-fact resize handler is also absent. Measurement happens once at startup; monitor/DPI-change retargeting is not implemented.
- Instructional prototype/preview labels, deterministic-sample caveats, placeholder explanations, Settings behavior notes, and UI-hint tooltips were removed. Functional labels, telemetry values, status/error feedback, the hotkey list, and the compact changelog remain. `GraphHintText` and `PageSubtitleText` were removed from both XAML and code-behind.

### Service cards and gauges

- Three reusable `ServiceCard` controls are **250×250**, a 25% increase from 200×200. Card padding, buttons, fonts, and gauges were scaled with the cards.
- An inner horizontal `ScrollViewer` keeps all three cards on one row and scrolls at narrow widths.
- Start/stop/restart buttons are at the top-right and use 32×32 local dimensions with 15-pixel glyphs.
- Uptime is beneath the title; state text is right-aligned in that row.
- Buttons only change local preview state. Uptime formats as `23s`, `4m`, and `3h 23m`.
- `TelemetryGauge` is 103 pixels high with 18/65/20 rows and a 65×65 surface. Arc center is 32.5 and radius is 28.5; ellipse/arc strokes are 6 pixels.
- CPU/RAM gauges are used for llama.cpp and OpenWebUI; ComfyUI also has GPU.
- `RefreshTheme` methods reapply shared brushes to custom-painted gauges, cards, and the graph.

Current deterministic card values:

- llama.cpp: CPU 42, RAM 67, `10.7 GB`.
- OpenWebUI: CPU 22, RAM 31, `4.9 GB`.
- ComfyUI: CPU 73, RAM 58, `9.2 GB`; GPU 86, `9.2 GB`.

### Runtime telemetry graph

- The graph card and control are explicitly top-aligned and use 16-pixel card padding, preventing the previous stretched empty bottom area.
- `GraphSurface` remains 221 pixels high.
- One deterministic sample is created at startup and one is appended every two seconds of application runtime. If the control is unloaded and reloaded, missed intervals are caught up from the elapsed-runtime calculation based on `_startedAt`.
- `GraphUptimeText` displays only `HH:mm:ss` uptime in a right-aligned row immediately above the plot. The sample count is not displayed.
- Service and viewport dropdowns are stacked horizontally in the telemetry card's top-right header corner.
- Sample values remain deterministic sinusoidal sample data, not live monitoring.
- Viewport tags and sample counts at two seconds per sample:

  | Choice | Tag | Samples |
  |---|---:|---:|
  | 5 minutes | `150` | 150 |
  | 15 minutes | `450` | 450 |
  | 1 hour | `1800` | 1,800 |
  | 6 hours | `10800` | 10,800 |
  | 12 hours | `21600` | 21,600 |
  | 24 hours | `43200` | 43,200 |
  | Total uptime | `total` | All available samples |

- A filling fixed viewport is right-aligned so early samples do not stretch across the full time range. Total uptime uses all available history.
- Dragging uses the active viewport size for pan deltas. Pan is clamped to available history; double-click returns to latest.
- Long series are painted with at most approximately 600 points per metric while retaining the full sample history for navigation.
- Pointer handlers are attached in C#. Do not reintroduce the removed `PointerDeviceType` mouse filter; the SDK produced missing-type and then incompatible-enum build errors. Pointer dragging currently has no mouse-button filter.
- Service selection and line styles remain: all/llama/OpenWebUI/ComfyUI, solid RAM, dotted CPU `{1,3}`, dashed GPU `{6,3}`.

### Settings ported from PySide6

`SettingsPage` is a real navigation page, not the old placeholder. It contains:

1. **Appearance** — theme selector and quick-action Text/Icons selector.
2. **Service Paths** — shared `ServicePathRow` controls for `llama_bat`, `openwebui_bat`, and `comfy_bat`, with auto-detected fallbacks, validation, and Browse using `FileOpenPicker` initialized with the native window handle.
3. **Actions** — Open Logs, Restart Launcher, and Exit.
4. **Hotkeys** — PySide6 F1-F6 reference text. WinUI service hotkeys are not bound; Restart Launcher supplies the equivalent F6 action.
5. **Changelog** — a compact WinUI summary; the entire Python changelog has not been copied.

`AppSettings.cs` implements the existing configuration key/value format:

- Keys read/written: `theme`, `tile_mode`, `llama_bat`, `openwebui_bat`, `comfy_bat`.
- Load precedence is built-in defaults → `System_config.txt` → `User_config.txt`.
- Existing comments, unknown keys, and unrelated values in `User_config.txt` are preserved by line-oriented upserts.
- Existing user choices are honored on startup. Fresh defaults are `dark_glass` and `text`.
- Raw configured paths and detected fallback paths are separate; only raw values are saved.
- The store locates the repository by walking up from `AppContext.BaseDirectory` until it finds `AI_Launcher.py` and `Config`; otherwise it uses the current directory. An internal root-directory constructor supports isolated validation.
- Open Logs uses the repository `Logs` directory. Restart uses `Environment.ProcessPath`; Exit closes the main window.
- Service paths are persisted for Python compatibility but are not used for WinUI service control.

`ThemeCatalog.cs` contains nine presets in PySide6 order:

1. Dark Glass
2. Light Glass
3. Medieval Glass
4. Bloodmoon Glass
5. Violet Respawn Glass (`voilet_respawn_glass` key for compatibility)
6. Matrix Glass
7. Glass
8. Dark - solid
9. Light-Solid

Removed solid names `medieval`, `bloodmoon`, `voilet_respawn`/`violet_respawn`, and `matrix` migrate to their Glass variants. `ThemeManager` mutates the existing shared brush objects rather than replacing them, allowing existing `StaticResource` references to receive color changes. It also updates the shared 45-degree gradient and diagnostic brush. `Microsoft.UI.ColorHelper.FromArgb` is fully qualified to avoid namespace ambiguity.

### Approved visual system

- Preserve the custom title bar, shared panel brushes, vector pill/icon buttons, and EvenOdd ring shadow.
- Outer shadow radius is card radius plus `ShadowOffset`; inner radius is the card radius. Do not replace it with a full rectangle behind translucent cards.
- `GlassCard.OnApplyTemplate()` remains `protected override`; `Path` remains aliased to `Microsoft.UI.Xaml.Shapes.Path` where needed.
- `ConceptGlassBorderBrush` uses `StartPoint="0,0"` and `EndPoint="1,1"` for the requested 45-degree angle.
- Do not reintroduce a separate body brush behind cards; that caused double tinting.

## File map

- `App.xaml` / `App.xaml.cs` — application resources, styles, and lifecycle.
- `MainWindow.xaml` / `.cs` — shell, navigation, dashboard, acrylic, theme/tile-mode application, restart/exit, minimum-size integration, and missing-path setup dialog.
- `GlassCard.cs` — approved reusable rounded ring-shadow generation.
- `ServiceCard.xaml` / `.cs` — 250×250 local service preview and uptime.
- `TelemetryGauge.xaml` / `.cs` — compact custom-painted donut gauge.
- `TelemetryGraph.xaml` / `.cs` — runtime-growing deterministic graph, viewports, pan, and downsampling.
- `SettingsPage.xaml` / `.cs` — ported Settings UI and local actions.
- `ServicePathRow.xaml` / `.cs` — shared path display, validation, Browse, and save row.
- `SetupView.xaml` / `.cs` — reusable missing-path setup content hosted by a standard ContentDialog.
- `AppSettings.cs` — settings model, merged loading, effective paths, and compatible local persistence.
- `ServicePaths.cs` — PySide6-compatible candidate detection and `.bat` validation.
- `ThemeCatalog.cs` — nine theme presets, migrations, and shared-brush application.
- `README.md` / `HANDOFF.md` — current behavior, verification, and recovery instructions.

## Project state

- `TargetFramework`: `net10.0-windows10.0.26100.0`
- `TargetPlatformMinVersion`: `10.0.17763.0`
- `OutputType`: `WinExe`
- `UseWinUI`: `true`
- `WindowsPackageType`: `None`
- `WindowsAppSDKSelfContained`: `false`
- `ImplicitUsings`: `enable`
- `Nullable`: `enable`
- Pinned packages: `Microsoft.Windows.SDK.BuildTools` `10.0.26100.7175`; `Microsoft.WindowsAppSDK` `1.8.260317003`.
- No third-party UI, charting, MVVM, or settings packages were added.

## Build and run on Windows

Prerequisites previously installed: .NET SDK `10.0.405` and WinApp CLI `0.9.0`.

```bat
winget install --id Microsoft.DotNet.SDK.10 --exact --source winget
winget install --id Microsoft.WinAppCli --exact --source winget
```

Use this single-line update-and-run command from Command Prompt:

```bat
cd /d "C:\DEV\Custom Programs\AI Workflow Center" && git pull --ff-only origin vibe/winui3-concept-17d8db && winapp run .\winui_ui\AIWorkflowCenter.WinUI.csproj --arch x64 --devtools off
```

## Verification and recovery

- Static checks cover XAML parsing, resource/event-handler resolution, configuration precedence, raw-only path saving, candidate-path/validation wiring, setup-dialog behavior, exact card/gauge values, graph range/pan/downsampling math, settings/theme wiring, C# braces, and `git diff --check`.
- The Linux sandbox cannot compile or render WinUI. Windows compilation and visual/functional verification remain required for every new checkpoint.
- If a build fails, preserve the focused commits and report the exact error. Compare the current sizing/configuration/setup changes with the user-confirmed `b459a41` checkpoint; do not restore the superseded Full-HD commits, start another Wine/Mono/local-compiler investigation, or restore `bdf7f76` wholesale.
- Do not run the old full Python suite for these WinUI-only edits. A previous 65-test run took 991.907 seconds and the user rejected that wait.
- Stage explicit paths only; never `git add -A` or `git add .`. Exclude `bin/` and `obj/`.
- Push only to `origin/vibe/winui3-concept-17d8db`; never push these changes to `vibe/pyside6-port-e0e28a`.
- After every push, end the user-facing response with the established pull-and-run command above.

For a new session:

```bash
cd /workspace/github__HylkeHuijgen__AI-Workflow-Center
git status --short --branch
git log -12 --oneline --decorate
git rev-parse HEAD
git ls-remote origin refs/heads/vibe/winui3-concept-17d8db
```

If cloning is necessary:

```bash
gh repo clone HylkeHuijgen/AI-Workflow-Center /workspace/github__HylkeHuijgen__AI-Workflow-Center -- --depth 1
cd /workspace/github__HylkeHuijgen__AI-Workflow-Center
git fetch origin vibe/winui3-concept-17d8db
git switch --track origin/vibe/winui3-concept-17d8db
```

If the local branch exists, use `git switch vibe/winui3-concept-17d8db`.

## Known limitations and approaches not to redo

- No backend/IPC, real service control, live monitoring, log capture, HTTP readiness, Tools pages, diagnostics, or Resource Guard exists in WinUI.
- The complete Python changelog and WinUI service hotkey bindings are not ported.
- Do not set `IsInputActive` to false on focus loss.
- Do not replace the masked ring shadow with a full dark rectangle or remove outer-radius compensation.
- Do not return to PySide screen-capture blur, `QScreen.grabWindow`, `SetWindowCompositionAttribute`, or `DwmExtendFrameIntoClientArea`.
- Do not reintroduce the graph `PointerDeviceType` comparison or its `Windows.Devices.Input` import.
- Acrylic can legitimately fall back when transparency effects are disabled, Battery Saver/High Contrast is active, hardware is insufficient, or the session is over RDP/a VM. Check diagnostics before changing brushes.

## Branch relationship and functionality-port warning

The WinUI branch began from `master` at `e3a9a78`, not from the latest PySide6 work. Do not assume the newest `qt_ui` files or Python backend changes are present in the WinUI branch.

The separate PySide6 branch was `vibe/pyside6-port-e0e28a`, last known at `a98014f` (`v0.8.13a`). Verify its current state before using it as a reference, and never push WinUI changes to that branch.

Before porting real service functionality, choose and document one approach:

1. **Hybrid:** WinUI shell with the existing Python backend over localhost HTTP or named pipes/IPC.
2. **Full native:** Rewrite backend and tools in C#/WinUI.

Get explicit approval before starting that work. Begin with one real service vertical slice rather than rewriting every page and tool.

## Command Prompt and user preferences

- The user works in **cmd**, not PowerShell. Quote paths because the Windows repository path contains spaces.
- Do not add labels whose only purpose is to explain the UI, prototype status, or sample-data provenance. Keep functional labels, values, and action feedback.
- Prefer one single-line command; multiline pasting previously caused accidental command concatenation.
- `git pull origin <branch>` does not switch branches. Switch first and use `git pull --ff-only`.
- If Command Prompt reports “not a git repository,” change to `C:\DEV\Custom Programs\AI Workflow Center` first.
- If an accidental merge opens Vim, press **Esc**, type `:cq`, press Enter, then run `git merge --abort` inside the correct repository and inspect `git status`.
- Keep changes small and use narrow, relevant verification.
- After a push, provide both the Git pull command and the app-run command.
- Do not start a large functionality rewrite without explicit approval.
- The latest approved scope was item 1 only: configuration merging, service-path detection/validation, and missing-path setup. No theme refinement or real service control was approved.

## Reference images

Earlier visual comparisons used conversation attachments named `ExampleApp.png` and `MyApp.png`. These attachments are not committed and may not survive another session failure. Ask the user to re-upload them if another visual comparison is needed.
