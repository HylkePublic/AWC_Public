# AI Workflow Center — WinUI 3 handoff and recovery guide

## Current checkpoint — read this first

- **Updated (UTC):** 2026-12-25T17:26:59.236Z
- **Repository:** `HylkeHuijgen/AI-Workflow-Center`
- **Active branch:** `vibe/winui3-concept-17d8db`
- **Last user-confirmed buildable checkpoint:** `6ec986fd6e01101651a518a8c4dcebf82e330640` (`Remove incompatible graph pointer device filter`). The user confirmed that this version built and ran before the latest requests.
- **New implementation commits after that checkpoint:**
  - `4049707` — `Constrain interactive window resizing to minimum size`
  - `cc36d29` — `Increase service cards and tighten telemetry layout`
  - `c8f11f1` — `Grow telemetry history with runtime and add time ranges`
  - `6c8a40e` — `Port PySide settings page to WinUI`
  - `3fb8962` — `Harden theme and graph initialization`
  - `6c22f3c` — `Move telemetry uptime and selectors into compact header`
  - `741e005` — `Clamp native sizing messages to minimum window size`
- **Build status:** The new commits have passed narrow static validation in the Linux sandbox. They have **not** been compiled or visually verified on Windows yet. Do not call the current HEAD a confirmed Windows build until the user runs it successfully.
- **Delivery:** Direct pushes to `origin/vibe/winui3-concept-17d8db`; no pull request is wanted.
- **Backend boundary:** Service buttons and telemetry remain local deterministic previews. Settings persistence and local app actions are implemented, but no Python backend/IPC or real service control exists.

**Do not confuse the checkpoints:**

- `6ec986f` is the latest user-confirmed buildable version, not the current desired feature set.
- `c43b64e` was an older user-confirmed dashboard base.
- `bdf7f76` was an earlier unverified batch with a XAML build failure. Do not restore it wholesale.
- `dfad0d3` was a mistaken recovery and must not be used as the current base.
- The current `WindowSizeLimits` implementation was added independently because the later `AppWindow.Changed` approach did not constrain interactive resizing. Its presence does not make the old `bdf7f76` batch safe to restore.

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

### Native window and minimum size

- `MainWindow` uses `DesktopAcrylicController` with `DesktopAcrylicKind.Thin` for glass presets.
- `SystemBackdropConfiguration.IsInputActive` remains `true` after focus loss.
- `DispatcherQueue.EnsureSystemDispatcherQueue()` is called before attachment.
- Attachment uses `AddSystemBackdropTarget(this.As<ICompositionSupportsSystemBackdrop>())` and `SetSystemBackdropConfiguration(...)`.
- Light presets use `SystemBackdropTheme.Light`; dark presets use `SystemBackdropTheme.Dark`.
- Solid presets remove the acrylic controller and use an opaque root background.
- **Use solid fallback / Use Acrylic Thin** remains available for glass presets. It is disabled for solid presets.
- The initial size is 1180×760 with per-monitor DPI awareness.
- `WindowSizeLimits` subclasses the native window after the initial `AppWindow.Resize`, ensuring the HWND has been realized before hooks are installed.
- It handles `WM_GETMINMAXINFO` (`0x0024`), `WM_SIZING` (`0x0214`), and `WM_WINDOWPOSCHANGING` (`0x0046`). The minimum is 800×600 scaled from 96 DPI using `GetDpiForWindow`.
- `WM_SIZING` clamps the native `RECT` while preserving the opposite edge for left/top/corner drags. `WM_WINDOWPOSCHANGING` clamps `WINDOWPOS.Cx/Cy` for programmatic and presenter-driven size changes, except while iconic or when `SWP_NOSIZE` is set.
- `SetWindowSubclass`, `RemoveWindowSubclass`, and `DefSubclassProc` are declared with Comctl32 P/Invoke; the delegate is retained for the subclass lifetime and removed in `Window_Closed`.
- `OverlappedPresenter.PreferredMinimumWidth/Height` remain as a fallback. The old `AppWindow.Changed` resize handler was removed because it only corrected size after the fact.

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
2. **Service Paths** — Browse buttons for `llama_bat`, `openwebui_bat`, and `comfy_bat` using `FileOpenPicker` initialized with the native window handle.
3. **Actions** — Open Logs, Restart Launcher, and Exit.
4. **Hotkeys** — PySide6 F1-F6 reference text. WinUI service hotkeys are not bound; Restart Launcher supplies the equivalent F6 action.
5. **Changelog** — a compact WinUI summary and a pointer to the full Python history; the entire Python changelog has not been copied.

`AppSettings.cs` implements the existing `Config/User_config.txt` key/value format:

- Keys read/written: `theme`, `tile_mode`, `llama_bat`, `openwebui_bat`, `comfy_bat`.
- Existing comments, unknown keys, and unrelated values are preserved by line-oriented upserts.
- Existing user choices are honored on startup. Fresh defaults are `dark_glass` and `text`.
- The store locates the repository by walking up from `AppContext.BaseDirectory` until it finds `AI_Launcher.py` and `Config`; otherwise it uses the current directory.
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
- `MainWindow.xaml` / `.cs` — shell, navigation, dashboard, acrylic, theme/tile-mode application, restart/exit, and minimum-size integration.
- `WindowSizeLimits.cs` — native minimum-size enforcement across track, edge-sizing, and window-position messages.
- `GlassCard.cs` — approved reusable rounded ring-shadow generation.
- `ServiceCard.xaml` / `.cs` — 250×250 local service preview and uptime.
- `TelemetryGauge.xaml` / `.cs` — compact custom-painted donut gauge.
- `TelemetryGraph.xaml` / `.cs` — runtime-growing deterministic graph, viewports, pan, and downsampling.
- `SettingsPage.xaml` / `.cs` — ported Settings UI and local actions.
- `AppSettings.cs` — settings model and compatible local persistence.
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

- Static checks cover XAML parsing, resource/event-handler resolution, exact card/gauge values, graph range/pan/downsampling math, settings/theme wiring, C# braces, and `git diff --check`.
- The Linux sandbox cannot compile or render WinUI. Windows compilation and visual/functional verification remain required for every new checkpoint.
- If a build fails, preserve the focused commits and report the exact error. Bisect using `4049707`, `cc36d29`, `c8f11f1`, `6c8a40e`, `3fb8962`, `6c22f3c`, and `741e005`; do not start another Wine/Mono/local-compiler investigation or restore `bdf7f76` wholesale.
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
- Prefer one single-line command; multiline pasting previously caused accidental command concatenation.
- `git pull origin <branch>` does not switch branches. Switch first and use `git pull --ff-only`.
- If Command Prompt reports “not a git repository,” change to `C:\DEV\Custom Programs\AI Workflow Center` first.
- If an accidental merge opens Vim, press **Esc**, type `:cq`, press Enter, then run `git merge --abort` inside the correct repository and inspect `git status`.
- Keep changes small and use narrow, relevant verification.
- After a push, provide both the Git pull command and the app-run command.
- Do not start a large functionality rewrite without explicit approval.

## Reference images

Earlier visual comparisons used conversation attachments named `ExampleApp.png` and `MyApp.png`. These attachments are not committed and may not survive another session failure. Ask the user to re-upload them if another visual comparison is needed.
