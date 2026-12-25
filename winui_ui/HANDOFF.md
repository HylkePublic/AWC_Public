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

- `f60db9f` — `Add Tools pages: Data Viewer, Image Extractor, Diagnostics` (tools overview + submenu, Data Viewer with native PNG metadata parser, Image Extractor Python bridge `tools/extract_exr.py`, Diagnostics page, shared ZoomOverlay hosted in MainWindow, RunPowerShellAsync deadlock fix, diagnostics settings-key fix, notice banner overlay, GlassCard shadow LayoutUpdated fix)
- `bae0961` — `Update compressed WinUI handoff`
- `7a0c5fc` — `Add missing-path setup dialog`
- `f5ae36f` — `Merge settings and detect service paths`
- `e8a0837` — `Fit window minimum to cleaned UI content`
- `73d4209` / `aef0e49` — rejected Full-HD sizing; superseded and must not be restored.

## Active work — batch 2 (committed on top of `f60db9f`, see HEAD) and the scrollbar investigation

Batch 2 (user-requested, build clean 0/0):

1. **MetadataReader.cs full chain resolution** — generic `ResolveValue`/`ResolveNodeOutput` link resolver for ComfyUI prompt JSON: follows `[nodeId, outputIndex]` links through chained custom nodes (CLIPTextEncode → Text Concatenate → Text String), output 0 candidates `text/prompt/string/value/seed/text_a`, output N → `text_<letter>`, Concatenate-class nodes join `text_*` inputs with `delimiter`, depth limit 10. KSampler seed/steps/cfg/prompts, EmptyLatentImage, CheckpointLoader, LoraLoader all resolve through it; added WASPowerLoraLoader (`lora_N`/`lora_N_enabled`/`lora_N_weight`). Verified against the user's real PNG (`C:\DEV\CorridorKey 2.0\Test\Test images 3\Render 1\Output_00036_.png`) via a console harness: seed, full positive/negative prompts and the WAS lora all parse correctly. Harness: copy `MetadataReader.cs` into a temp console project (pure BCL, no WinUI deps) and call `Summarize(path)`.
2. **Tool pages in GlassCards** — DataViewerPage/ExtractorPage/DiagnosticsPage rewritten: controls card + separate outputs card (`CardStyle`), inner border chrome removed, Diagnostics results in a ScrollViewer MaxHeight 420.
3. **Feed terminal inset + color coding** — `App.xaml` added `FeedBackgroundBrush` (#99000000); `LogFeedView.xaml` root is now a Border (FeedBackgroundBrush, CornerRadius 8, Padding 8,6) around the ScrollViewer — a terminal inset INSIDE the glass card, card itself unchanged (user clarified this is what they meant). `LogTail.cs` gained `LogSeverity` (Neutral/Error/Warning/Success) + `Classify()` (error regex > warning `warning|warn|caution|deprecated` > success `success|successfully|completed|finished|ready|\bdone\b`); `Poll()` returns `(Text, Severity)`; `LogFeedView.AppendLine(text, severity)` maps to TelemetryErrorBrush/TelemetryWarningBrush/TelemetryGoodBrush/ConceptTextBrush. ActivityFeed + ServicesPage call sites updated.
4. **Tool outcome banners** — DataViewerPage.AddMedia → Success "Loaded <file>." (throttled); ExtractorPage script-missing/py-failure → Error (force), NOFILES → Info (force), completion → Success "Extracted N image(s)." (force); DiagnosticsPage run end → Error/Info/Success by fails/warns (force).
5. **Banner always-reserved slot** (user chose this over an expanding slot) — shared `PageNoticeBanner` in MainWindow.xaml inside `<Grid Height="32" Margin="0,-16,0,-16">` directly after TitleBlock in PageContent; per-page overlays (DashboardNoticeBanner, ServicesNoticeBanner) removed. Negative margins absorb the StackPanel spacing so the slot hugs title and content with 2px gaps. NoticeBanner slimmed (Padding 12,5, FontSize 12/14, height fallback 36).
6. **Startup error suppression** — ServicesPage.PollTail only banners tail errors when the service status is `running` (new `SourceKey()` label→key helper); ServiceController gained `FailStart(key)` (SetStatus error + forced Error banner "failed to start — check Active_logs/<log>") replacing all 5 `SetStatus(key, "error")` sites in StartServiceCoreAsync.
7. **Zoom overlay** (user-confirmed working) — shared `PageZoomOverlay` in MainWindow row 1/col 1 (covers content incl. page title, excl. sidebar/title bar), `ZoomOverlay.Instance` static accessor, click closes (was: click cycled), scroll/arrows cycle, per-page overlay elements removed from DataViewerPage/ExtractorPage.

### Scrollbar investigation — measured facts (UIA ScrollPattern + BoundingRectangle)

- User reports persistent scrollbars after the banner slot was added. User states they do NOT resize the window.
- Window rects measured across launches: 1168×1007 → 1168×989 → 1168×985 → 1168×985. **The handoff (below) documents that `MainWindow.xaml.cs` computes the window size at launch** (measures content, caps to work area, centers) — so the varying launch heights are the app's own sizing code output, not user resizing. Open question: why the computed size shrinks below the content minimum across launches (measurement timing vs layout settle? save/restore interaction with forced taskkill?).
- At window 985 (dashboard): PageHostScroll viewport 944px, `viewV = 98.13%` → content ≈ 962px, overflow ≈ 18px. At window 1007 (services): viewV 98.17%, overflow ≈ 18px.
- Measured dashboard components at window 989: padding 28, title 43, slot region ~36-40, cards row 250 (driven by LaunchTileColumn's three tiles), preview card ~304, activity card ~234, padding 28.
- Things tried that did NOT change the overflow: page MinHeight reductions (746→700 — content desire exceeds them, so they don't bind), card MinHeight reductions (262→234), feed MaxHeight caps (activity 180, service 120-140), moving ShadowPath into a Canvas in the GlassCard template (byte-identical metrics — shadow path never contributed to measure). Some of these changes are still in the working tree and may be reverted or kept once the real driver is found.
- Current working-tree sizing values: slot Grid Height=32 Margin="0,-16,0,-16"; DashboardPage MinHeight=700; ServicesPage root+inner MinHeight=700; PreviewCard MinHeight=234; telemetry graph card MinHeight=234; activity feed MaxHeight=180; service log feed MaxHeight=120; Settings changelog ScrollViewer MaxHeight=266; LogFeedView Border Padding 8,6.
- UIA measurement scripts (Git Bash /tmp or %TEMP%\xc_iso): `measure2.ps1` (window rect + scrollable panes with viewV%), `measure3.ps1` (element rects). ScrollPattern GetCurrentPattern throws on unsupported elements — wrap in try/catch. File picker automation is flaky (picker closes on focus changes) — user tests UI manually.

## Next tasks (explicit, in priority order)

1. **Find the real driver of the ~18px overflow.** The app computes window size at launch in `MainWindow.xaml.cs` (measurement + `UpdatePageHeights()` page-height locking) — read that code first. Determine why the computed launch size (985-1007) ends up below the content minimum (~994), and why it varies between launches. Check measurement timing (measuring before layout settles), the work-area cap, and any saved-window-size restore interacting with forced `taskkill`.
2. **Then fix the scrollbar properly** — likely in the sizing code, not in XAML minimums (all XAML minimum edits so far were no-ops because content desire exceeds them). User wants: no scrollbars at launch size, banner slot with 2px margins top/bottom (already implemented), pixels may come off the preview card / telemetry graph card.
3. Decide whether to keep or revert the exploratory sizing changes listed above (feed caps, card MinHeight cuts, Canvas template change) once the real driver is known — the Canvas change is harmless but unproven; the feed caps bound log-length growth and are probably worth keeping.
4. Update `winui_ui/README.md` for the tools pages (still pending from batch 1).
5. Deferred (do not touch without explicit request): window minimum-size refinement beyond the scrollbar fix, theme refinement beyond Dark Glass darkening, Resource Guard, real service hotkeys (F1-F6), Python backend/IPC.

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
