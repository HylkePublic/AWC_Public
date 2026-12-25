# AI Workflow Center — WinUI 3 handoff and recovery guide

## Stable base — read this first

- **Updated (UTC):** 2026-12-25T15:36:12.240Z
- **Repository:** `HylkeHuijgen/AI-Workflow-Center`
- **Active branch:** `vibe/winui3-concept-17d8db`
- **Stable application source:** `c43b64ef4db8b2df98bd251259cc0f35f061f428` (`Add WinUI dashboard telemetry preview`)
- **Restoration commit:** `12b8baf296a4e7ff7a9c4007be570ae52a28957f` (`Restore stable dashboard preview`)
- **Build status:** The user explicitly identified `c43b64e` in chat as the last stable, buildable app. Commit `12b8baf` restored its `winui_ui` application files exactly.
- **This update:** Documentation only. It does not change application code.
- **Delivery:** Direct pushes to `origin/vibe/winui3-concept-17d8db`; no pull request is wanted.

**Do not confuse the checkpoints:**

- `3ea8885` and `b4ad43b` are older visual-only checkpoints, not the latest stable dashboard.
- `bdf7f76` contains later, unverified refinements and produced the XAML build failure described below. Its changes are not in the stable tree.
- `dfad0d3` was a mistaken recovery to the older `b4ad43b` content. It was superseded by `12b8baf`; do not use it as the current base.

If a session fails, inspect the actual Git state rather than assuming HEAD or the working tree is unchanged. The branch history contains restorations and reverts, so the current file contents matter more than the latest commit title alone.

## Paths

- **Sandbox repository:** `/workspace/github__HylkeHuijgen__AI-Workflow-Center`
- **User Windows repository:** `C:\DEV\Custom Programs\AI Workflow Center`
- **WinUI project:** `winui_ui/AIWorkflowCenter.WinUI.csproj`
- **Project documentation:** `winui_ui/README.md`
- **This handoff:** `winui_ui/HANDOFF.md`

The sandbox is not user-visible. Deliver work through GitHub; do not tell the user to open a sandbox-only path.

## Current application at the stable base

This is a standalone, unpackaged WinUI 3/C# concept application. It has a native Acrylic Thin backdrop, a custom title bar, the approved dark-glass visual system, placeholder navigation, three local service-preview cards, reusable donut gauges, and a deterministic sample telemetry graph.

There is no Python backend, IPC, real service control, live telemetry, tools implementation, settings persistence, or port of the existing application's functionality.

### Native window and backdrop

- `MainWindow` uses `DesktopAcrylicController` with `DesktopAcrylicKind.Thin`.
- `SystemBackdropConfiguration.IsInputActive` is initialized to `true` and is not cleared on deactivation. This preserves transparency when the window loses focus.
- `DispatcherQueue.EnsureSystemDispatcherQueue()` is called before controller attachment.
- Attachment uses `AddSystemBackdropTarget(this.As<ICompositionSupportsSystemBackdrop>())` and `SetSystemBackdropConfiguration(...)`.
- Controller disposal and event cleanup occur when replacing the backdrop or closing the window.
- **Use solid fallback / Use Acrylic Thin** switches between the controller and an explicit solid brush.
- Dashboard diagnostics show the Windows version, acrylic support, and controller state such as **Active**, **Fallback**, or **HighContrast**.
- The custom `TitleBar` uses `ConceptPanelBrush`, matching the sidebar and cards.
- The initial window size is 1180×760, with per-monitor DPI awareness in `app.manifest`.
- The stable base sets `OverlappedPresenter.PreferredMinimumWidth = 800` and `PreferredMinimumHeight = 600`. This is a presenter preference, not proof of a hard resize constraint; the user later reported that the minimum was not enforced.

### Service-preview cards

- Three reusable `ServiceCard` controls are fixed at **288×288** and arranged horizontally with 16-pixel spacing.
- An inner horizontal `ScrollViewer` keeps all three cards on one row and scrolls at narrow widths; the outer page scroll viewer disables horizontal scrolling.
- llama.cpp and OpenWebUI receive CPU and RAM gauges. ComfyUI receives CPU, RAM, and GPU gauges.
- Each card is explicitly labeled `SERVICE PREVIEW` and `SAMPLE DATA - NO BACKEND`.
- Start, stop, and restart buttons use play, cross, and refresh glyphs with the 32×32 `SquareIconButtonStyle`.
- Buttons only change local preview state. They never start, stop, restart, adopt, or monitor real services.
- In the stable layout, uptime is at the top-right and the buttons are in the row beneath the title. Swapping those positions is a later pending request, not current behavior.
- A one-second `DispatcherTimer` updates local uptime only while the preview is running.
- `ServiceCard.FormatUptime` formats values as `23s` below 60 seconds, `4m` below 60 minutes, and `3h 23m` thereafter.

Current deterministic card values in `MainWindow.xaml.cs`:

- llama.cpp: CPU 42, RAM 67, `10.7 GB`.
- OpenWebUI: CPU 22, RAM 31, `4.9 GB`.
- ComfyUI: CPU 73, RAM 58, `9.2 GB`; GPU 86, `9.2 GB`.

### Gauges

- `TelemetryGauge` is a dependency-free custom-painted donut gauge.
- The stable control is 108 pixels high with a 64×64 gauge surface; `ServiceCard` gives its gauge grid a height of 108.
- Arc center is 32 and radius is 29.
- Values are clamped to 0–100.
- Arc colors are green below 70%, gold from 70% through below 90%, and red at 90% and above.

### Telemetry graph

- `TelemetryGraph` uses custom painting with no chart dependency.
- The stable graph contains **150 deterministic samples** at two-second intervals.
- `GraphSurface` height is **260** pixels.
- The selector provides `all`, `llama`, `openwebui`, and `comfy` modes; all-services is the default.
- RAM is solid, CPU uses dash pattern `{ 1, 3 }`, and GPU uses `{ 6, 3 }`.
- Service colors are llama blue, OpenWebUI green, and ComfyUI gold.
- The graph includes a shared 0–100% axis, grid, percentage labels, time labels, service legend, and metric-style legend.
- The stable graph has **no drag-to-pan behavior** and has **not** been reduced by 15%. Those are later pending requests.

### Approved visual system

- The page/outer shell is darker; the sidebar, cards, and title bar share the lighter `ConceptPanelBrush`.
- Do not reintroduce a separate body brush behind the cards; that caused double tinting.
- `GlassCard` is a reusable `ContentControl` with a sharp 2-pixel ring shadow and diagonal gradient border.
- The shadow uses `GeometryGroup.FillRule = FillRule.EvenOdd`, not a full rectangle behind the translucent card.
- Outer shadow radius is card radius plus `ShadowOffset`; inner radius is the card radius. This fixed the bottom-right horizontal shadow artifact.
- `GlassCard.OnApplyTemplate()` is `protected override`.
- `Path` is aliased with `using Path = Microsoft.UI.Xaml.Shapes.Path;`.
- Pill and square-icon buttons use vector `Rectangle` shapes with `UseLayoutRounding="False"` for smoother corners.
- Inactive and hovered pills remain transparent; pressed pills fill blue; selected navigation remains blue.

Important brushes in `App.xaml`:

| Resource | Value |
|---|---|
| `ConceptTextBrush` | `#FFF3F6FB` |
| `ConceptMutedBrush` | `#FFB0BAC8` |
| `ConceptAccentBrush` | `#FF1598E6` |
| `ConceptShellBrush` | `#980B0D14` |
| `ConceptSolidBrush` | `#FF0B0D14` |
| `ConceptPanelBrush` | `#18FFFFFF` |
| `ConceptBorderBrush` | `#30FFFFFF` |
| `ConceptPillBorderBrush` | `#60FFFFFF` |
| `ConceptPillHoverBrush` | `#90FFFFFF` |
| `ConceptShadowBrush` | `#40000000` |
| `ServiceLlamaBrush` | `#FF1598E6` |
| `ServiceOpenWebUiBrush` | `#FF42D392` |
| `ServiceComfyUiBrush` | `#FFE5B567` |
| `TelemetryGoodBrush` | `#FF42D392` |
| `TelemetryWarningBrush` | `#FFE5B567` |
| `TelemetryErrorBrush` | `#FFFF6B6B` |

`ConceptGlassBorderBrush` currently uses `StartPoint="1,0"`, `EndPoint="0,1"`, with stops `#60FFFFFF` at 0, `#24FFFFFF` at 0.45, and `#10FFFFFF` at 1.

## File map

- `winui_ui/AIWorkflowCenter.WinUI.csproj` — target framework, deployment mode, and pinned packages.
- `winui_ui/App.xaml` — brushes, pill/icon styles, navigation style, and `GlassCard` template.
- `winui_ui/App.xaml.cs` — application lifecycle and main-window creation.
- `winui_ui/MainWindow.xaml` — shell, sidebar, navigation, service row, and graph host.
- `winui_ui/MainWindow.xaml.cs` — acrylic controller, diagnostics, sample values, navigation, and presenter minimum preference.
- `winui_ui/GlassCard.cs` — reusable rounded EvenOdd shadow-mask generation.
- `winui_ui/ServiceCard.xaml` and `.xaml.cs` — 288×288 local service-preview card and uptime state.
- `winui_ui/TelemetryGauge.xaml` and `.xaml.cs` — reusable donut gauge.
- `winui_ui/TelemetryGraph.xaml` and `.xaml.cs` — deterministic selectable sample graph.
- `winui_ui/app.manifest` — Windows compatibility and per-monitor DPI awareness.
- `winui_ui/README.md` — run instructions and current visual checks.
- `winui_ui/HANDOFF.md` — this recovery guide.

## Project and dependency state

- `TargetFramework`: `net10.0-windows10.0.26100.0`
- `TargetPlatformMinVersion`: `10.0.17763.0`
- `OutputType`: `WinExe`
- `UseWinUI`: `true`
- `WindowsPackageType`: `None`
- `WindowsAppSDKSelfContained`: `false`
- `EnableMsixTooling`: `false`
- `ImplicitUsings`: `enable`
- `Nullable`: `enable`
- Runtime identifiers: `win-x86;win-x64;win-arm64`

Pinned packages:

- `Microsoft.Windows.SDK.BuildTools` `10.0.26100.7175`
- `Microsoft.WindowsAppSDK` `1.8.260317003`

There are no third-party UI, charting, MVVM, or shadow packages.

## Build and run on Windows

Prerequisites previously installed:

- Microsoft .NET SDK 10 (`10.0.405`)
- Windows App Development CLI / `winapp` (`0.9.0`)

If needed again:

```bat
winget install --id Microsoft.DotNet.SDK.10 --exact --source winget
winget install --id Microsoft.WinAppCli --exact --source winget
```

Close and reopen Command Prompt after installation. The established update-and-run command, pasted as one line, is:

```bat
cd /d "C:\DEV\Custom Programs\AI Workflow Center" && git pull --ff-only origin vibe/winui3-concept-17d8db && winapp run .\winui_ui\AIWorkflowCenter.WinUI.csproj --arch x64 --devtools off
```

`winapp run` restores packages, builds, installs the matching Windows App SDK runtime when needed, and launches the app. Follow any Developer Mode prompt.

## Verification and the later build failure

- The user identified `c43b64e` as the last stable buildable app; `12b8baf` restored that application tree exactly.
- Earlier iterations used XML parsing, resource/event-handler checks, C# brace checks, uptime-boundary checks, and `git diff --check`.
- The Linux sandbox cannot compile or render this WinUI project. Real Windows compilation and visual verification remain necessary after every functional change.
- Later commit `bdf7f76` failed in **MarkupCompilePass1** at `Microsoft.UI.Xaml.Markup.Compiler.interop.targets(594,9)` with generic `MSB3073`. Its root cause was not established.
- The compiler saves detailed JSON output only after success, which explains empty failure artifacts. Do not repeat the abandoned Wine/Mono/local-compiler investigation or request more compiler JSON.
- Do not assume that reverting only part of `bdf7f76` is sufficient; reapply its intended features independently and build after each one.

## Later requests not present in the stable base

These were requested after `c43b64e` and must not be documented as working current behavior:

1. Reduce service cards by at least 30%, preferably more.
2. Swap the positions of uptime and the start/stop/restart buttons.
3. Re-angle every card border gradient to 45 degrees.
4. Make the graph draggable to navigate history, with double-click returning to latest.
5. Reduce graph size by approximately 15%.
6. Enforce a real 800×600 minimum window size; the presenter preference was reported not to enforce it.

The unverified `bdf7f76` attempted these as a batch. Do not restore that batch wholesale. Implement one small change at a time from the stable base and obtain a Windows build after each.

## Recovery procedure for a new session

1. Read `winui_ui/HANDOFF.md` and `winui_ui/README.md`.
2. Inspect actual state:

   ```bash
   cd /workspace/github__HylkeHuijgen__AI-Workflow-Center
   git status --short --branch
   git log -8 --oneline --decorate
   git rev-parse HEAD
   git ls-remote origin refs/heads/vibe/winui3-concept-17d8db
   ```

3. If cloning is necessary:

   ```bash
   gh repo clone HylkeHuijgen/AI-Workflow-Center /workspace/github__HylkeHuijgen__AI-Workflow-Center -- --depth 1
   cd /workspace/github__HylkeHuijgen__AI-Workflow-Center
   git fetch origin vibe/winui3-concept-17d8db
   git switch --track origin/vibe/winui3-concept-17d8db
   ```

   If the local branch already exists, use `git switch vibe/winui3-concept-17d8db`.

4. At this handoff, application files match `c43b64e`; only this documentation should differ. To inspect the difference:

   ```bash
   git diff --name-only c43b64e HEAD -- winui_ui
   ```

5. Read the files being changed and the nearest equivalent code before editing.
6. Use narrow verification only. Do not run the old full Python suite for a small WinUI change; a previous 65-test run took 991.907 seconds and the user explicitly rejected that wait.
7. Stage explicit paths only. Never use `git add -A` or `git add .`; exclude generated `bin/` and `obj/` content.
8. Push focused changes directly to `vibe/winui3-concept-17d8db`; no PR is wanted.
9. After every push, end the user-facing response with the established pull-and-run command above.

If a new change breaks the build, preserve it in Git, restore application files from the user-confirmed `c43b64e` base using a normal restoration/revert commit, and reapply work incrementally. Do not use `git reset --hard` as routine recovery, and do not return to the older `b4ad43b` or broken `bdf7f76` content.

## Known limitations and approaches not to redo

- No backend/IPC, real service control, live monitoring, log capture, or HTTP readiness exists.
- Tools, Settings, and other non-dashboard pages remain placeholders.
- Existing Python themes and functionality have not been ported.
- Do not set `IsInputActive` to false on focus loss; that caused the solid-window bug.
- Do not replace the masked ring shadow with a full dark rectangle; it darkens translucent card interiors.
- When changing the shadow, preserve outer-radius compensation and `Stretch="None"`.
- Do not reintroduce a separate dark body brush behind every card.
- Do not return to PySide screen-capture blur, `QScreen.grabWindow`, `SetWindowCompositionAttribute`, or `DwmExtendFrameIntoClientArea`; those caused opacity, performance, or ghosting problems.
- Acrylic can legitimately fall back when Windows transparency effects are disabled, Battery Saver or High Contrast is active, hardware is insufficient, or the session is over RDP/a VM. Check in-app diagnostics before changing XAML.

## Branch relationship and functionality-port warning

The WinUI branch began from `master` at `e3a9a78`, not from the latest PySide6 work. Do not assume the newest `qt_ui` files or Python backend changes are present.

The separate PySide6 branch was `vibe/pyside6-port-e0e28a`, last known at `a98014f` (`v0.8.13a`). Verify its current state before using it as a backend reference, and never push WinUI changes to that branch.

Before porting functionality, choose and document one approach:

1. **Hybrid:** WinUI shell with the existing Python backend over localhost HTTP or named pipes/IPC. Fastest and lowest-risk migration, but retains Python and adds an IPC boundary.
2. **Full native:** Rewrite backend and tools in C#/WinUI. More work and regression risk, but removes the launcher’s Python dependency. External AI services keep their own dependencies either way.

Get explicit approval before starting functionality porting. Begin with one real service vertical slice rather than rewriting every page and tool.

## Command Prompt and user preferences

- The user works in **cmd**, not PowerShell. Quote paths because the Windows repository path contains spaces.
- Prefer one single-line command; multiline pasting previously caused accidental command concatenation.
- `git pull origin <branch>` does not switch branches. Switch first and use `git pull --ff-only` to avoid an accidental merge.
- If Command Prompt reports “not a git repository,” change to `C:\DEV\Custom Programs\AI Workflow Center` first.
- If an accidental merge opens Vim, press **Esc**, type `:cq`, press Enter, then run `git merge --abort` inside the correct repository and inspect `git status`.
- Keep changes small and visual iterations easy to compare.
- Use narrow, relevant verification rather than long unrelated test runs.
- After a push, provide both the Git pull command and the app-run command.
- Do not start a large functionality rewrite without explicit approval.

## Reference images

Earlier visual comparisons used conversation attachments named `ExampleApp.png` and `MyApp.png`. These attachments are not committed and may not survive another session failure. Ask the user to re-upload them if another visual comparison is needed.
