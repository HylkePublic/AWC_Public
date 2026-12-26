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

- `455be9a` — batch 2: MetadataReader full ComfyUI link-chain resolution, tool pages in GlassCards, LogFeedView terminal inset + LogSeverity color coding, tool outcome banners, always-reserved banner slot, startup error suppression (details in git log)
- `f60db9f` — `Add Tools pages: Data Viewer, Image Extractor, Diagnostics` (tools overview + submenu, Data Viewer with native PNG metadata parser, Image Extractor Python bridge `tools/extract_exr.py`, Diagnostics page, shared ZoomOverlay hosted in MainWindow, RunPowerShellAsync deadlock fix, diagnostics settings-key fix, notice banner overlay, GlassCard shadow LayoutUpdated fix)
- `bae0961` — `Update compressed WinUI handoff`
- `7a0c5fc` — `Add missing-path setup dialog`
- `f5ae36f` — `Merge settings and detect service paths`
- `e8a0837` — `Fit window minimum to cleaned UI content`
- `73d4209` / `aef0e49` — rejected Full-HD sizing; superseded and must not be restored.

## Latest batch (v0.10.0b top bar fixes — branch `vibe/winui3-topbar-layout`)

1. **Hover hit-testing fix** (`App.xaml`): the three top-bar style templates (`TopNavTabStyle`, `CaptionButtonStyle`, `BellButtonStyle`) had root grids with NO Background — WinUI only hit-tests pixels painted by a brush, so hover/click only registered on the exact text/glyph pixels. Fix: `Background="Transparent"` on each `TabRoot` grid (transparent brushes hit-test but paint nothing; the seamless notch is unaffected).
2. **Close button red hover** (`App.xaml` `CaptionButtonStyle`): the PointerOver state hardcoded `TabText.Foreground` to the accent brush while the HoverLine already bound the button's Tag. Fix: PointerOver foreground now binds `{Binding Tag, RelativeSource={RelativeSource TemplatedParent}}` — close (Tag=TelemetryErrorBrush) hovers red, min/max (Tag=ConceptAccentBrush) hover blue. TopNavTabStyle/BellButtonStyle keep their hardcoded accent hover.
3. **Bell flyout redesign** (`MainWindow.xaml.cs`, `App.xaml`): content is now a glass-card stack — outer Border (shell-derived fill at alpha 235, refreshed on every open via `ApplyBellFlyoutTheme()` so theme switches apply; `ConceptGlassBorderBrush` gradient border; CornerRadius 8; Margin `0,8,10,0`) around an inner Border (`ConceptPanelBrush` overlay, CornerRadius 7, Padding 14) — same layer stack as in-app cards minus the acrylic. Anchored with `ShowAt(CloseButton, BottomEdgeAlignedRight)` so the card's right edge aligns with the window's right edge minus the margin. **The default FlyoutPresenter paints its own solid gray background + padding frame around the content** (pixel-measured ~23px top / ~30px right strips) — removed via new `BellFlyoutPresenterStyle` in App.xaml (Background Transparent, Padding 0, BorderThickness 0) assigned to `_bellFlyout.FlyoutPresenterStyle`. Message rows now mirror the notice banner: severity FontIcon glyph (Error `\uE7BA` #FFFF6B6B, Info `\uE82F` #FF8CC8FF, Success `\uE73E` #FF42D392) + muted timestamp run + severity-colored message run.
4. **Stacked title** (`MainWindow.xaml`): the bar's left block is now a vertical StackPanel — "AI Workflow Center" (15px SemiBold) with `VersionText` (10px muted) underneath, both vertically centered in the 48px bar. Side effect: the tab strip shifts left (narrower Auto column); `UpdateBarPanel` follows automatically.
5. **Background opacity** (`ThemeCatalog.cs` + `App.xaml` default): Dark Glass shell alpha 0x98 → 0xBA (~33% less transparent: transparency 40% → 27%). The notch stays an exact page match because bar and page share the same shell brush. Verified pixel-wise: notch column continuous, separator line absent under the active tab.
6. **Verified**: clean build 0/0; flyout captured via UIA invoke + CopyFromScreen (UIA invoke opens flyouts fine; they only light-dismiss on focus change) — card floats with page visible in the gaps, no presenter frame. Hover hit-test and close-red hover need the user's real mouse (synthetic input does not deliver to WinUI).

## Latest batch (v0.10.0a top menu bar layout — branch `vibe/winui3-topbar-layout`)

1. **Branch**: `vibe/winui3-topbar-layout` forked from `3bd3b1c` (v0.9.12a backfill). Old branch `vibe/winui3-concept-17d8db` remains the stable v0.9.x line. Version bumped to **v0.10.0a (beta)** with changelog entry (large-feature jump 9→10 per user scheme).
2. **Shell redesign** (`MainWindow.xaml/.cs`, `App.xaml`): 220px sidebar REMOVED; RootGrid is now single-column, rows Auto (bar) / * (content). Thick 48px **TopMenuBar merged into the window title bar** via `SetTitleBar(TopMenuBar)` — app name + `VersionText` left, tab strip (Dashboard/Services/Tools ▾/Settings) center-left, custom caption buttons + notification bell right. `AppTitleBar` TitleBar control and `NavButtonStyle` deleted; new `TopNavTabStyle` in App.xaml (custom template: hover = accent text + accent 2px underline via VSM PointerOver on `TabText`/`HoverLine`; active = accent text only, transparent bg/border).
3. **Seamless dark notch (active tab = exact page background)**: RootGrid.Background (shell brush #98040407, 60% alpha) paints behind the WHOLE window including the bar — never fill the active tab with it (double-darkens). Instead the bar's lighter tone comes from two panel Borders (`BarPanelLeft`/`BarPanelRight`, ConceptPanelBrush #08FFFFFF + 1px bottom ConceptBorderBrush) inside a `BarBackground` grid, sized at runtime around the active tab by `UpdateBarPanel()` (TransformToVisual bounds; called from SetActiveNavButton, TopMenuBar.SizeChanged, and queued after RootGrid_Loaded). The notch keeps only the page's layer stack → pixel-verified exact match (notch (2,2,4) == page (2,2,4)) and no separator line under it (panels carry the bottom border, notch has none). Bar content lives in `BarInner` (holds the padding).
4. **Tools dropdown**: `MenuFlyout` built in CODE-BEHIND (`_toolsFlyout` + MenuFlyoutItems in constructor) — **a MenuFlyout declared in Window.Resources crashes the pass-1 XamlCompiler silently (exit 1, zero diagnostics)**; bisect by running tools/net472/XamlCompiler.exe directly on modified input.json subsets. `ShowAt` defaults to TOP placement — always pass `new FlyoutShowOptions { Placement = FlyoutPlacementMode.Bottom }`. Opens on hover after a 250ms `DispatcherTimer` hover-intent delay (`ToolsTab_PointerEntered/Exited`, `_hoveringTools`); click on the tab only navigates to the Tools page; light-dismiss closes.
5. **Custom caption buttons + notification bell**: system caption buttons are hidden via `AppWindow.TitleBar.PreferredHeightOption = TitleBarHeightOption.Collapsed` — set after EVERY `ExtendsContentIntoTitleBar = true` (constructor AND RootGrid_Loaded, because `SetPresenter` resets title-bar options). Collapsed keeps the native frame, rounded corners, shadow and resize grips (window style untouched, verified 0x14CF0000 with all WS_* bits set) while removing the system-drawn buttons; `RightInset` becomes 0 so `BarInner` uses fixed `Padding="16,0,192,0"` to reserve the caption group width. Replaced by a right-aligned StackPanel in TopMenuBar: BellButton (34×34 round, `BellButtonStyle`, glyph `\uEA8F` — **`\uE7E7` is a speech bubble, NOT a bell**), MinimizeButton (`\uE921`), MaximizeButton (`\uE922`, syncs to `\uE923` restore via `UpdateMaximizeGlyph` on AppWindow.Changed), CloseButton (`\uE8BB`), all 48×48 `CaptionButtonStyle` (explicit Width/Height setters) whose hover = accent text + 2px underline driven by the button's Tag brush (accent for min/max, TelemetryErrorBrush red for close). Handlers: `presenter.Minimize()`, `ToggleMaximize()` (Maximize/Restore by presenter.State), `Close()`; Alt+F4 safety net in `RootGrid_KeyDown`. Bell opens `_bellFlyout` (built in code-behind, Bottom placement) listing `NoticeHub.History` (cap 50, newest first, only throttle-passing notices) via `RebuildBellList` on Opened. Position tracking in `OnAppWindowChanged` skips the maximized state so closing maximized does not persist maximized coordinates. **Failed approaches, do not retry**: (a) clearing WS_SYSMENU|WS_MINIMIZEBOX|WS_MAXIMIZEBOX via SetWindowLong — WinUI draws caption buttons from its own title-bar config, ignoring WS_* bits; the system buttons stayed AND DWM carved a 32px non-client strip that squashed the custom layout (UIA: custom buttons 48x30, tabs 33 tall); (b) `OverlappedPresenter.IsMaximizable=false` only grays out buttons and is ignored entirely with ExtendsContentIntoTitleBar=true; (c) UIA BoundingRectangle heights for elements in the collapsed title bar are unreliable (reported 48x30/33-tall while pixels show glyphs correctly centered at y≈24 in the 48px bar) — trust screenshots, not UIA rects, for this bar.
6. **Build/launch gotcha**: plain `dotnet build` (no `-r`) outputs to `bin\x64\Debug\net10.0-windows10.0.26100.0\` while `winapp run` maintains the `win-x64` subfolder — launching the win-x64 exe directly after a plain build runs STALE code. Launch via `winapp run`. Window auto-sizes ~1016×937 now (sidebar gone, 48px bar vs old ~32px title bar).
7. **Comparison launcher** (outside repo, never pushed): `C:\DEV\Custom Programs\AWC-version-compare\Compare versions.bat` + Desktop shortcut "AWC version compare" — launches v0.2.0 backup (first Python), v0.8.13a Tkinter (last old Python), PySide6 qt_ui, and the WinUI exe; snapshot of `origin/vibe/pyside6-port-e0e28a` extracted via `git archive` with current Config copied in. It taskkills running WinUI instances first.

## Latest batch (window position persistence + launcher shortcut + clean activity log) — see HEAD

1. **Window position persistence** (`AppSettings.cs`, `MainWindow.xaml.cs`): `window_x`/`window_y` keys in `Config/User_config.txt` (int.MinValue sentinel = unset, `HasWindowPosition`). Position tracked via `AppWindow.Changed` (DidPositionChange) into `_lastWindowX/Y`, saved in `Window_Closed` (graceful closes only — taskkill/crash does not save), restored in `RootGrid_Loaded` instead of centering, clamped so ≥200px width and the top 60px (title bar) stay inside the nearest display's work area (`DisplayArea.GetFromPoint(saved, Nearest)`). Window SIZE still auto-measures at launch. Verified E2E with two move→Exit→relaunch cycles (120,80 and 500,300 restored exactly). Note: config also has stale `window_width`/`window_height` keys written by the PySide6 app (shared config file) — WinUI ignores them.
2. **Desktop launcher** (user decision: script, NOT direct exe, NOT git pull — must work on any checked-out branch): `Launch AI Workflow Center.bat` in repo root — `cd /d "%~dp0"` + `winapp run .\winui_ui\AIWorkflowCenter.WinUI.csproj --arch x64 --devtools off` + pause-on-error. Desktop shortcut `C:\Users\USER\Desktop\AI Workflow Center.lnk` → the bat, WindowStyle=7 (minimized console), icon from the built exe. No git commands anywhere in the launcher. Verified by Invoke-Item on the .lnk. Direct exe launch also works standalone (tested) if ever wanted. Caveat: launcher rebuilds first, so it fails with MSB3026 file-lock while an app instance is already running.
3. **Clean activity log on startup** (`ActivityLog.cs`, `AppSettings.cs`, `MainWindow.xaml.cs`): ported the Qt `archive_active_logs` idea for the launcher activity log only — `ActivityLog.Configure` now takes a backup directory and calls `ArchivePreviousSessionLog` at STARTUP (not exit, so it works after kills/crashes too): moves `Logs/Active_logs/launcher-activity.log` → `Logs/Backup_logs/launcher-activity_NNNN.log` (incremental, Qt-style naming). Never throws (a failed archive must not disable logging). Service logs are NOT archived (running services can hold them open). New `SettingsStore.BackupLogsDirectory` property. Result: dashboard activity feed prefills from an empty file every session. Verified: old log archived as `launcher-activity_0001.log`, new session feed shows only its own startup lines.
4. **Changelog backfill + renumbering** (`AppVersion.cs`): all 14 commits since the v0.9.0a entry (ecf39c8..9c28c4c) received retroactive changelog entries and version numbers per the scheme v<release>.<largeFeature>.<smallerChanges><bugfixLetter> (confirmed against the Python launcher's WINDOW_TITLE format — the user's "v0.9.4.7a" example was a slip; real format is three parts + letter, e.g. v0.8.13a). The previously published **v0.9.1a (GPU clock lock) was renumbered to v0.9.7a** and the Settings fix after it became **v0.9.7b** (letter = bug-fix build). Mapping (oldest→newest): v0.9.1a tools suite (ecf39c8+f60db9f), v0.9.2a tools polish (455be9a), v0.9.3a Chatterbox (b13b7bb), v0.9.4a Voice Cloning+drop zones (78aa1a3), v0.9.5a card states+samples (cdc07fb), v0.9.6a Voice Isolator (14a8aa2), v0.9.7a GPU lock (7af525e), v0.9.7b Settings fix (9176b05), v0.9.8a slim layout (1a11099), v0.9.9a UI polish (f0c5621), v0.9.10a Data Viewer recents+Extractor restructure (b8bcb60), v0.9.11a window position (13cf414), v0.9.12a launcher+clean log (9c28c4c). **Current version: v0.9.12a (beta)**. The theme-darkening rounds are covered by the existing v0.9.0a entry (they landed in cbdfdff).

## Latest batch (Data Viewer recents + Extractor restructure + voice output reset) — committed as `b8bcb60`

1. **Data Viewer "Recent images" card** (`DataViewerPage.xaml/.cs`): third GlassCard under the output card — title "Recent images", horizontal ScrollViewer + `RecentPanel` (StackPanel Orientation=Horizontal Spacing=8 Margin="10,0,0,0"), `RecentEmptyText` empty state. Code: `MaxRecent=10`, `_recentPaths`, persisted to `%LOCALAPPDATA%\AIWorkflowCenter\data_viewer_recent.txt` (one path per line); `Initialize` → `LoadRecent()`; `ShowMedia` ends with `AddRecent(path)` (move-to-front, trim to 10, save, refresh). `RefreshRecentUI` builds 96×96 thumbnails (BitmapImage DecodePixelWidth 200); Tapped → `ShowMedia(path)` if the file still exists, else remove + save + refresh. `PreviewBorder_Tapped` now zooms the **recent list** (`_recentPaths.Where(File.Exists)`, start index = `IndexOf(FileLabel.Text)`) so scroll/arrows cycle the last 10. Verified: seeded the file with 9 extracted PNGs, restarted app, thumbnails render from disk.
2. **Image Extractor restructured into 3 cards** (`ExtractorPage.xaml` rewritten, `.xaml.cs` rewritten): root is now a `Grid` (RowSpacing 12, MinHeight 560) with rows Auto/Auto/* — row 0 main card (title, description, folder row, 150×150 drop square) PLUS new `ProgressPanel` (Collapsed until a run starts; `ExtractProgress` ProgressBar Height 6 + `ProgressText`); row 1 new "Extraction feed" card hosting a shared **`LogFeedView`** (`FeedView`, MinHeight 48, MaxHeight 160, Margin="10,0,0,0") — replaces the old plain `OutputText` TextBlock, so the feed gets the terminal background, LogSeverity color coding, auto-scroll and double-click-copy like every other feed; row 2 new "Extracted images" card (MinHeight 200) whose inner `*` row lets it **expand to the bottom of the window** — `GridEmptyText` placeholder, `GridLabel` hint ("Click a thumbnail to zoom", right-aligned), `GridBorder` > `GridScroll` ScrollViewer > `PreviewGrid` VariableSizedWrapGrid.
   - **Height locking**: `MainWindow.xaml.cs` `UpdatePageHeights()` now also locks `ExtractorPageView.Height` (same viewport-reserved formula as Dashboard/Services); `MeasurePage` resets `ExtractorPageView.Height = double.NaN`; `ShowPage` calls `UpdatePageHeights()` for `isExtractor` too. Any NEW height-locked page must be added in all three places.
   - **Streaming**: `HandleLine` "OK " branch calls `AddPreviewImage(path)` per file (dedupe via `_previewPaths`, 150×150 UniformToFill thumbnails, Tapped → ZoomOverlay over `_previewPaths`, auto-scroll via nested `DispatcherQueue.TryEnqueue` + `GridScroll.ChangeView`); "PROGRESS i/total name" parses into the progress bar + text; "DONE" → `FinalizeExtraction()` (fallback `LoadPreviewGrid()` scan only when streaming produced nothing, then progress=100, ActivityLog, NoticeHub success/info). `LoadPreviewGrid` is now population-only (no notices).
   - **BUG FOUND + FIXED during testing**: the Python script prints `OK <name>.exr` (source name) but writes `<stem>.png` — the streaming path must combine `_batchDir` with `Path.GetFileNameWithoutExtension(name) + ".png"`, not the raw name.
   - **Verified E2E on the user's real folder** (`C:\DEV\CorridorKey 2.0\Test\Test images 3\Render 1`, 9 EXRs): green "Extracted 9 image(s)." banner, full progress bar + "Done — 9 image(s)", green [OK] feed lines auto-scrolled, 9 thumbnails, no page scrollbar. Test EXRs can be generated with `py` + OpenEXR (script in session /tmp, may be gone).
3. **Voice tools output reset** (`VoiceCloningPage.xaml.cs` CloneButton_Click ~line 120, `VoiceIsolatorPage.xaml.cs` CleanButton_Click ~line 103): `OutputText.Text = string.Empty;` added right after `_busy = true; <Button>.IsEnabled = false;` so the flavor/output text no longer accumulates across runs. Not functionally re-tested (needs a live Chatterbox server + reference clip).
4. **Test-state note**: `%LOCALAPPDATA%\AIWorkflowCenter\data_viewer_recent.txt` currently contains 9 paths into `IMG_outputs/5/` (seeded during verification) — harmless demo data; delete the file to start the recents list empty. `IMG_outputs/` batches 1–5 exist from testing (gitignored user content, never commit).

## Latest batch (Chatterbox service + scrollbar root-cause fix) — committed on top of `455be9a`, see HEAD

1. **Scrollbar root cause FOUND and FIXED** — `UpdatePageHeights()` in `MainWindow.xaml.cs` computed `reserved` = padding + TitleBlock height + ONE PageContent.Spacing, never accounting for the banner slot, locking every page ~18px too tall → permanent scrollbar. Fixed: reserved now includes `BannerSlot.ActualHeight + BannerSlot.Margin.Top/Bottom + PageContent.Spacing` (`x:Name="BannerSlot"` added to the slot Grid in MainWindow.xaml). Verified via UIA: PageHostScroll gone (viewV=100%) on Dashboard and Services.
2. **Padding tightened** (user request): PageContent Padding 28→14; BannerSlot Margin -16→-12 (6px gaps); PreviewCard + telemetry graph card MinHeight 234→220. Launched clean, no scrollbars.
3. **Feed height caps REMOVED** (user complaint: feeds no longer scaled with parent cards) — ActivityFeed.xaml and ServicesPage.xaml LogFeedView MaxHeight caps deleted. Do not re-add caps.
4. **Double-click to copy a feed line** — LogFeedView.xaml TextBlock `DoubleTapped="FeedLine_DoubleTapped"`; handler in LogFeedView.xaml.cs copies `LogLine.Text` via `DataPackage`/`Clipboard` (usings: `Microsoft.UI.Xaml.Input`, `Windows.ApplicationModel.DataTransfer`).
5. **Chatterbox TTS service added** (4th service, port 8880, bat `C:\DEV\AI_Generation\Chatterbox server.bat`, log `chatterbox.log`, settings key `chatterbox_bat`, brush `ServiceChatterboxBrush` #FFC77DFF):
   - `ServiceController.cs`: spec in `Specs` (process markers `chatterbox_server`/`chatterbox-tts-server`/`Chatterbox server.bat`/`8880`, readiness `http://127.0.0.1:8880/`, 180s timeout); `LaunchAllAsync` starts it; GPU sampling `spec.Key is "comfy" or "chatterbox"` (2 places); new `RestartAllAsync()` (guards IsBusy, targets running/starting services, ConfirmDestructive, then StopServicesAsync(confirm:false) + LaunchAllAsync).
   - `ServiceCard.xaml/.cs`: shrunk to Width 208 / Height 228 / Padding 12, buttons 28px, GaugeGrid Height 88; `EnsureGauges(serviceKey is "comfy" or "chatterbox")` (GPU gauge).
   - `TelemetryGauge.xaml/.cs`: shrunk (Height 88, dial 56×56, Center 28, Radius 24) so 4 cards fit side by side.
   - `TelemetryGraph.xaml/.cs`: Chatterbox ComboBoxItem + series + GPU series condition.
   - `MainWindow.xaml(.cs)` + `ServicesPage.xaml(.cs)`: `ChatterboxCard` added to both ServiceCardRows + Initialize calls; ServicesPage LogSources/SourceKey include Chatterbox.
   - `AppSettings.cs` (ChatterboxBat/DetectedChatterboxBat, RequiresSetup, GetEffectiveServicePath, SetServicePath, Load/Save), `ServicePaths.cs` (DetectedServicePaths.ChatterboxBat, DetectAll 4th FirstExisting, ChatterboxCandidates), `SettingsPage.xaml(.cs)` + `SetupView.xaml(.cs)` (ChatterboxPathRow ServiceName="Chatterbox" PathKey="chatterbox_bat" + InitializePathRow calls). `Config/User_config.txt` has `chatterbox_bat = C:/DEV/AI_Generation/Chatterbox server.bat`.
   - `LaunchTileColumn.xaml` REWRITTEN: Grid Width=164, 2×2 of 78px tiles — LlmTile(0,0), ComfyTile(0,1), EverythingTile(1,0), RestartAllTile(1,1, Collapsed unless all four running). `.xaml.cs`: `_allActive` now includes chatterbox; RestartAllTile styled with TelemetryWarningBrush, glyph `\uE72C`, label "Restart all", Click → `_controller.RestartAllAsync()`. LLM stack tile does NOT include chatterbox (user decision); Launch-everything DOES.
6. **Build gotcha hit this batch**: the batch Python script was not idempotent and inserted `ChatterboxCard` THREE times into ServicesPage.xaml → duplicate x:Name → XamlCompiler.exe silent crash (exit 1, zero diagnostics, pass 1 completes, crash in pass 2). Fixed by dedup. If XamlCompiler exits 1 with no errors in output.json MSBuildLogEntries, grep the changed XAML files for duplicate x:Name / repeated insertions first.
7. **Drop zones + Voice Cloning tool** (next commit, see HEAD):
   - DataViewerPage + ExtractorPage controls cards restructured to 2 columns; right column is a 150×150 drop square: `Rectangle` with `StrokeDashArray="4,3"` `RadiusX/Y="14"` + FontIcon (Data Viewer `\uE8B9` picture "Drop images here"; Extractor `\uE8B7` folder "Drop a folder here"). DragEnter/Leave highlight the stroke with ConceptAccentBrush. Extractor page ROOT gained AllowDrop/DragOver/Drop — dropping a folder sets it, dropping a file uses its directory (`SetFolder` helper).
   - NEW `VoiceCloningPage.xaml/.cs` (Tools submenu tag `VoiceCloning`, mic glyph `\uE720`): drop reference clip → name → Clone button converts via `ffmpeg -y -i <in> -ar 24000 -ac 1 <out>` to `Voice_outputs/<name>.wav` (RootDirectory\Voice_outputs); optional test line POSTs JSON `{input, voice, exaggeration, cfg_weight}` to `http://127.0.0.1:8880/v1/audio/speech`, saves `<name>_sample.wav` and plays it in a MediaPlayerElement. Sliders: Mood/exaggeration 0–2, Style/cfg_weight 0–1 (both default 0.5). Reusing an existing voice name without a new clip skips conversion (test-only flow).
   - `C:\llama\chatterbox_server.py` EDITED (outside repo): SpeechRequest gained `exaggeration: float = 0.5` + `cfg_weight: float = 0.5`, passed to `model.generate`. **The Chatterbox service must be restarted for the sliders to take effect.**
   - ToolsPage.xaml converted from horizontal StackPanel to a 2×2 Grid (4 cards à 250px) so the launch-measured window width does not grow; 4th card = Voice Cloning.
   - **Runtime crash gotcha**: Slider `ValueChanged` fires during InitializeComponent before later-named fields exist → XamlParseException "Failed to assign to property RangeBase.Value" at startup (exit 0xC000027B). Fix: null-guard the handler. Diagnose with `winapp run ... --debug-output` (prints the XamlParseException with file/line).
8. **Tools card hover/click + square service cards + sample folder + player height** (next commit, see HEAD):
   - `GlassCard.cs` gained a `HoverBorderBrush` dependency property; constructor hooks PointerEntered/Exited — enter swaps BorderBrush to the hover brush, exit restores the per-card gradient via EnsureBorderBrush. ToolsPage.xaml sets `HoverBorderBrush="{StaticResource ConceptAccentBrush}"` on all 4 overview cards (icons use the same accent).
   - ToolsPage.xaml.cs `ToolCard_Tapped` is now async: flashes `card.Background` to ConceptAccentBrush for 200 ms, restores, THEN invokes ToolSelected (navigation) so the flash is visible.
   - ServiceCard.xaml Height 228→208 (now truly square 208×208; content desire ~172px so it fits).
   - VoiceCloningPage test samples now save to `Voice_outputs\Samples\<name>_sample.wav` (subfolder created on demand) instead of the Voice_outputs root; banner text says "Samples/<name>_sample.wav".
   - VoiceCloningPage MediaPlayerElement Height 80→120 (transport duration labels were cropped at 80).
   - **Verification caveat**: synthetic SetCursorPos/mouse_event does NOT deliver pointer events to the WinUI app in this environment (confirmed by pixel-sampling border colors after cursor moves) — hover/flash states could not be machine-verified; user verifies with a real mouse.
9. **Voice Isolator tool** (next commit, see HEAD): NEW `VoiceIsolatorPage.xaml/.cs` (Tools tag `VoiceIsolator`, glyph `\uE8D6` which renders as a music note). Drop an audio clip → output name (auto-suggested `<input>_clean`) → Clean audio runs ffmpeg via `ProcessStartInfo.ArgumentList` (no quoting issues) with chain: optional `highpass=f=80`, `afftdn=nr=6/12/18:nf=-40/-50/-60` by Light/Medium/Strong combo, `acompressor=threshold=-20dB:ratio=3:attack=5:release=80:makeup=2`, optional `loudnorm=I=-16:TP=-1.5:LRA=11`, output pinned `-ar 48000` (loudnorm upsamples to 192 kHz internally — verified by ffprobe). Saves to `Voice_outputs\Cleaned\<name>.wav`; Play original / Play cleaned buttons drive a MediaPlayerElement (Height 120). Chain verified on the user's real `Voice_outputs\Elizabeth.wav` (11 s clip in 0.13 s). LIMITATION (user knows): noise removal only — cannot separate music/other voices; Demucs-style ML separation is the documented upgrade path if needed. ToolsPage grid gained a 3rd row for the 5th card.

Current sizing values in tree (after the layout-slimming round, window 1236×909): PageContent `Padding="10" Spacing="12"`; BannerSlot `Height="32" Margin="0,-8,0,-8"`; DashboardPage + ServicesPage `RowSpacing="10" MinHeight="640"` with rows Auto/280*/220* (ratios are load-bearing for the flat-bottom-corner bug fix — do not equalize); ServiceCardRow `Spacing="10"`, tile column `Margin="10,0,0,0"`; PreviewCard/ActivityCard/graph/log cards `Padding="12" MinWidth="700" MinHeight="170"`; ServiceCard **192×192** Padding 10, GaugeGrid Height 80; TelemetryGauge Height 80, dial 50 (Center 25 / Radius 21 in TelemetryGauge.xaml.cs — keep in sync with the XAML dial size); tiles 78px in a 164px 2×2 grid. **Gauge layout**: GaugeGrid is bottom-anchored (VerticalAlignment=Bottom) in its star row; EnsureGauges builds columns 50/*/50 (GaugeSlotWidth const in ServiceCard.xaml.cs) with 3 gauges of Width=50 — CPU dial left edge aligns with the card title's left edge, GPU dial right edge with the buttons' right edge, RAM centered; non-GPU services get the GPU gauge with Opacity=0 so positions are identical on every card. **Under-title indent convention** (user request): content under each card title carries Margin-left 10 — service card uptime row, Preview content, Activity/LogFeedView feeds, graph legend rows, all Settings card content, tool-page description texts. Exceptions kept flush by explicit request: service card gauges and right-aligned elements (state text, live tail, Pause/Refresh, command bar). ToolsPage overview cards and DiagnosticsPage have no title-with-text-under pattern and were left unchanged. **Card corners** (user request: sharper, still rounded): CardStyle `CornerRadius` 14→**8** (template Border binds it and GlassCard.cs shadow follows automatically); launch tiles `TileBorder CornerRadius="8"` in App.xaml + `GlassTileButton.TileCornerRadius = 8` (shadow); drop-zone squares RadiusX/Y 14→8 in the four tool pages. Pill buttons stay fully round, SquareIconButton already 8, NoticeBanner stays 10, LogFeedView already 8. **GPU card flavor text**: toggle rows show live-queried max clocks (`GpuClockLock.QueryMaxClocks()` → "max 3105 MHz" / "max 10501 MHz" next to each toggle); toggle grid columns are Auto/Auto/Auto and each ToggleSwitch has `MinWidth="0" Width="44"` because the default ToggleSwitch reserves ~150px of invisible width. **Settings row-0 cards** (Appearance, Hotkeys) stretch to fill the row height (inner StackPanels VerticalAlignment=Top) so their bottoms are flush. **Settings**: grid `MaxWidth="980"` (load-bearing cap, see GPU section item 8), cards Padding 12, right column is a Grid (Auto/* rows) so the GPU Clock Lock card stretches flush with the Service Paths bottom (Service Paths card stretches too; inner StackPanels VerticalAlignment=Top).

## Latest batch (GPU clock lock — renumbered v0.9.7a in the changelog backfill) — see HEAD

1. **Feature**: Settings → "GPU Clock Lock" card stacked under the Actions card (Grid.Row=1, Grid.Column=1, inside a Spacing=14 StackPanel in SettingsPage.xaml) with two persisted ToggleSwitches — labels "Graphics (20-series+)" / "Memory (30-series+)", no description text; the helper-missing warning line is Collapsed when the task is installed. Keys `gpu_lock_graphics` / `gpu_lock_memory` ("true"/"false") in AppSettings.Load/Save → `Config/User_config.txt`. Both default false.
2. **Admin without elevating the app** (elevating breaks Explorer drag-and-drop via UIPI): one-time scheduled task **"AIWorkflowCenter GPU Clock Lock"** installed by running `tools\InstallGpuClockTask.ps1` ELEVATED (UAC). Registers `powershell.exe -File tools\GpuClockLock.ps1`, principal = current user, LogonType Interactive, RunLevel Highest, **no trigger** (on-demand only). Default task permissions already allow the same user to run it unelevated via `schtasks /run` (verified 2026-12-26) — an SDDL `SetSecurityDescriptor` attempt failed ("Value does not fall within the expected range") and was removed as unnecessary; do not re-add.
3. **Protocol** (`winui_ui/GpuClockLock.cs` + `tools\GpuClockLock.ps1`): app writes command to `%LOCALAPPDATA%\AIWorkflowCenter\gpu_clock_command.txt`, triggers `schtasks /run /tn "AIWorkflowCenter GPU Clock Lock"`, polls `gpu_clock_result.txt` (format `ok|message` / `fail|message`) up to 15 s, writes outcome to ActivityLog, red NoticeHub banner on failure. Helper log: `%LOCALAPPDATA%\AIWorkflowCenter\gpu_clock_log.txt`. Commands: `lock-graphics`/`lock-memory`/`lock-all` and `revert-graphics`/`revert-memory`/`revert-all`.
4. **Clock values are NOT hardcoded**: the helper queries `nvidia-smi --query-gpu=clocks.max.gr,clocks.max.mem` at runtime and locks min=max to those. **Revert is plain `nvidia-smi -rgc` / `-rmc`** (user requirement — driver defaults, no values).
5. **Verified on RTX 4090, driver 617.14**: `-lgc`/`-lmc` ARE accepted on GeForce (exit 0). Lock test: P0, memory pinned 10501 MHz, graphics actual 2760 MHz (driver still governs within voltage/thermal limits even when pinned to 3105), idle power 36 W → 91 W. Revert restores P8 / 270 MHz / 405 MHz / 36 W.
6. **Wiring**: `MainWindow.xaml.cs` constructs `GpuClockLock` after the ServiceController; `OnServiceStatusChanged` (controller.StatusChanged) and `OnGpuLockChanged` (SettingsPage.GpuLockChanged) call `EvaluateAsync()`; `Window_Closed` calls `RevertOnExit()` (no-op when services still running — they survive app exit and keep their locks). Locks engage on status "running" OR "starting"; the revert command matches what was applied (revert-graphics vs revert-all) so feed messages stay accurate.
7. **E2E verified via UIA** (2026-12-26): ToggleSwitch exposes TogglePattern (ControlType.Button); service card buttons are unnamed 26×26 InvokePattern buttons — leftmost = llama, and when running the leftmost becomes Stop (order Start/Stop/Restart in a horizontal StackPanel); the stop confirmation ContentDialog has named "Stop"/"Cancel" buttons. Full cycle confirmed in the activity log + nvidia-smi.
8. **Gotchas**: Git Bash needs `schtasks //run //tn "..."` (MSYS converts `/run` to a path). Stale-lock edge case: if the app is killed while locks are active and services are later stopped outside the app, locks persist until reboot or manual `-rgc`/`-rmc` (applied-flags are in-memory only). **Settings width cap is load-bearing**: `MeasurePage` measures pages with infinite width and sizes the window to the widest page; the changelog TextBlocks desire their full unwrapped width, so removing the Settings grid `MaxWidth` ballooned the launch window to ~2741 px wide. The cap was raised 876 → **980** (user request: Settings cards must match the Dashboard card width) — keep it at/below the dashboard-driven content width or the window widens; at 980 the Settings page and the Dashboard drive nearly the same width so the cards match. Window after the layout rounds: 1236×909 (was 1324×1040, and 1324×1227 with the first full-width card attempt).
9. **Version**: originally bumped v0.9.0a → v0.9.1a with changelog entry; the later retroactive backfill RENUMBERED this to **v0.9.7a** (see the backfill note in the newest batch section). The graphics toggle was left ON from testing (`gpu_lock_graphics = true` in the gitignored User_config.txt).

## Next tasks (explicit, in priority order)

1. Dashboard Preview-card replacement: user chooses from the ideas list (session scratchpad `dashboard-ideas.md`; assistant's top pick was a smart contextual preview) — DO NOT implement until the user chooses.
2. Update `winui_ui/README.md` for the tools pages, the Chatterbox service, Voice Cloning/Isolator and the GPU clock lock (still pending).
3. ~~Changelog backfill~~ DONE (see newest batch item 4) — current version v0.9.12a (beta).
4. Deferred (do not touch without explicit request): theme refinement beyond Dark Glass darkening, Resource Guard, real service hotkeys (F1-F6), Python backend/IPC. Open low-priority question: why launch-measured window size varies between launches (MeasurePage collapses PreviewCard/DashboardActivityCard during dashboard measurement so the launch minimum under-measures).

## Latest user feedback — deferred

The user said:

> “it isn't reaching the services cards yet, it is still bigger. But that isn't for you to solve.”

Record this as a **deferred window-sizing/layout issue** (the measured window minimum is still larger than the user expects). Do not investigate or change sizing unless the user explicitly asks.

## Approved scope and backend boundary

The approved scope has grown well past the original configuration/path foundation. Currently implemented and user-confirmed:

1. Configuration merging, service-path detection/validation, missing-path setup (earlier commits).
2. **Real service control** for llama server, OpenWebUI, ComfyUI, and Chatterbox (TTS, port 8880), ported from PySide6 (`ServiceController.cs`): start via `cmd.exe /d /c call "<bat>"` with logs to `Logs/Active_logs/<service>.log`, HTTP readiness waits, `taskkill /PID /T /F` stop with command-line sweep, startup adoption scan, LLM stack sequencing, busy lock, Qt-style stop/restart confirmations. Services keep running on app exit.
3. **Real telemetry**: 2 s usage sampling (PowerShell CIM CPU/RAM, `nvidia-smi` GPU for ComfyUI) feeding the service-card gauges and the telemetry graph. Deterministic fake telemetry was removed.
4. **Dashboard Activity feed** (`ActivityFeed.xaml/.cs` + `ActivityLog.cs`) tailing `Logs/Active_logs/launcher-activity.log`, replacing the old dashboard telemetry graph.
5. **Services page** (`ServicesPage.xaml/.cs`): duplicate service cards + launch tiles, the moved telemetry graph, and a log live tail (`LogFeedView.xaml/.cs` + `LogTail.cs`) with source combo, Pause/Refresh, 500 ms poll, error highlighting, and a command bar (`status`, `start/stop <llama|openwebui|comfy|all>`, `killall`/`kill`, `notify <error|info|success>`, `clear`; leading `/` stripped).
6. **Launch tile grid** (`LaunchTileColumn.xaml/.cs` + `GlassTileButton.cs`): 2×2 grid of 78×78 glass tiles (LLM stack / ComfyUI top row, Everything / Restart-all bottom row) next to the cards on both pages; tiles become stop buttons (red border) while running; Everything is gold when idle and becomes Stop-all only when all four run; Restart-all appears only when all four services are running.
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
- `winui_ui/MainWindow.xaml.cs` — shell, sizing, page-height locking, setup dialog, GPU clock lock wiring.
- `winui_ui/GpuClockLock.cs` — GPU clock lock manager (command file + schtasks trigger + result polling).
- `tools/GpuClockLock.ps1` — elevated helper executed by the scheduled task (nvidia-smi lock/revert).
- `tools/InstallGpuClockTask.ps1` — one-time ELEVATED installer for the scheduled task.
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
