# AI Workflow Center — WinUI 3 handoff

## Current checkpoint

- **Repository:** `HylkeHuijgen/AI-Workflow-Center`
- **Branch:** `vibe/winui3-concept-17d8db`
- **Code baseline before this documentation commit:** `7a0c5fcd46908769fbde4778a1d340ceeba8b94a`
- This commit changes only `winui_ui/HANDOFF.md`; inspect `HEAD` for the current commit hash.
- **Sandbox:** `/workspace/github__HylkeHuijgen__AI-Workflow-Center`
- **Windows repository:** `C:\DEV\Custom Programs\AI Workflow Center`
- **Project:** `winui_ui/AIWorkflowCenter.WinUI.csproj`
- **Delivery:** direct pushes to `origin/vibe/winui3-concept-17d8db`; no pull request.

Recent code commits:

- `7a0c5fc` — `Add missing-path setup dialog`
- `f5ae36f` — `Merge settings and detect service paths`
- `e8a0837` — `Fit window minimum to cleaned UI content`
- `73d4209` / `aef0e49` — rejected Full-HD sizing; superseded and must not be restored.

The older `b459a41` checkpoint is the last explicitly confirmed free-movement sizing checkpoint. The user has since launched the newer result and commented on its sizing; treat that as launch evidence only, not full configuration/setup verification.

## Latest user feedback — deferred

The user said:

> “it isn't reaching the services cards yet, it is still bigger. But that isn't for you to solve.”

Record this as a **deferred window-sizing/layout issue**. Do not investigate or change sizing unless the user explicitly asks.

No further code request is active after this handoff update. Wait for the user’s next instruction.

## Approved scope and backend boundary

The latest approved code scope was **item 1 only**:

1. Configuration merging.
2. Service-path detection and validation.
3. Missing-path setup.

Service buttons and telemetry remain deterministic local previews. Configuration merging, path detection/validation, setup persistence, and local app actions exist, but there is no Python backend/IPC or real service control.

Do not start theme refinement or real service control without a new explicit request.

## Completed configuration and path foundation

- `SettingsStore.Load()` merges the existing five settings in this order:
  - Built-in defaults
  - `Config/System_config.txt`
  - `Config/User_config.txt`
- Later values win.
- `SettingsStore.Save()` upserts raw values into `User_config.txt`, preserving comments, unknown keys, and unrelated values.
- The tracked system template changed from `theme = dark` to `theme = dark_glass` so merging preserves the existing WinUI default. No theme implementation was changed.
- `ServicePaths.cs` ports the PySide6 candidate order:
  - `%USERPROFILE%` candidates first.
  - Existing C:/D:/E: roots afterward in matching filename groups.
  - Validation requires an existing file with a case-insensitive `.bat` extension.
- A nonempty configured path wins even when invalid, allowing the UI to report it.
- An empty configured path uses the detected fallback through `AppSettings.GetEffectiveServicePath()`.
- `RequiresSetup` is true when any effective path is missing or invalid.
- Detected fallbacks are separate from raw configured paths. Save writes raw paths only, so detection alone does not create user overrides.

## Completed shared path UI and setup

- `ServicePathRow.xaml/.cs` is shared by Settings and setup:
  - Service label
  - Bounded/wrapped path
  - Found/Not found status
  - Browse button
- Browse uses `FileOpenPicker` initialized with the owner window handle, validates the selected `.bat`, updates shared settings, refreshes the row, and saves immediately.
- Status and errors travel through `StatusMessage`.
- `MainWindow.RootGrid_SetupLoaded` runs once after layout when setup is required.
- It shows a standard `ContentDialog` containing `SetupView`; `XamlRoot` is explicitly assigned as required by WinUI 3.
- Continue calls `SetupView.Save()` and cancels closure if saving fails. Otherwise it opens the app even with missing paths.
- Exit, Escape, or closing the dialog closes the app.
- Browsing saves immediately even if the user later exits.
- The prompt returns on the next launch while any effective path remains invalid.
- `SetupView` uses a vertical ScrollViewer capped at 360 pixels for long paths.
- No real service is started, stopped, restarted, or adopted.

## Existing UI and current sizing implementation

- Settings already contained Appearance, quick-action style, service paths, actions, hotkeys, and changelog.
- Instructional prototype/preview/sample-data labels were removed. Keep functional labels, values, status, and action feedback; do not add text whose only purpose is to explain the UI or sample-data provenance.
- Current sizing in `MainWindow.xaml.cs`:
  - Starts with a temporary presenter-only 800×600 minimum.
  - Measures Dashboard, Settings, placeholder content, and the service-card row after loading.
  - Includes sidebar, title bar, padding, and frame.
  - Converts XAML DIPs using `XamlRoot.RasterizationScale`.
  - Caps to the monitor work area and centers the window.
- The user reports that this is still too big and is not reaching the service cards as expected. This is deferred; do not change it without a new request.

## Verification status

Narrow static checks passed for the latest code:

- XAML parsing
- Resource and event-handler resolution
- Configuration precedence
- Raw-only path saving
- Candidate-path and validation wiring
- Setup-dialog wiring
- C# structural checks
- `git diff --check`

The Linux sandbox has no .NET/WinUI runtime and cannot compile or render the project. Static validation is not a Windows build. Configuration/setup behavior has not been explicitly confirmed by the user.

Do not run the old full Python suite for WinUI-only edits. A previous 65-test run took `991.907s` and the user rejected that wait.

This handoff-only change requires documentation diff validation, not application tests.

## Next scope — not approved yet

- A llama.cpp real-service vertical slice was previously recommended as item 2, but has **not** been approved.
- Themes remain deferred: **“no themes for now, it needs more refined.”**
- Resource Guard remains deferred because it involves consent, thresholds, and potentially stopping processes.
- Wait for explicit scope before starting any of these.

## Key files

- `winui_ui/AppSettings.cs` — merged loading, raw/effective paths, and persistence.
- `winui_ui/ServicePaths.cs` — candidate detection and `.bat` validation.
- `winui_ui/ServicePathRow.xaml/.cs` — shared path display, Browse, validation, and saving.
- `winui_ui/SetupView.xaml/.cs` — setup content hosted by a standard ContentDialog.
- `winui_ui/SettingsPage.xaml/.cs` — Settings UI and local actions.
- `winui_ui/MainWindow.xaml.cs` — shell, sizing, and missing-path setup dialog.
- `winui_ui/README.md` — current behavior and Windows verification steps.
- `winui_ui/HANDOFF.md` — this recovery guide.

## Delivery and recovery constraints

- Push only to `origin/vibe/winui3-concept-17d8db`; no PR.
- Never push WinUI work to `vibe/pyside6-port-e0e28a`.
- PySide6 reference: `origin/vibe/pyside6-port-e0e28a`, last known at `a98014f`; read it with `git show` and verify its current state before relying on it.
- Stage explicit paths only; never `git add -A` or `git add .`. Exclude `bin/` and `obj/`.
- No force-push or routine `git reset --hard`.
- The sandbox is not user-visible; deliver through GitHub.
- The user works in **cmd**, not PowerShell. Quote the Windows path because it contains spaces.
- Prefer one single-line command; multiline pasting previously caused accidental command concatenation.
- After every push, end the user-facing response with the pull-and-run command below.

For a new session:

```bash
cd /workspace/github__HylkeHuijgen__AI-Workflow-Center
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
- Wine/Mono/local XAML compiler investigations or restoring old broken batches.

## Windows pull and run

Prerequisites previously installed: .NET SDK `10.0.405` and WinApp CLI `0.9.0`.

```bat
cd /d "C:\DEV\Custom Programs\AI Workflow Center" && git pull --ff-only origin vibe/winui3-concept-17d8db && winapp run .\winui_ui\AIWorkflowCenter.WinUI.csproj --arch x64 --devtools off
```
