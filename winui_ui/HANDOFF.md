# AI Workflow Center — WinUI 3 handoff and recovery guide

## Current checkpoint — read this first

- **Updated (UTC):** 2026-12-25T15:43:38.935Z
- **Repository:** `HylkeHuijgen/AI-Workflow-Center`
- **Active branch:** `vibe/winui3-concept-17d8db`
- **Last user-confirmed buildable application base:** `c43b64ef4db8b2df98bd251259cc0f35f061f428` (`Add WinUI dashboard telemetry preview`)
- **Current implementation commits after the previous handoff:**
  - `4512773` — `Compact service cards and swap preview controls`
  - `de00ddb` — `Set card border gradients to 45 degrees`
  - `777d171` — `Add draggable telemetry history and reduce graph height`
  - `4451c83` — `Enforce minimum window size through AppWindow`
- **Build status:** These four changes have passed narrow static validation in the Linux sandbox. They have **not** been compiled or visually verified on Windows yet. Do not describe the current checkpoint as a confirmed Windows build until the user runs it successfully.
- **Delivery:** Direct pushes to `origin/vibe/winui3-concept-17d8db`; no pull request is wanted.
- **Functionality porting:** Still paused. All service buttons and telemetry remain local previews with deterministic sample data.

**Do not confuse the checkpoints:**

- `c43b64e` is the last application base the user explicitly confirmed as buildable, but it is not the current desired feature set.
- `12b8baf` restored that stable application tree; `384653a` added the previous handoff.
- `3ea8885` and `b4ad43b` are older visual-only checkpoints.
- `bdf7f76` contains an earlier unverified batch that produced a XAML build failure. Do not restore that batch wholesale.
- `dfad0d3` was a mistaken recovery to older content and was superseded by `12b8baf`; do not use it as the current base.

If a session fails, inspect actual Git state rather than assuming HEAD or the working tree is unchanged. Current file contents and the focused commit history matter more than the latest commit title alone.

## Paths

- **Sandbox repository:** `/workspace/github__HylkeHuijgen__AI-Workflow-Center`
- **User Windows repository:** `C:\DEV\Custom Programs\AI Workflow Center`
- **WinUI project:** `winui_ui/AIWorkflowCenter.WinUI.csproj`
- **Project documentation:** `winui_ui/README.md`
- **This handoff:** `winui_ui/HANDOFF.md`

The sandbox is not user-visible. Deliver work through GitHub; do not tell the user to open a sandbox-only path.

## Current application

This is a standalone, unpackaged WinUI 3/C# concept application. It has a native Acrylic Thin backdrop, a custom title bar, the approved dark-glass visual system, placeholder navigation, three compact local service-preview cards, reusable donut gauges, and a deterministic draggable sample telemetry graph.

There is no Python backend, IPC, real service control, live telemetry, tools implementation, settings persistence, or port of the existing application's functionality.

### Native window, minimum size, and backdrop

- `MainWindow` uses `DesktopAcrylicController` with `DesktopAcrylicKind.Thin`.
- `SystemBackdropConfiguration.IsInputActive` is initialized to `true` and is not cleared on deactivation. This preserves transparency when the window loses focus.
- `DispatcherQueue.EnsureSystemDispatcherQueue()` is called before controller attachment.
- Attachment uses `AddSystemBackdropTarget(this.As<ICompositionSupportsSystemBackdrop>())` and `SetSystemBackdropConfiguration(...)`.
- Controller disposal and event cleanup occur when replacing the backdrop or closing the window.
- **Use solid fallback / Use Acrylic Thin** switches between the controller and an explicit solid brush.
- Dashboard diagnostics show the Windows version, acrylic support, and controller state such as **Active**, **Fallback**, or **HighContrast**.
- The custom `TitleBar` uses `ConceptPanelBrush`, matching the sidebar and cards.
- The initial window size is 1180×760, with per-monitor DPI awareness in `app.manifest`.
- `MinimumWindowWidth = 800` and `MinimumWindowHeight = 600` are shared by the `OverlappedPresenter` preferences and a guarded `AppWindow.Changed` handler.
- The handler checks `AppWindowChangedEventArgs.DidSizeChange`, clamps `sender.Size` with `Math.Max`, and calls `sender.Resize(new Windows.Graphics.SizeInt32(width, height))` only when a dimension is below the minimum.
- `_enforcingMinimumSize` prevents recursive resize handling; the `try/finally` always clears it. The event is unsubscribed in `Window_Closed`.
- This is a code-implemented resize clamp, not the old presenter-preference-only behavior. It still requires an on-Windows resize test.

### Compact service-preview cards

- Three reusable `ServiceCard` controls are fixed at **200×200**, reduced from 288×288. Linear width and height are 30.56% smaller; the cards remain square.
- An inner horizontal `ScrollViewer` keeps all three cards on one row and scrolls at narrow widths; the outer page scroll viewer disables horizontal scrolling.
- `GlassCard` padding is 12 pixels, leaving interior margins so content does not touch the border.
- llama.cpp and OpenWebUI receive CPU and RAM gauges. ComfyUI receives CPU, RAM, and GPU gauges.
- Each card is explicitly labeled `SERVICE PREVIEW` and `SAMPLE - NO BACKEND`.
- Start, stop, and restart buttons are at the **top-right**. They use the existing `SquareIconButtonStyle` with local 26×26 dimensions, zero padding, and 12-pixel play/cross/refresh glyphs. No separate compact button style was added.
- Uptime is in the row **beneath the title**, with local state text aligned to the right of that row. This is the requested swap from the old layout.
- Buttons only change local preview state. They never start, stop, restart, adopt, or monitor real services.
- A one-second `DispatcherTimer` updates local uptime only while the preview is running.
- `ServiceCard.FormatUptime` formats values as `23s` below 60 seconds, `4m` below 60 minutes, and `3h 23m` thereafter.

Current deterministic card values in `MainWindow.xaml.cs`:

- llama.cpp: CPU 42, RAM 67, `10.7 GB`.
- OpenWebUI: CPU 22, RAM 31, `4.9 GB`.
- ComfyUI: CPU 73, RAM 58, `9.2 GB`; GPU 86, `9.2 GB`.

### Compact gauges

- `TelemetryGauge` is a dependency-free custom-painted donut gauge.
- The control is **82 pixels high** with 14/52/16-pixel rows and a **52×52** gauge surface; `ServiceCard` gives its gauge grid a height of 82 and a `0,4,0,2` margin.
- Arc center is 26 and radius is 23. The ellipse and value arc use 5-pixel strokes.
- Label, value, and subtitle font sizes are 10, 13, and 9 respectively.
- Values are clamped to 0–100.
- Arc colors are green below 70%, gold from 70% through below 90%, and red at 90% and above.
- The gauge was redrawn at the smaller geometry rather than scaled with a `ViewBox`.

### Draggable telemetry graph

- `TelemetryGraph` uses custom painting with no chart dependency.
- It contains **600 deterministic samples** at two-second intervals and displays a **150-sample** window.
- `GraphSurface` height is **221** pixels, exactly 85% of the previous 260-pixel height.
- The selector provides `all`, `llama`, `openwebui`, and `comfy` modes; all-services is the default. Changing selection resets pan to the latest samples.
- RAM is solid, CPU uses dash pattern `{ 1, 3 }`, and GPU uses `{ 6, 3 }`.
- Service colors are llama blue, OpenWebUI green, and ComfyUI gold.
- The graph includes a shared 0–100% axis, grid, percentage labels, time labels, service legend, and metric-style legend.
- Pointer handlers are attached in the constructor in C#, not through XAML pointer/double-tap attributes: `PointerPressed`, `PointerMoved`, `PointerReleased`, `PointerCanceled`, and `DoubleTapped`.
- Dragging updates `_panOffset`, clamped from 0 through `HistorySampleCount - VisibleSampleCount` (currently 450). Pointer capture is released on release/cancellation.
- Double-click resets `_panOffset` to 0 and returns to the latest samples. `GraphHintText` explains the interaction and indicates when older samples are shown.
- `GraphSurface` has a transparent background for hit testing; `GraphCanvas` has `IsHitTestVisible="False"`.

### Approved visual system

- The page/outer shell is darker; the sidebar, cards, and title bar share the lighter `ConceptPanelBrush`.
- Do not reintroduce a separate body brush behind the cards; that caused double tinting.
- `GlassCard` is a reusable `ContentControl` with a sharp 2-pixel ring shadow and gradient border.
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

`ConceptGlassBorderBrush` now uses `StartPoint="0,0"` and `EndPoint="1,1"` for the requested 45-degree angle. Its stops remain `#60FFFFFF` at 0, `#24FFFFFF` at 0.45, and `#10FFFFFF` at 1. `CardStyle` uses this brush, and the dashboard diagnostic `Border` was also changed to use it so all current cards share the angle.

## File map

- `winui_ui/AIWorkflowCenter.WinUI.csproj` — target framework, deployment mode, and pinned packages.
- `winui_ui/App.xaml` — brushes, 45-degree card border, pill/icon styles, navigation style, and `GlassCard` template.
- `winui_ui/App.xaml.cs` — application lifecycle and main-window creation.
- `winui_ui/MainWindow.xaml` — shell, sidebar, navigation, compact service row, diagnostic card, and graph host.
- `winui_ui/MainWindow.xaml.cs` — acrylic controller, diagnostics, sample values, navigation, and guarded minimum-size enforcement.
- `winui_ui/GlassCard.cs` — reusable rounded EvenOdd shadow-mask generation; preserve the approved implementation.
- `winui_ui/ServiceCard.xaml` and `.xaml.cs` — 200×200 local service-preview card, top-right buttons, and uptime state.
- `winui_ui/TelemetryGauge.xaml` and `.xaml.cs` — compact reusable donut gauge.
- `winui_ui/TelemetryGraph.xaml` and `.xaml.cs` — deterministic selectable sample graph with drag navigation.
- `winui_ui/app.manifest` — Windows compatibility and per-monitor DPI awareness.
- `winui_ui/README.md` — run instructions, current behavior, and Windows visual checks.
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

## Verification status and the earlier build failure

- The current four implementation commits were kept separate so a Windows failure can be bisected without restoring a large batch.
- Narrow checks already run include XML parsing, exact compact-card/button/gauge values, control-order checks, 45-degree brush checks, graph height and code-behind event-wiring checks, graph pan boundaries, minimum-size clamp boundary cases, C# brace checks, and `git diff --check`.
- The Linux sandbox cannot compile or render this WinUI project. Real Windows compilation and visual verification remain necessary. Static validation is not a Windows build.
- Earlier commit `bdf7f76` failed in **MarkupCompilePass1** at `Microsoft.UI.Xaml.Markup.Compiler.interop.targets(594,9)` with generic `MSB3073`. Its root cause was not established.
- Do not repeat the abandoned Wine/Mono/local-compiler investigation or request more compiler JSON. The executable saves detailed JSON only after success, which explains empty failure artifacts.
- The current graph input wiring is in C# rather than XAML event attributes, gauges do not use `ViewBox`, no new compact button style was introduced, and minimum sizing does not use Win32 subclassing/P/Invoke.
- If the current Windows build fails, preserve the commits, report the exact error, and use the four focused commits for bisection. Do not start another diagnostic-environment project.

### Windows checks required for this checkpoint

1. Build and launch with the established command above.
2. Confirm no card text, gauge label, percentage, or GB subtitle is clipped at 200×200.
3. Confirm buttons are top-right and uptime is beneath the title; test play/stop/restart and uptime boundaries.
4. Confirm every current card uses the 45-degree border gradient and the ring shadow has no bottom-right artifact.
5. Drag the graph through older/newer history and double-click to return to latest; confirm the 221-pixel surface and all four selectors.
6. Attempt to resize below 800×600 and confirm the window is clamped back; confirm the cards remain on one row with horizontal scrolling.
7. Click outside the app and confirm Acrylic Thin remains active and transparent.

## Recovery procedure for a new session

1. Read `winui_ui/HANDOFF.md` and `winui_ui/README.md`.
2. Inspect actual state:

   ```bash
   cd /workspace/github__HylkeHuijgen__AI-Workflow-Center
   git status --short --branch
   git log -10 --oneline --decorate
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

4. Treat `c43b64e` only as the last user-confirmed buildable fallback, not as the current desired feature set. The current branch intentionally contains the four focused implementation commits listed above plus documentation updates.
5. Read the files being changed and the nearest equivalent code before editing.
6. Use narrow verification only. Do not run the old full Python suite for a small WinUI change; a previous 65-test run took 991.907 seconds and the user explicitly rejected that wait.
7. Stage explicit paths only. Never use `git add -A` or `git add .`; exclude generated `bin/` and `obj/` content.
8. Push focused changes directly to `vibe/winui3-concept-17d8db`; no PR is wanted.
9. After every push, end the user-facing response with the established pull-and-run command above.

If a new change breaks the build, preserve it in Git and use the focused commits to isolate it. If recovery to the last confirmed buildable application is explicitly needed, restore `c43b64e` application files using a normal restoration/revert commit and reapply work incrementally. Do not use `git reset --hard` as routine recovery, and do not return to older `b4ad43b` or broken `bdf7f76` content.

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
