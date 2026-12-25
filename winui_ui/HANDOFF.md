# AI Workflow Center — WinUI 3 handoff and recovery backup

## Checkpoint

- **Created (UTC):** 2026-12-25T13:33:03.008Z
- **Repository:** `HylkeHuijgen/AI-Workflow-Center`
- **Active branch:** `vibe/winui3-concept-17d8db`
- **Approved visual checkpoint:** `3ea8885ad8a5d5db00b80fa1c274abad552d3cbb` (`Refine glass tints and shadow arc`)
- **Checkpoint state:** HEAD and `origin/vibe/winui3-concept-17d8db` matched; working tree was clean.
- **User approval:** After commit `3ea8885`, the user said, “Alright this looks good.”
- **This handoff:** Documentation only. It does not change the approved visual implementation.
- **Branch base:** `master` at `e3a9a78`. This is a standalone WinUI concept branch, not a stack on the latest PySide6 branch.
- **Pull requests:** None opened. The established delivery pattern is a direct push to the active task branch.

If a session fails, start by reading this file and checking the actual Git state. Do not assume the branch or HEAD has not moved.

## Paths

- **Sandbox repository:** `/workspace/github__HylkeHuijgen__AI-Workflow-Center`
- **User Windows repository:** `C:\DEV\Custom Programs\AI Workflow Center`
- **WinUI project:** `winui_ui/AIWorkflowCenter.WinUI.csproj`
- **Project documentation:** `winui_ui/README.md`
- **This backup:** `winui_ui/HANDOFF.md`

The sandbox is not user-visible. Deliver work through GitHub and report it; do not tell the user to open a sandbox-only path.

## Current state in one paragraph

The repository contains a small, unpackaged WinUI 3/C# concept application with a working native Windows Acrylic Thin backdrop, a custom title bar, a dark glass shell, matched lighter sidebar/card/title-bar glass, reusable glass cards with masked ring shadows and gradient borders, smooth vector pill buttons, placeholder navigation, static service cards, and static telemetry bars. The current appearance built and ran on the user’s Windows machine and was approved at commit `3ea8885`. No Python backend, real service control, live telemetry, tools, settings persistence, or existing application functionality has been ported yet.

## What is working

### Native window and backdrop

- `MainWindow` uses `DesktopAcrylicController` with `DesktopAcrylicKind.Thin`.
- `SystemBackdropConfiguration.IsInputActive` is initialized to `true` and is **not** set to false on deactivation. This fixed the bug where clicking outside the app made it solid.
- `DispatcherQueue.EnsureSystemDispatcherQueue()` is called before attaching the controller.
- The controller is attached with `AddSystemBackdropTarget(this.As<ICompositionSupportsSystemBackdrop>())` and `SetSystemBackdropConfiguration(...)`.
- Controller disposal and event cleanup occur when replacing the backdrop or closing the window.
- The **Use solid fallback / Use Acrylic Thin** button switches between the controller and an explicit solid brush.
- Diagnostics in the dashboard show the Windows version, `DesktopAcrylicController.IsSupported()`, and controller state such as **Active**, **Fallback**, or **HighContrast**.
- Last on-machine diagnostic visible in the approved screenshot: `Windows 10.0.26300.0`, `Acrylic supported: True`, `Acrylic Thin: Active`.
- The custom `TitleBar` uses the same `ConceptPanelBrush` as the sidebar and cards.
- The window starts at 1180×760 and has per-monitor DPI awareness in `app.manifest`.

### Current visual hierarchy

- The page/outer shell is darker.
- The sidebar, cards, and title bar are lighter and use the **same** `ConceptPanelBrush`.
- There is no separate `ConceptBodyBrush` behind the cards. Removing it avoided body-plus-card double tinting.
- `GlassCard` is a reusable `ContentControl`; all five current card/placeholder instances use it.
- Cards have a diagonal gradient border that is dark on the left and bright on the right.
- Cards have a sharp 2 px ring shadow that stays outside the translucent card interior.
- The bottom-right shadow artifact was fixed by increasing the **outer** rounded-rectangle radius by `ShadowOffset` while leaving the inner/card radius unchanged.
- Pill buttons use a vector `Rectangle`, not a template `Border`, with `UseLayoutRounding="False"` for smoother corners.
- Inactive and hovered pills remain transparent; pressed pills fill blue; the active navigation pill remains blue.

### Placeholder UI only

- Dashboard, Services, Tools, and Settings navigation switches between the dashboard and a placeholder page.
- Static cards exist for llama.cpp, OpenWebUI, and ComfyUI.
- CPU/RAM/GPU telemetry bars are static sample values.
- Quick-action buttons are disabled.
- Nothing in the concept starts, stops, adopts, or monitors a real service.

## Exact current design values

These values are in `winui_ui/App.xaml` at the approved checkpoint.

| Resource | Value | Purpose |
|---|---|---|
| `ConceptTextBrush` | `#FFF3F6FB` | Primary text |
| `ConceptMutedBrush` | `#FFB0BAC8` | Secondary text |
| `ConceptAccentBrush` | `#FF1598E6` | Active/pressed blue |
| `ConceptShellBrush` | `#980B0D14` | Darker page/outer shell |
| `ConceptSolidBrush` | `#FF0B0D14` | Explicit solid fallback |
| `ConceptPanelBrush` | `#18FFFFFF` | Shared lighter sidebar/card/title-bar overlay |
| `ConceptBorderBrush` | `#30FFFFFF` | Quiet standard borders |
| `ConceptPillBorderBrush` | `#60FFFFFF` | Resting pill outline |
| `ConceptPillHoverBrush` | `#90FFFFFF` | Hovered pill outline |
| `ConceptShadowBrush` | `#40000000` | Masked card ring shadow |
| `ConceptGlassBorderBrush` | `StartPoint="1,0"`, `EndPoint="0,1"` | Bright right to dark left diagonal |

Gradient stops for `ConceptGlassBorderBrush`:

1. `#60FFFFFF` at offset `0`
2. `#24FFFFFF` at offset `0.45`
3. `#10FFFFFF` at offset `1`

`ConceptBodyBrush` and `ConceptCardBrush` were deliberately removed. Cards reference `ConceptPanelBrush` directly.

## GlassCard shadow implementation

`winui_ui/GlassCard.cs` is important and should not be replaced with a full rectangle shadow.

- `ShadowOffset` is `2`.
- `OnApplyTemplate()` is correctly declared `protected override`.
- `Path` is aliased as `using Path = Microsoft.UI.Xaml.Shapes.Path;` to avoid ambiguity with `System.IO.Path`.
- `ShadowPath` is obtained with `GetTemplateChild("ShadowPath")`.
- Shadow geometry is regenerated when `ShadowPath.SizeChanged` fires.
- `GeometryGroup.FillRule` is `FillRule.EvenOdd`.
- Outer geometry uses `radius + ShadowOffset`.
- Inner geometry uses the card’s `radius`.
- The inner rectangle is offset by `-ShadowOffset` on both axes.
- Rounded figures are generated from `PathFigure`, `LineSegment`, and `ArcSegment`.
- The XAML shadow path uses `Stretch="None"` and `UseLayoutRounding="False"` so the mask coordinates are not rescaled or rounded.

A dependency-free raster comparison was used to choose the outer-radius compensation. The variant with outer radius 16 and inner radius 14 removed the horizontal bottom-right artifact for a card radius of 14 and shadow offset of 2.

## Project and dependency state

`winui_ui/AIWorkflowCenter.WinUI.csproj` currently contains:

- `TargetFramework`: `net10.0-windows10.0.26100.0`
- `TargetPlatformMinVersion`: `10.0.17763.0`
- `OutputType`: `WinExe`
- `UseWinUI`: `true`
- `WindowsPackageType`: `None` (unpackaged)
- `WindowsAppSDKSelfContained`: `false`
- `EnableMsixTooling`: `false`
- `ImplicitUsings`: `enable`
- `Nullable`: `enable`
- Runtime identifiers: `win-x86;win-x64;win-arm64`

Pinned packages:

- `Microsoft.Windows.SDK.BuildTools` version `10.0.26100.7175`
- `Microsoft.WindowsAppSDK` version `1.8.260317003`

There are no third-party UI, charting, MVVM, or shadow packages.

## File map

- `winui_ui/AIWorkflowCenter.WinUI.csproj` — target framework, deployment mode, and pinned packages.
- `winui_ui/App.xaml` — all current brushes, pill template, navigation style, and `GlassCard` template.
- `winui_ui/App.xaml.cs` — application lifecycle and main-window creation.
- `winui_ui/MainWindow.xaml` — title bar, shell, sidebar, navigation, static cards, and telemetry placeholders.
- `winui_ui/MainWindow.xaml.cs` — acrylic controller, solid toggle, diagnostics, and active-navigation styling.
- `winui_ui/GlassCard.cs` — reusable rounded EvenOdd shadow-mask generation.
- `winui_ui/app.manifest` — Windows compatibility and per-monitor DPI awareness.
- `winui_ui/README.md` — current run instructions and visual checks.
- `winui_ui/HANDOFF.md` — this recovery document.

## Build and run on the user’s Windows machine

Prerequisites already installed during this work:

- Microsoft .NET SDK 10 (`10.0.405` was installed)
- Windows App Development CLI / `winapp` (`0.9.0` was installed)

If installation is ever needed again:

```bat
winget install --id Microsoft.DotNet.SDK.10 --exact --source winget
winget install --id Microsoft.WinAppCli --exact --source winget
```

Close and reopen Command Prompt after installation.

From the repository root:

```bat
winapp run .\winui_ui\AIWorkflowCenter.WinUI.csproj --arch x64
```

The established update-and-run command, pasted as one line, is:

```bat
cd /d "C:\DEV\Custom Programs\AI Workflow Center" && git pull --ff-only origin vibe/winui3-concept-17d8db && winapp run .\winui_ui\AIWorkflowCenter.WinUI.csproj --arch x64
```

`winapp run` restores packages, builds, installs the matching Windows App SDK runtime when needed, and launches the app. Follow any Developer Mode prompt.

DevTools is enabled by default and its overlay appears in screenshots; it is not part of the app’s design. For one run without it:

```bat
winapp run .\winui_ui\AIWorkflowCenter.WinUI.csproj --arch x64 --devtools off
```

## Verification already performed

- The project built and ran on the user’s Windows machine after the C# fixes.
- The user confirmed that native transparency/blur worked and later approved the appearance at `3ea8885`.
- Focus loss was explicitly tested and fixed by keeping `IsInputActive` true.
- XML parsing, XAML resource references, event-handler references, code-behind names, card open/close tag balance, C# brace balance, and `git diff --check` were run during iterations.
- The bottom-right shadow geometry was compared using a local dependency-free raster image.

There is no automated WinUI UI test suite yet. The Linux sandbox cannot compile or render this WinUI project, so real Windows builds and visual checks remain necessary.

### Build errors already fixed

- `CS0507`: `OnApplyTemplate()` was changed from `public override` to `protected override`.
- `CS0104`: `Path` was aliased to `Microsoft.UI.Xaml.Shapes.Path` to resolve the `System.IO.Path` conflict.
- The accompanying XAML compiler failure cleared after those fixes and a successful rebuild.

## Known limitations and things not to redo

- No backend/IPC exists.
- No real service startup, adoption, shutdown, process-tree termination, HTTP readiness, or log capture exists.
- No live CPU/RAM/GPU sampling exists.
- No real telemetry graph or gauges exist yet.
- Tools, Settings, and other pages are placeholders.
- Existing Python themes and functionality have not been ported.
- The app background itself is **not** cut out behind cards. The approved solution uses shared shell/panel compositing plus the masked ring shadow. A reusable EvenOdd background mask is possible but is not implemented.
- Do not reintroduce a separate dark body brush behind every card; that caused double tinting.
- Do not replace the masked ring shadow with a full dark rectangle behind a translucent card; that darkens the whole interior.
- When changing the shadow, preserve the outer-radius compensation and `Stretch="None"`.
- Do not set `IsInputActive` to false on focus loss; that caused the solid-window bug.
- Do not return to the old PySide screen-capture blur, `QScreen.grabWindow` pipeline, `SetWindowCompositionAttribute`, or `DwmExtendFrameIntoClientArea` approaches. They caused opacity, performance, or ghosting problems on this machine.
- Acrylic can still legitimately fall back when Windows transparency effects are disabled, Battery Saver or High Contrast is active, hardware is insufficient, or the session is over RDP/a VM. Use the in-app diagnostics before changing XAML.

## Branch relationship and functionality-port warning

The WinUI branch was created from `master` at `e3a9a78`, not from the latest PySide6 work. Therefore, do not assume the newest `qt_ui` files or Python backend changes are present on this branch.

The separate PySide6 branch was `vibe/pyside6-port-e0e28a`, last known at `a98014f` (`v0.8.13a`). Verify its current state before using it as a backend reference.

Before porting functionality, consciously choose and document one approach:

1. **Hybrid:** WinUI shell with the existing Python backend over localhost HTTP or named pipes/IPC. Fastest and lowest-risk feature migration, but keeps Python and adds an IPC boundary.
2. **Full native:** Rewrite the backend and tools in C#/WinUI. More work and regression risk, but removes the launcher’s Python dependency. External AI services keep their own dependencies either way.

## Recommended next steps

1. Preserve commit `3ea8885` as the known-good visual restore point.
2. If more visual work is requested, make one small hill-climb change at a time and compare a fresh screenshot. Spacing and typography were the suggested next visual candidates, but the user has now approved the current look.
3. Get explicit approval before starting functionality porting.
4. For the first functionality slice, connect one real service through a small backend interface, prove start/adopt/stop and live status, then add one custom telemetry graph/gauge.
5. Do not port every page and tool until that vertical slice works.

## Recovery procedure for a new session

1. Read `winui_ui/HANDOFF.md` and `winui_ui/README.md`.
2. Inspect the actual repository state:

   ```bash
   cd /workspace/github__HylkeHuijgen__AI-Workflow-Center
   git status --short --branch
   git log -6 --oneline --decorate
   git rev-parse HEAD
   git ls-remote origin refs/heads/vibe/winui3-concept-17d8db
   ```

3. If the repository needs to be cloned:

   ```bash
   gh repo clone HylkeHuijgen/AI-Workflow-Center /workspace/github__HylkeHuijgen__AI-Workflow-Center -- --depth 1
   cd /workspace/github__HylkeHuijgen__AI-Workflow-Center
   git fetch origin vibe/winui3-concept-17d8db
   git switch --track origin/vibe/winui3-concept-17d8db
   ```

   If the local branch already exists, use `git switch vibe/winui3-concept-17d8db` instead.

4. Confirm the approved visual checkpoint is in history with `git log --oneline --all -- winui_ui`.
5. Inspect `App.xaml`, `MainWindow.xaml.cs`, and `GlassCard.cs` before editing.
6. Use focused checks only. Do not run the old full Python suite for a small WinUI visual change; a previous 65-test run took 991.907 seconds and the user explicitly rejected that wait.
7. Push focused changes directly to `vibe/winui3-concept-17d8db`; no PR is wanted.
8. After every push, give the user the branch pull command and the WinUI run command.

## Command Prompt and merge-recovery notes

- The user works in **cmd**, not PowerShell. Quoted paths are required because the Windows repository path contains spaces.
- Prefer giving one single-line command when practical; multiline pasting previously caused commands to be concatenated accidentally.
- `git pull origin <branch>` does not switch branches. Always switch first and use `git pull --ff-only` to avoid an accidental merge.
- If a pull is accidentally run on the PySide branch and Vim opens with a merge message, press **Esc**, type `:cq`, and press Enter. Then, inside the correct repository, run `git merge --abort` and inspect `git status`.
- Do not use `git reset --hard` as a routine recovery step.
- If Command Prompt reports “not a git repository,” change to `C:\DEV\Custom Programs\AI Workflow Center` first.

## User working preferences

- Use narrow, relevant verification rather than long unrelated test runs.
- Keep changes small and visual iterations easy to compare.
- Push to the established task branch and do not open a PR unless explicitly requested.
- After a push, end the response with the Git pull command and the command to open the app.
- The user is still dialing in look and feel; do not start a large functionality rewrite without explicit approval.

## Reference images

The latest comparison used two conversation attachments named `ExampleApp.png` (the refined reference app) and `MyApp.png` (the WinUI concept). These attachments are not committed to the repository and may not survive a session failure. Ask the user to re-upload them if another visual comparison is needed.
