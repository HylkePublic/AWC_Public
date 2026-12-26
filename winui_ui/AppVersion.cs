namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Single source of truth for the app version and changelog, mirroring the
/// Python launcher's WINDOW_TITLE/VERSION/CHANGELOG convention.
/// Version scheme: v&lt;release&gt;.&lt;largeFeature&gt;.&lt;smallerChanges&gt;&lt;bugfixLetter&gt;
/// — release 0 means beta; the WinUI rewrite jumps the large-feature number
/// from 8 to 9; the trailing letter increments with every bug-fix build.
/// </summary>
public static class AppVersion
{
    public const string Version = "v0.10.4a (beta)";
    public const string TitleBarText = "AI Workflow Center " + Version;

    /// <summary>Newest first, same order as the Python CHANGELOG.</summary>
    public static readonly (string Version, string[] Entries)[] Changelog =
    {
        ("v0.10.4a (beta)", new[]
        {
            "Voice Isolator gained optional AI background-music removal: Demucs source separation isolates the vocals before the ffmpeg cleanup chain, with a Fast/Balanced/High quality dropdown (fine-tuned model, shift averaging, chunk overlap) — runs on the GPU through the existing Python environment, no new card, Chatterbox TTS untouched",
            "Fixed UnicodeEncodeError crashes when audio filenames contain characters outside the Windows console codepage (e.g. em-dashes) — the separation script, its subprocess and the app now all use UTF-8",
        }),
        ("v0.10.3e (beta)", new[]
        {
            "Fixed self-contained publish: the app's .pri resource file is now copied into the publish output automatically (new csproj target), so published exes no longer crash at startup and no manual copy step is needed",
        }),
        ("v0.10.3d (beta)", new[]
        {
            "First-time setup can now be skipped: continuing with unset service paths remembers the skip (setup_skipped in User_config.txt) so the setup screen only appears on the first launch — paths can be filled in later via Settings",
        }),
        ("v0.10.3c (beta)", new[]
        {
            "Security & quality audit batch: telemetry now uses native WMI instead of spawning powershell.exe every 2 seconds (measured ~6.7x faster sampling)",
            "Process launches hardened against argument injection (ArgumentList instead of string interpolation); the admin GPU-clock installer now derives its own path; first-time setup uses the in-app modal",
            "Bug fixes: adopted-service status flicker, Chatterbox missing from the Settings path refresh, timers and event handlers cleaned up on page unload",
            "Dead code and duplication removed (shared Validators/ColorHelper/NoticeStyle helpers, unused brush and methods, TileMode plumbing, Hotkeys card); legacy Python/Qt/tkinter files removed from the repo — still recoverable from git history",
        }),
        ("v0.10.3b (beta)", new[]
        {
            "Notice banner moved from beside the page title to sliding down under the bell icon (top-right), floating over page content without displacing anything",
            "Fixed: in Medieval Glass and Violet Respawn the glass cards rendered darker than the app background — card fill is now a translucent white lift over the page (same construction as Dark Glass), so cards always read lighter than the background",
        }),
        ("v0.10.3a (beta)", new[]
        {
            "New Performance card in Settings (moved to the wide top-left slot, Appearance moved under Actions) with a Llama memory mode toggle: on keeps MoE expert weights in system RAM via llama.cpp's official LLAMA_ARG_CPU_MOE environment variable (~7 GB VRAM, ~29 tok/s), off is full GPU (~21 GB, ~160 tok/s) — applies on next llama start, the bat file is never modified",
            "Toggle switches now follow the theme accent color instead of staying system blue",
            "Removed five themes: Light Glass, Bloodmoon Glass, Matrix Glass, Glass and Light-Solid — remaining themes are Dark Glass, Medieval Glass, Violet Respawn and Dark - solid",
        }),
        ("v0.10.2d (beta)", new[]
        {
            "Stop and restart confirmations are now in-app modals: the entire window dims like the enlarged image preview and a glass card asks for confirmation, instead of a separate Windows popup",
            "Fixed: llama server boot no longer fires error notifications — the readiness probe now requires a successful HTTP response (llama answers 503 'loading model' until the model is loaded, which previously counted as ready mid-boot), and its known-benign ctx_other memory-fitting line is classified as neutral",
            "Notification center and Tools dropdown are a little whiter to counteract the color shift from the reduced transparency",
            "Removed the Quick-action style selector from the Appearance settings; the launch tiles keep their current style",
        }),
        ("v0.10.2c (beta)", new[]
        {
            "Notification center and Tools dropdown are now ~90% less transparent: they keep the glass-card tone (theme-derived fill) but page content behind them only faintly ghosts through instead of showing clearly",
        }),
        ("v0.10.2b (beta)", new[]
        {
            "Notification center and Tools dropdown rebuilt as in-window overlays that use the exact same GlassCard style as the content cards — they sit on the same window background now, so they match the cards instead of rendering as darker separate popup windows; click outside or press Escape to dismiss the notification center",
        }),
        ("v0.10.2a (beta)", new[]
        {
            "Notification center and Tools dropdown popups now render at the same brightness as the in-app glass cards (shared glass-popup container with a shell-derived fill blended toward card tone) instead of appearing darker than the cards",
            "The notification bell is tinted by the severity of the worst unseen notice — blue for info, yellow for warning, red for error — and returns to neutral once everything has been read; the old red-circle badge is gone, and a 'notify warning' test command was added to the service log command bar",
            "Services now banner one clear notice when boot finishes — green 'is ready' on success, yellow when the process is up but HTTP never responded, red on failure — and error lines during boot no longer spam the banner: notices from a service only start flowing once it is fully running, and externally started services are detected, waited on, and bannered the same way",
            "Fixed: telemetry graphs no longer receive samples from services that are off — the Chatterbox GPU line no longer moves while only ComfyUI runs, and stopped services draw nothing",
            "Fixed: jagged, aliased button icons and borders — fractional-pixel layout rounding removed from the button template roots so glyphs and text render on whole pixels",
        }),
        ("v0.10.1a (beta)", new[]
        {
            "Window position now saves the live window rect at close, so the app reopens exactly where it was closed — previously interactive title-bar drags could leave the saved position stale",
            "Tools dropdown no longer blocks hover on the neighboring top-bar buttons: a cursor poll closes it once the pointer leaves the tab + dropdown zone, and hovering another tab closes it instantly",
            "Command input under the service log now shows the closest built-in command as an inline ghost suggestion in the field while typing (Tab or Right-arrow accepts it) — and chatterbox was added as a start/stop command target",
            "Notification banner moved next to the page title into the empty space there and made slightly taller; pages gain the vertical space the old banner row used",
        }),
        ("v0.10.0b (beta)", new[]
        {
            "Top bar hover fixes: the entire button area now registers hover instead of only the exact text/icon pixels (the template roots had no background, so empty space was not hit-testable), and the close button's hover now turns the X red like its underline instead of blue",
            "Notification center (bell) redesigned as a floating glass card with margins from the top bar and the window's right edge — the default flyout presenter's solid gray frame is removed — and messages carry the same severity icons and colors as the notice banner",
            "App name and version are now stacked in the top bar, both neatly centered vertically",
            "Dark Glass background is about 33% less transparent (shell alpha 0x98 → 0xBA)",
        }),
        ("v0.10.0a (beta)", new[]
        {
            "Layout redesign: the left sidebar is replaced by a thick top menu bar merged into the window title bar — app name and version on the left, Dashboard / Services / Tools / Settings tabs where the active tab is a seamless dark notch flowing into the page background (blue text, blue underline on hover), Tools opening a dropdown flyout on hover with the five tools, and square full-height window controls at the right",
            "Custom window controls: the system caption buttons are hidden via a collapsed title bar (native frame, rounded corners and shadow kept) and replaced by square full-height XAML buttons whose hover state matches the tabs — blue text with a blue underline, red underline on close — plus a round notification bell that opens a dropdown with the recent notification banner history; the thick white keyboard-focus ring is disabled on the top-bar buttons so the active tab keeps its clean notch look",
            "Window position is no longer saved while the window is maximized, so closing the app maximized no longer persists the maximized coordinates",
        }),
        ("v0.9.12a (beta)", new[]
        {
            "Desktop launcher: 'Launch AI Workflow Center.bat' in the repo root plus a desktop shortcut builds and launches whatever branch is currently checked out — no git pull, works on any branch",
            "Clean activity log on startup: the previous session's launcher-activity.log is archived to Logs/Backup_logs/launcher-activity_NNNN.log at launch, so the dashboard activity feed starts empty every session (even after a kill or crash)",
        }),
        ("v0.9.11a (beta)", new[]
        {
            "Window position persists across sessions: the app remembers where you left it — saved on close, restored on launch, clamped so the title bar stays reachable if the monitor layout changed",
        }),
        ("v0.9.10a (beta)", new[]
        {
            "Data Viewer: new Recent images card with the last 10 loaded images, persisted across restarts — click a thumbnail to load it, and the zoom overlay cycles through the recents",
            "Image Extractor restructured into three cards: progress bar and status in the main card, a separate terminal-style extraction feed, and an images card that fills with thumbnails one by one as they extract and expands to the bottom of the window",
            "Fixed: Voice Cloning and Voice Isolator output text now clears on each new run instead of accumulating, and extracted thumbnails appear immediately (the script reports the .exr name but writes .png)",
        }),
        ("v0.9.9a (beta)", new[]
        {
            "UI polish: gauges anchored to the bottom corners of the service cards (CPU gauge lines up with the title, GPU gauge with the buttons), app-wide indent for text under card titles, sharper card corners and slimmer toggle switches",
            "GPU clock lock toggles now show the live-queried maximum clock speeds in their flavor text",
        }),
        ("v0.9.8a (beta)", new[]
        {
            "Slimmer layout: smaller service cards, gauges in fixed slots so they never shift between cards, slimmer feeds, graph and logs, tighter card spacing — the window fits without scrollbars",
        }),
        ("v0.9.7b (beta)", new[]
        {
            "Fixed: Settings layout after the GPU clock lock card — GPU card moved under the Actions card, toggles slimmed down and card widths matched to the other pages",
        }),
        ("v0.9.7a (beta)", new[]
        {
            "GPU clock lock: Settings toggles for graphics and memory clocks (remembered across restarts) pin the GPU to its maximum clocks while any service runs and revert when the last service stops",
            "Clock locking runs through a one-time administrator scheduled task (tools\\InstallGpuClockTask.ps1 + tools\\GpuClockLock.ps1), so the app itself never runs elevated and drag-and-drop keeps working",
        }),
        ("v0.9.6a (beta)", new[]
        {
            "New Voice Isolator tool: drop in an audio clip and clean it with an ffmpeg filter chain (high-pass rumble removal, afftdn denoise, compression) — for noisy voice recordings",
        }),
        ("v0.9.5a (beta)", new[]
        {
            "Tools cards gained hover and click states: hovering turns the border the icon's color, clicking flashes the whole card blue",
            "Service cards are properly square again, and cloned-voice test samples are exported to a separate Samples folder",
        }),
        ("v0.9.4a (beta)", new[]
        {
            "Drag & drop zones: dotted squares with icons on the Data Viewer (drop images) and Image Extractor (drop a folder) so it is clear where to drop files",
            "New Voice Cloning tool: drop a reference clip, name it and clone the voice through the Chatterbox server — mood (exaggeration) and style (cfg weight) sliders, optional test line with playback, output saved to Voice_outputs",
        }),
        ("v0.9.3a (beta)", new[]
        {
            "New Chatterbox TTS service as the fourth service: own dashboard and Services page cards, control buttons, telemetry graph and gauges, path selector in Settings and setup-wizard detection",
            "Launch tiles rearranged into a 2×2 grid next to the service cards — LLM stack, ComfyUI, Everything, plus Restart all when every service runs; gauges shrunk so four cards fit side by side",
            "Fixed: live tail feeds scale with their parent cards again, and double-clicking a feed line copies it",
        }),
        ("v0.9.2a (beta)", new[]
        {
            "Tool pages restructured into glass card containers with the controls separated from the outputs",
            "Live feeds gained a darker terminal-style inset inside their glass cards with color-coded messages (white neutral, red error, orange warning, green success)",
            "Banner notifications for tool outcomes; the banner slot is always reserved so notices never displace or overlap other content",
            "Data Viewer metadata parser now resolves full ComfyUI workflow link chains",
            "Startup errors that the services tolerate no longer fire error banners — only errors after startup or a total startup failure notify",
        }),
        ("v0.9.1a (beta)", new[]
        {
            "New Tools suite: overview page with app-icon cards plus a sidebar submenu — Data Viewer (AI metadata from images), Image Extractor (EXR to 16-bit PNG via the local Python engine) and Diagnostics",
            "In-window zoom overlay for images: scroll wheel and arrow keys cycle through images, click or Esc closes",
            "Card borders lightened and made uniform across all pages (no more flicker when switching pages), and the full version changelog back to v2 added to the files",
        }),
        ("v0.9.0a (beta)", new[]
        {
            "WinUI 3 rewrite: the launcher is now a native Windows App SDK app — the dashboard, Services page and Settings are ported from the PySide6/Qt version",
            "Real service control ported from PySide6: start, stop and restart llama server, OpenWebUI and ComfyUI via their configured .bat files, with HTTP readiness waits, process-tree termination, startup adoption of already-running services and LLM stack sequencing",
            "Live telemetry: CPU, RAM and GPU usage sampled every 2 seconds feeds the service card gauges and the telemetry graph (replaces the old deterministic sample data)",
            "Dashboard activity feed tails Logs/Active_logs/launcher-activity.log and reports what the app is executing, including errors",
            "New Services page: duplicate service cards, the telemetry graph, and log live tails with error highlighting, pause/refresh and a text command bar",
            "Square glass launch tiles next to the service cards (LLM stack, ComfyUI, Everything) that turn into stop buttons while their services run",
            "Notice banner with colored severity messages — red error, blue info, green success — that slides down from above and auto-hides",
            "Viewport-locked Dashboard and Services layouts: no scrollbars at the measured window size, proportional card rows, scrollbar fallback on small windows",
            "Dark Glass theme darkened (surfaces only); native Acrylic Thin backdrop with automatic solid fallback",
            "Settings page: two-column card layout, extended changelog with the v0.8.x history, and this versioning system (version shown in the title bar, sidebar and changelog)",
            "Version numbering jumps from v0.8.x to v0.9.x for the WinUI rewrite",
        }),
        ("v0.8.13a (beta)", new[]
        {
            "Qt port: reduced Dark Glass desktop-backdrop lag by caching the theme tint, compositing at half resolution, throttling move updates to 50 ms, and replacing the fixed 2.5-second refresh with adaptive 50–1000 ms timing based on measured capture cost",
            "Qt port: capture failures now retry after 2 seconds instead of 10 seconds; transparency, capture exclusion, affinity restoration and fallback behavior are unchanged",
        }),
        ("v0.8.12a (beta)", new[]
        {
            "Qt port: added an experimental Dark Glass main-window desktop backdrop that captures only the content region in memory, temporarily excludes app windows, blurs and tints the image in Qt, and preserves the existing per-pixel alpha",
            "Qt port: the prototype leaves the title bar, other themes, dialogs, file pickers and popups unchanged; capture or exclusion failure restores the current transparent gradient, and display-affinity settings are restored immediately",
        }),
        ("v0.8.10a (beta)", new[]
        {
            "Qt port: Glass now styles first-run setup, confirmations, progress popups and file pickers with translucent per-pixel backgrounds and matching custom chrome; solid themes keep their native dialogs",
            "Qt port: removed the solid Medieval, Bloodmoon, Violet Respawn and Matrix choices while retaining their Glass variants; Dark - solid and Light-Solid moved to the bottom of the menu",
            "Qt port: Dark Glass is now the default theme, and saved selections of removed solid themes automatically migrate to their Glass counterparts",
        }),
        ("v0.8.9a (beta)", new[]
        {
            "Qt port: fixed Glass pages ghosting over previous pages by replacing translucent background and title-bar pixels during repaints instead of blending them into earlier frames",
            "Qt port: added a successive page-navigation render regression test; Glass keeps per-pixel alpha and global window opacity remains 1.0",
        }),
        ("v0.8.8a (beta)", new[]
        {
            "Qt port: added colour-matched Glass variants for Dark, Light, Medieval, Bloodmoon, Violet Respawn and Matrix, paired with the original opaque themes",
            "Qt port: generalized frameless alpha startup and custom title-bar coloring for every Glass variant; Light Glass uses dark foreground/highlight colors, while the original Glass QSS and opaque theme definitions remain unchanged",
        }),
        ("v0.8.7a (beta)", new[]
        {
            "Qt port: removed the conflicting Windows acrylic/DWM composition override so Glass uses Qt's layered per-pixel alpha renderer directly",
            "Qt port: Glass now requests an 8-bit alpha surface format before native window creation and reapplies it around frame/theme changes; initial Glass flags are set before UI and tray construction",
        }),
        ("v0.8.6a (beta)", new[]
        {
            "Qt port: fixed Glass rendering opaque on Windows — Qt 6 requires FramelessWindowHint for per-pixel top-level transparency, so Glass now uses a translucent custom title bar with minimize, maximize/restore, close, dragging and edge resizing",
            "Qt port: switching away from Glass restores the saved native window flags and opaque rendering; other themes keep their native title bar and global windowOpacity() remains 1.0",
        }),
        ("v0.8.5a (beta)", new[]
        {
            "Qt port: Glass now matches the desktop-transparency reference — per-pixel alpha across the entire main window lets the user's desktop show through the sidebar, cards, telemetry and activity/log areas while text and controls stay readable",
            "Qt port: Glass uses transparent top-level/central widget attributes and best-effort Windows acrylic + DWM frame extension; switching to another theme disables acrylic and restores opaque rendering without changing global windowOpacity()",
        }),
        ("v0.8.4a (beta)", new[]
        {
            "Qt port: added the Glass theme using the supplied SCSS palette — primary #0D4EF2/#3D71F5/#6E95F7, secondary #9EFAF7, and dark navy #031030/#010818",
            "Qt port: Glass includes a blurred blue/cyan backdrop, translucent white panel gradients, white-to-primary gradient borders, and matching buttons, inputs, menus and progress bars; existing themes are unchanged and window opacity stays 1.0",
        }),
        ("v0.8.3a (beta)", new[]
        {
            "Qt port: reduced the telemetry graph from 452px to 300px high and compacted the three right-hand gauges to match",
            "Qt port: service cards and usage grids now grow to their themed font metrics, eliminating clipped status, CPU/GPU/RAM and usage text while preserving equal card heights",
            "Qt port: the Launch Everything quick-action icon now matches its gold border, and Services launch-tile icons are centered vertically and horizontally",
        }),
        ("v0.8.2a (beta)", new[]
        {
            "Qt port: dashboard header quick actions now follow the Text/Icons setting, with theme-colored SVG icons centered by their visible pixels",
            "Qt port: dashboard service cards have matching heights and resource rows; Services now uses fixed right-aligned CPU/GPU/RAM table columns with one shared header and stable value formatting",
            "Qt port: the Settings changelog expands to the bottom of the available page while keeping its long history scrollable",
            "Qt port: ambient theme glows now use cached, ordered-dithered radial gradients instead of 16 stacked ellipses, removing visible colour banding",
        }),
        ("v0.8.1a (beta)", new[]
        {
            "Qt port: initial setup now finishes while the main window stays hidden — Continue reveals the app, while Exit during initial setup aborts startup; opening Setup later remains cancellable",
            "Qt port: Diagnostics is now the third app on the Tools overview and in the Tools submenu, with a matching activity icon; its separate top-level sidebar button was removed",
            "Qt port: compared rendered Tkinter and Qt windows and realigned shared palette values, secondary launch-tile colors, gold restart buttons, and 14px/10px container radii; restored the legacy opaque two-corner ambient glow so Matrix has its dark-green regions again while window opacity stays 1.0",
        }),
        ("v0.8.0a (beta)", new[]
        {
            "Qt port: added a privacy-scoped Diagnostics page with one general setup consent for local checks and non-destructive repairs; checks are limited to configured paths, app-owned folders/logs, required Python modules, matching service processes and configured loopback URLs, with redacted local report export",
            "Qt port: diagnostics repairs can select service paths, create app-owned folders and open logs; stop/restart repairs can adopt processes detected before the app started and always require separate confirmation",
            "Qt port: added opt-in Resource Guard with RAM/VRAM thresholds, a configurable grace period, confirmed service stops and a 5-minute snooze after a declined prompt",
            "Qt port: stop, restart and Kill All now require explicit confirmation everywhere — service cards, dashboard buttons, quick actions, hotkeys, text commands, diagnostics and exit; declined actions do not terminate processes",
            "Qt port: Qt telemetry now filters Windows process command lines inside the PowerShell query so only configured service matches are returned to the app; startup and diagnostics still detect pre-existing services by matching patterns and loopback HTTP responses",
        }),
        ("v0.7.22c (beta)", new[]
        {
            "Qt port: fixed OpenWebUI still opening two web pages — browsers show the page TITLE in the window title, not the URL, so the old host-based detection never matched; window matching now also matches the 'Open WebUI' page title, and on readiness the app closes any existing OpenWebUI pages and opens exactly one fresh working page instead of conditionally opening a second one",
        }),
        ("v0.7.22b (beta)", new[]
        {
            "Qt port: system gauges (RAM/CPU/GPU) are back in a column on the RIGHT of the telemetry graph, with size-flexible painting",
            "Qt port: theme switching is ~15x faster (1.3s -> 0.09s in testing) — the Settings changelog was built from hundreds of wordWrap labels that forced a full text relayout on every style polish; it is now a single rich-text view",
            "Qt port: fixed servers not unloading on stop — when the .bat wrapper had already exited (server running detached), nothing was killed yet the status showed stopped, so the next start spawned a SECOND instance; stop now always sweeps remaining matching processes and verifies shutdown (up to 10s) before declaring stopped, and start refuses to spawn when the sampled status already says running",
        }),
        ("v0.7.22a (beta)", new[]
        {
            "Qt port: dashboard quick actions moved to the header — square 66x66 buttons (LLM / Comfy / All / kill) at the top right next to the dashboard title, visible only on the Dashboard page; the LLM button keeps its green ready state; the freed space goes to a larger activity live tail",
            "Qt port: added a CPU LOAD donut gauge next to SYSTEM RAM and GPU LOAD (system-wide CPU via GetSystemTimes / /proc/stat delta), gauges now in a row of three above the graph",
            "Qt port: service card start/stop/restart buttons moved from bottom-center to the right of the big status text",
            "Qt port: fixed graph time-axis labels clipping over each other on the right when the graph has only a few samples — labels are now clamped inside the plot and skipped when they would overlap; 'All services (overlay)' is now the default first graph option",
            "Qt port: Settings now includes a scrollable Changelog card with every version's updates",
            "Qt port: service log live tail has a Pause/Resume button (manual Refresh and source switches still work while paused) and a command input bar with the Tkinter version's commands: status, start/stop <llama|openwebui|comfy|all>, killall, clear, theme",
            "Qt port: fixed OpenWebUI webpage opening twice — after readiness the app waits 3 seconds and only opens the page if no browser window is already showing it (the .bat often opens its own)",
        }),
        ("v0.7.21a (beta)", new[]
        {
            "Qt port: Tools now has its own overview page with app-icon style buttons (square icon button with the tool name below) leading to the Data Viewer and Image Extractor pages; added matching scissors and file-search SVG icons; the Tools sidebar button both opens this page and toggles the submenu",
            "Qt port: dashboard service stat cards now have very small 24x24 square start/stop/restart buttons with the same state-based visibility as the Services page",
            "Qt port: fixed SVG icon mode — the Icons folder SVGs use currentColor which Qt's SVG engine does not resolve (rendering them black); icons are now recolored to the theme foreground at render time and re-rendered on every theme change, with aspect-preserving scaling so they are never cropped; icon mode is now icon-only (text hidden, tooltip retains the name)",
            "Qt port: fixed service button sizes — the global QSS min-width/min-height was overriding setFixedSize() and rendering the small square buttons at 114x50; removed the global minimums so code-set sizes are respected (Services 26x26, Dashboard 24x24)",
            "Qt port: popup shadow is now small and subtle underneath the panel only, instead of radiating out in every direction",
        }),
        ("v0.7.20a (beta)", new[]
        {
            "Qt port: dashboard polish pass inspired by the shadcn/flowbite reference dashboards — SYSTEM RAM and GPU LOAD donut gauges beside the telemetry graph (green/gold/red load thresholds, live system-wide memory via GlobalMemoryStatusEx), CPU trend badges on the service stat cards (▲ gold rising / ▼ green falling / — steady), and thin CPU + RAM (+GPU for ComfyUI) progress bars inside each card",
            "Qt port: telemetry graph time-range selector — 5 min / 15 min / 30 min / 2 hours / All, next to the service selector; stored history expanded to ~6 hours",
            "Qt port: F1–F6 hotkeys ported from the Tkinter version (F1 llama, F2 OpenWebUI, F3 LLM stack, F4 ComfyUI, F5 everything, F6 restart launcher), with a Hotkeys reference card in Settings",
            "Qt port: SVG launch tile icons — Settings > Appearance > Launch tiles switches between Text and Icons mode, rendering the Icons folder SVGs (message-circle, palette, sparkles) on all launch tiles",
        }),
        ("v0.7.19a (beta)", new[]
        {
            "Qt port: OpenWebUI web page is now delayed until the service is ready — browser windows showing the OpenWebUI address are closed while waiting for HTTP readiness (the .bat opens an error page at boot otherwise), and a fresh working page opens once the server responds",
            "Qt port: telemetry graph overhaul — total system RAM is detected (GlobalMemoryStatusEx) so RAM plots as % of total on a shared 0–100% axis; each service has its own colour (llama accent, OpenWebUI green, ComfyUI gold) with line style per metric (solid RAM, dotted CPU, dashed GPU); new 'All services' overlay feed; HH:MM:SS time axis along the bottom; drag left/right to pan through ~30 minutes of history and double-click to jump back to live",
            "Qt port: Tools is now an expandable sidebar menu with its own Data Viewer and Image Extractor subpages instead of one combined tab",
            "Qt port: zoom overlay darkens the app behind the enlarged image (semi-transparent black) so the UI is not distracting",
            "Qt port: Data Viewer preview image moved to the right of the metadata output instead of above it",
            "Qt port: LLM Stack launch tiles show a green 'Ready — click to stop both' state when llama server and OpenWebUI are both running, and clicking the tile then stops both services",
        }),
        ("v0.7.18b (beta)", new[]
        {
            "Qt port: fixed boot crash — QPointF is imported from QtCore (it was incorrectly imported from QtGui, causing 'ImportError: cannot import name QPointF'); every PySide6 import is now verified against the PySide6 type stubs, and the full app boot, navigation, popup, telemetry graph, zoom overlay and all 6 themes are smoke-tested in a real offscreen Qt environment",
        }),
        ("v0.7.18a (beta)", new[]
        {
            "Qt port: popup is clearly visible on white backgrounds again — a soft drop shadow is now painted manually inside the window bounds (stacked translucent rounded rects), instead of the graphics effect that Windows layered windows reject; no more UpdateLayeredWindowIndirect console spam",
            "Qt port: dashboard telemetry graph — CPU % and RAM line graph over runtime underneath the service stat cards, custom QPainter-painted with theme colors, grid, axis labels and legend; a dropdown switches between the llama server, OpenWebUI and ComfyUI graphs, each keeping its own ~5 minute history",
            "Qt port: activity live tail moved to the Dashboard page (with LIVE indicator); service log live tail moved to the Services page under the status rows; the separate Logs nav page was removed since both displays moved",
        }),
        ("v0.7.17a (beta)", new[]
        {
            "Qt port: dashboard redesign — dark sidebar navigation (Dashboard, Services, Logs, Tools, Settings) with stacked pages and a per-page header, inspired by the shadcn/flowbite admin dashboards; the Dashboard page shows per-service stat cards (big status, CPU/RAM/GPU, uptime) plus quick launch actions",
            "Qt port: fixed the stuck/wrong progress popup — removed the per-operation aggregation that kept stale operations alive and showed outdated titles (e.g. 'starting OpenWebUI' after Kill All); the latest operation now wins and every completion schedules a guaranteed hide; failed process launches also emit a completion so the popup cannot get stuck",
        }),
        ("v0.7.16a (beta)", new[]
        {
            "Qt port: fixed UpdateLayeredWindowIndirect console spam on startup — the popup's drop-shadow graphics effect painted outside the translucent window's bounds (which Windows layered windows reject); the shadow is removed, rounded translucent corners are kept",
            "Qt port: progress popup no longer jumps to 100% from the start — progress is now tracked per operation, so with concurrent operations (Launch Everything) the least-progressed active one is shown and 100% only appears when everything is done",
            "Qt port: Image Extractor now shows a preview grid of the extracted PNGs after each extraction; click a thumbnail to open the in-window zoom overlay and cycle through all extracted images with scroll/arrow keys",
            "Qt port: service rows only show the relevant buttons — start when stopped, stop + restart when running, stop only while starting — and the buttons are smaller 26x26 squares",
            "Qt port: Kill All button is now a red outline (transparent background, red border/text, fills red on hover) instead of a solid red background",
            "Qt port: popup border reduced to 1px (was 2px); Launch Everything gold border reduced to 1px (was 2px)",
        }),
        ("v0.7.15b (beta)", new[]
        {
            "Qt port: Data Viewer preview thumbnail now scales to fit instead of cropping — the thumbnail re-scales itself on every resize, so it is correct even when shown after being hidden",
            "Qt port: zoom viewer is now an IN-WINDOW overlay covering the whole app window (like the Tkinter version) instead of a separate OS window; scroll/arrows cycle, click anywhere or Esc closes",
            "Qt port: double-click-to-copy-line now also works in the Log Viewer service live tails (previously Activity only)",
            "Qt port: progress popup now uses the active theme's own colors (panel background, theme text, accent border/bar) so it matches the app style; the dark drop shadow is retained to separate it from light desktop backgrounds",
            "Qt port: popup window is translucent behind the rounded corners (WA_TranslucentBackground) — no more square black window edges poking out behind the border radius",
        }),
        ("v0.7.15a (beta)", new[]
        {
            "Qt port: drag & drop in the Tools tab — drop media files on the Data Viewer card (multiple files build a list) or an EXR folder/.exr files on the Image Extractor card; cards highlight with a dashed accent border while dragging",
            "Qt port: Data Viewer image preview + zoom viewer — thumbnail of the loaded image, click to enlarge; scroll wheel and arrow keys cycle through all loaded images (wraps at both ends) with metadata following the selection; click the image or Esc to close",
            "Qt port: Data Viewer media list dropdown — switch between all loaded files, matching the Tkinter version's media dropdown",
            "Qt port: any text in the app can now be selected with the mouse and copied with Ctrl+C (all labels are selectable; labels inside buttons excluded so buttons still click)",
            "Qt port: double-click a line in the Activity live tail to instantly copy the entire line to the clipboard (with a brief 'Line copied' tooltip)",
            "Qt port: startup progress popup — the main window stays hidden while a popup with a loading bar scans for running services (per-service progress), then the window is centered and revealed with the welcome message; the first-run wizard appears after the reveal",
        }),
        ("v0.7.14d (beta)", new[]
        {
            "Qt port: progress popup now always uses a solid dark background with light text and a theme-accent border — readable on white desktops and light themes (theme panel colors were too light to float over the desktop)",
            "Qt port: popup accent colors (border, progress bar, percentage) now update live when the user changes the theme while the popup is visible",
            "Qt port: Kill All now shows the progress popup — scanning per service, killing per PID, and a completion summary",
            "Qt port: granular progress bars — service startup now reports preparing/launching/process-started/HTTP-wait (with elapsed seconds)/ready instead of jumping to 100%; shutdown reports preparing/terminating/terminated/archiving/stopped; EXR extraction and metadata reading report multi-step progress",
            "Qt port: fixed stale popup hide-timers — a previous operation's 3-second hide timer can no longer hide a newer operation's popup",
        }),
        ("v0.7.14c (beta)", new[]
        {
            "Qt port: progress popup now shows flavour text (step description) like the Tkinter version; removed redundant status bar text at the bottom — the Activity log is for messages",
            "Qt port: progress popup visibility fixed on light themes — stronger 2px border and drop shadow so it stands out on white backgrounds",
            "Qt port: Launch Services section reverted to side-by-side tiles without scroll area; Everything tile uses gold border (not gold fill) matching the Tkinter version",
            "Qt port: SYSTEMS section is now fixed-height with no scroll bar — start/stop/restart buttons always visible",
            "Qt port: window opens at minimum required size on first boot (no cropped/scaled elements); user's window size is saved and restored on next launch",
            "Qt port: Tools tab now places Data Viewer and Image Extractor side by side instead of stacked vertically",
            "Qt port: theme selection moved from header to Settings tab",
            "Qt port: header now shows title and subtitle as separate styled elements (subtitle is smaller, muted, positioned below title)",
            "Qt port: Launch Everything tile no longer vertically compressed — fixed 120px height like the Tkinter version",
        }),
        ("v0.7.14b (beta)", new[]
        {
            "Matrix easter egg fixed: black cover now stays ABOVE the UI during rain (was lowered below it, exposing the old theme during the theme switch); theme change is fully hidden behind the black + falling letters",
            "Matrix rain letters now mutate as they fall (~15% chance per column per frame to change a character) — restores the classic Matrix shimmer instead of static letters",
            "Matrix rain performance: columns every 10px (was 8px), visibility tracking avoids redundant itemconfigure calls, fill colors only updated during outro fade (not every rain frame)",
        }),
        ("v0.7.14a (beta)", new[]
        {
            "Split the 4100-line ui.py monolith into 6 focused modules: ui_themes.py, ui_draw.py, ui_widgets.py, ui_window.py, ui_main_panel.py, ui_panels.py — ui.py is now a thin backward-compatible re-export",
            "Matrix easter egg optimized for smoothness: rain letters are pre-created once and updated via coords/itemconfigure (was delete+recreate ~960 items per frame); fades use a stipple overlay (was full draw_ui() redraw per frame); characters are stable per position (was random.choice flicker every frame)",
        }),
        ("v0.7.13e (beta)", new[]
        {
            "Performance: EXR extraction no longer makes the app laggy — vectorized the PNG writer (was a Python row-loop with O(n²) string concat holding the GIL), replaced per-pixel np.power sRGB with a 4096-entry lookup table (~50x faster), float32 instead of float64, GIL yield between files, grid refreshes throttled to 2/second, progress events throttled to 5/second",
        }),
        ("v0.7.13d (beta)", new[]
        {
            "Fixed: empty app window no longer flickers on launch — root is withdrawn immediately after Tk() creation, before LauncherApp initializes",
            "Image Extractor: added format info text — 'Works with CorridorKey Straight FG exports (RGBA, straight alpha). Output: 16-bit sRGB PNGs with alpha preserved.'",
            "Zoomed image viewer: scroll wheel and ← → arrow keys now cycle through images without needing to click away first; works in both Data Viewer and Image Extractor; wraps around at both ends",
        }),
        ("v0.7.13c (beta)", new[]
        {
            "Setup wizard now matches the main app's window chrome: DWM dark title bar (caption/border/text in theme colors), per-theme window alpha transparency, and favicon — all applied via the same code path as the main window",
            "Setup wizard buttons restyled as flat theme-colored buttons with hover color swap (Enter/Leave bindings), matching the canvas button aesthetic; Continue uses the launch role",
        }),
        ("v0.7.13b (beta)", new[]
        {
            "Fixed: main app window no longer flashes white during first-run setup — root stays withdrawn, wizard is a standalone window",
            "Fixed: setup wizard window enlarged (620x580) so all service rows and buttons are visible without cutoff",
            "Reorganized file structure: all Python modules moved into app/ subfolder; root now only has launch.bat, AI_Launcher.py, build_exe.py, requirements.txt — easy to find the launcher",
        }),
        ("v0.7.13a (beta)", new[]
        {
            "New first-run setup wizard: when service .bat paths are missing, a themed dialog appears before the main UI — browse for each service's .bat file, see found/missing status, or exit; paths save to User_config.txt immediately",
            "Added launch.bat: double-click to start the app with pythonw (no console window); auto-installs dependencies on first run",
            "Added build_exe.py: builds a standalone AIWorkflowCenter.exe via PyInstaller (pip install pyinstaller && python build_exe.py) for distribution to PCs without Python",
        }),
        ("v0.7.12d (beta)", new[]
        {
            "Fixed: 16-bit RGBA PNG writing — Pillow/imageio cannot handle 16-bit RGBA, replaced with a built-in PNG writer (struct + zlib) that writes proper 16-bit RGB/RGBA PNGs directly; imageio dependency removed",
        }),
        ("v0.7.12c (beta)", new[]
        {
            "Fixed: EXR extraction now reads and preserves the alpha channel — CorridorKey exports Straight FG (foreground with straight/unpremultiplied alpha), output PNGs are now RGBA when alpha is present",
            "Added channel diagnostics to crash.log: every EXR extraction now logs the available channel names for debugging",
        }),
        ("v0.7.12b (beta)", new[]
        {
            "Fixed: EXR extraction errors are now logged to Logs/Crash_logs/crash.log with full traceback, and the actual error message is shown in the extraction results instead of a silent failure",
        }),
        ("v0.7.12a (beta)", new[]
        {
            "Image Extractor now converts EXR to 16-bit sRGB PNGs entirely in Python using OpenEXR + numpy + imageio — no external tools required",
            "Removed the external converter path picker from Settings; the Image Extractor works out of the box after installing dependencies",
            "New dependencies in requirements.txt: OpenEXR, numpy, imageio (install with: pip install -r requirements.txt)",
        }),
        ("v0.7.11a (beta)", new[]
        {
            "Service .bat paths are now auto-detected on first boot: scans %USERPROFILE% and C:/D:/E:/ roots for llama.cpp, OpenWebUI and ComfyUI in their default install locations, instead of hardcoded C:\\DEV\\AI_Generation paths",
            "Drag & drop rebuilt on tkinterdnd2 (new dependency, see requirements.txt): replaces ~150 lines of raw Win32 WM_DROPFILES window subclassing with ~30 lines; drops now work reliably with window transparency and survive widget redraws",
            "Added .gitignore: excludes Logs/, IMG_outputs/, Config/User_config.txt, Python cache files and IDE/OS artifacts",
            "Added requirements.txt for pip dependency management",
            "Better error message when a service .bat path is not configured: directs the user to Settings → Service paths",
        }),
        ("v0.7.10d (beta)", new[]
        {
            "Change log backfilled retroactively: the archived single-file versions (v2.2 up to v6.5b) were diffed pairwise and their changes are now logged below as '(retro)' entries",
        }),
        ("v0.7.10c (beta)", new[]
        {
            "Galaxy theme removed from the desktop app on request (the webpage keeps it, where the CSS gradient background and border look right)",
        }),
        ("v0.7.10b (beta)", new[]
        {
            "Galaxy theme: window alpha lowered to 0.75 so the gradient window is clearly see-through (re-applied on every redraw so it can never drift), and the gradient container border slimmed to a 2px edge",
            "Webpage: Settings now lists every LAN address of the PC (192.168.x.x first) so a phone can use the right one; log hint added about the Windows Firewall; the page shows its own full URL in the footer",
        }),
        ("v0.7.10a (beta)", new[]
        {
            "Galaxy theme: window alpha lowered so the multi-colour gradient visibly blends with the desktop, and the gradient container border is now a thin 3px multi-colour edge (border_stops) instead of a thick band",
            "New square globe button in the top button row (left of the scissors), visible only while the webpage is on; it opens the webpage in the default browser",
            "Webpage: theme choice is local to the page now (no longer changes the desktop app); RAM shown in GB; per-service buttons start/stop/restart only that one service, with separate Launch LLM Stack / Launch ComfyUI buttons; log viewer split into service logs and a separate Launcher activity view; wrench button top-right opens a floating panel with the theme picker and credits; shorter 8-character access token",
            "Launcher Activity log is written to disk live (flushed per line) so the webpage activity view and stop/start messages appear immediately; service processes are started with PYTHONUNBUFFERED=1 so their log output reaches the log file right away",
            "Leak fixes: web job registry capped, EXR upload staging folders removed after extraction, old media uploads pruned, stale drag&drop wndproc registrations cleaned up on each redraw",
        }),
        ("v0.7.9a (beta)", new[]
        {
            "Optional webpage interface (new web_server.py), toggled with the Webpage button in Settings: open the shown URL from any phone, tablet or PC on the network; the page is responsive and mirrors all desktop themes (including a Matrix rain effect)",
            "Webpage can start/stop/restart services, tail the logs, run commands and upload media/EXR files (Data Viewer + Image Extractor with preview grid); services started from the webpage never open a browser page on the PC (AI_WORKFLOW_NO_BROWSER env var for the .bat + any opened window is closed again)",
            "Galaxy theme redone: one smooth multi-colour background gradient (bg_stops) with gradient container borders, no separate glow blobs",
            "Drag & drop: the drop target is now registered on the canvas AND every embedded widget window (log boxes, menus, grid), re-registered after each redraw, so drops and the drop cursor work again even with window transparency",
        }),
        ("v0.7.8a (beta)", new[]
        {
            "Log Viewer has its own side panel now, with a dedicated square button between the scissors and wrench buttons; the Extra panel keeps Settings and Change log",
            "New 'Galaxy' theme at the top of the theme dropdown (above Matrix): deep space purple with a vibrant pink/purple/orange/blue gradient background and glows",
            "Window transparency is back on every theme (per-theme alpha); drag & drop keeps working because the drop target is now also registered on the canvas child window",
            "Fixed: the Data Viewer zoom no longer leaves the metadata text floating above the zoomed image (embedded text windows are hidden while zoomed)",
        }),
        ("v0.7.7a (beta)", new[]
        {
            "Data Viewer: click the preview image to zoom it to fill the side panel; click anywhere to go back (same as the Image Extractor grid)",
            "Streaming updates refresh in place instead of redrawing the whole window per finished file (extractor grid, Data Viewer results), which also stops per-image drag & drop error spam in the log",
            "Drag & drop: window-proc pointers now use proper 64-bit ctypes signatures, and a drop error is reported in the log at most once instead of on every occurrence",
        }),
        ("v0.7.6a (beta)", new[]
        {
            "Image Extractor: converted PNGs now appear in the preview grid one by one as each file finishes, instead of all at once at the end",
            "Image Extractor: click a preview thumbnail to zoom it to fill the side panel; click anywhere to go back to the grid",
            "Fixed: the Extract button and the Data Viewer file dropdown no longer touch the right wall of their container (12px inset)",
        }),
        ("v0.7.5b (beta)", new[]
        {
            "Image Extractor grid: partially visible thumbnails are now clipped exactly at the container edge instead of being hidden entirely, and the grid uses the same themed scrollbar as the log viewers",
            "Settings tab: group buttons no longer clip outside their section containers (160px wide, 12px inset on both sides), and there is more space between the path list and the commands/hotkeys",
            "Side panel content uses the same outer margin as the main panel, so the panel has less left/right padding and matches the main panel",
        }),
        ("v0.7.5a (beta)", new[]
        {
            "Settings tab: buttons are grouped by relevance in section containers (Appearance, Service paths, Actions) with a caption and space between the groups",
            "Side panel aligned with the main panel: panel title/subtitle match the main header, tab buttons start at the top of the Launch Services box, and every tab's content ends at the bottom of the Launcher Activity box (log controls, change log, data viewer results, extractor preview grid)",
            "Image Extractor grid: thumbnails that would cross the container edge are no longer drawn, so more than 6 images never clip outside the container",
            "Drag & drop: the drop target is now also registered on the Tk client window (the window actually under the mouse) using the 64-bit-safe window-proc API, and drop errors are logged; the window stays opaque so Windows accepts drops",
            "Settings commands/hotkeys: the explanation text is removed, only the Commands: and Hotkeys: titles remain",
            "Double-click copy fixed: <Double-Button-1> is bound explicitly (event.num is the button number in Tk, so the old num==2 check never fired on a double-click); any canvas text can be copied again",
        }),
        ("v0.7.4a (beta)", new[]
        {
            "Drag & drop works again: the main window is now fully opaque, because a non-1.0 window alpha makes the window layered on Windows and layered windows never receive drops; every dropped item is now enumerated and either used or reported",
            "Dropped but unused items (unsupported file type, extra folders, missing paths) are reported in the Launcher Activity log and in the status line of the tool tab; a startup check logs if drop registration failed",
            "Dropping several media files at once loads them all into the Data Viewer; a dropdown on the file row switches between them",
            "Side panel tabs now have a divider line and more space below them, so tab buttons and the content below can no longer be mixed up",
            "Settings tab: commands and hotkeys sit side by side in two columns, one entry per line",
            "The matrix theme now switches the UI colors only once its fade-to-black is fully completed",
            "Hover tooltips are hidden while the matrix effect is playing",
            "Data Viewer shows a preview of the loaded image to the right of the metadata text (videos get no preview)",
            "Image Extractor shows the PNGs of the latest run in a scrollable grid (3 per row, mouse wheel) under the status line",
            "The stop (x) button in the Systems rows is vertically centered again (1px glyph nudge)",
        }),
        ("v0.7.3a (beta)", new[]
        {
            "Switching between the Extra's and Tools side panels no longer closes the first panel with a jump before opening the second; the window width only animates when a panel actually opens or closes",
            "Side panels expand/retract more smoothly (20 animation steps)",
            "Settings tab buttons follow the tab-button structure again: rows of at most 3 buttons (164px), with the current paths listed underneath the buttons and without explanation comments",
            "Light theme: the launch tiles, the play buttons in the Systems rows, the log dropdown, the Send button and the Extract button are inline with the other buttons again; blue is only used for the selected tab / open panel",
            "Image Extractor tab: the explanation box and the 'PNGs are saved to…' line are removed",
            "The Extract button no longer touches the right border; it has the same 24px padding as the Browse button on the left",
            "Every button now has a hover tooltip",
            "Double-click any text on the canvas (status, version, buttons…) to copy it to the clipboard; the log boxes are real text widgets and stay selectable as before",
        }),
        ("v0.7.2a (beta)", new[]
        {
            "Settings tab: the path buttons (llama Path, OpenWebUI Path, ComfyUI Path) and the action buttons (Open Logs, Kill all services, Restart Launcher, Exit Launcher) are now rows of buttons side by side instead of one long list; the current paths are listed underneath the path buttons",
            "Hover explanations are now small popup windows instead of floating canvas text, so they stay readable in every theme",
            "Drag & drop from Explorer now also attaches while the window is still starting up (the drop target is enabled as soon as the window is mapped)",
            "Light theme: the launch buttons (LLM stack, ComfyUI, Everything, active tab) are a soft tint with dark text instead of full blue, inline with the other buttons; Open Logs, Restart Launcher and Exit Launcher now match the other Settings buttons",
            "Every log/results box and its scrollbar now use the same padding throughout the program",
            "Fixed: the version footer and the copyright now sit on the same baseline",
            "Side panels expand and retract more smoothly (more animation steps, lighter per-step resize)",
        }),
        ("v0.7.1a (beta)", new[]
        {
            "Settings tab: you can now pick your own .bat files for the llama server, OpenWebUI and ComfyUI; the current paths stay the defaults. Button explanations moved to hover tooltips, and the chosen paths show next to the buttons",
            "All preferences now live in Config\\User_config.txt (theme, tile mode, paths); Config\\System_config.txt mirrors the defaults and User_config.txt takes priority over it",
            "Tools panel: both drop boxes accept drag & drop from Explorer (Windows) — drop a media file for the Data Viewer or a folder for the Image Extractor; the Image Extractor no longer has its own log box, everything feeds the Launcher Activity live tail; both tool boxes now line up with the bottom of the Launcher Activity section",
            "The resizable-window mode is removed for now",
            "Fixed: opening/closing a side panel no longer re-shows the loading popup during the slide animation",
            "Fixed: the version footer is below the Launcher Activity section again, inline with the copyright",
            "Fixed: the scissors button icon now points diagonally like the wrench",
            "Fixed: the hotkey list explains that F1-F5 start/stop their services, and there is space between it and the credits",
            "ComfyUI usage now shows GPU before CPU/RAM so the columns read consistently",
            "Matrix easter egg: falling letters that have left the window are destroyed instead of piling up",
        }),
        ("v0.7.0a (beta)", new[]
        {
            "Renamed to AI Workflow Center, server monitoring & data extraction; the version v0.7.0a (beta) shows in the window title bar, the header, the footer and this change log",
            "The single launcher script is split into modules beside AI_Launcher.py (config, themes, log handler, services, UI widgets, panels, tools backend)",
            "New Tools panel (scissors button next to the Extra's wrench, only one side panel open at a time): Data Viewer reads the AI metadata (prompts, seed, checkpoint, LoRAs, CFG, size) of the latest PNG/JPEG/WebP/GIF/MP4/MOV; Image Extractor converts every .exr in a chosen folder to PNGs in IMG_outputs\\# with a Success/Failed status",
            "Both tools report progress in the Launcher Activity live tail and through the loading popup",
            "New Window: Resizable toggle in Settings: grow the window up to 1080px wide, content stays centered, and the activity live tail stretches to the bottom",
            "Crash logs moved to Logs\\Crash_logs, separate from Active_logs and Backup_logs",
            "Fixed: scrollbar thumbs now reach the very bottom of the trough",
            "Fixed: the Launcher Activity live tail no longer scrolls back to the top when a side panel opens or closes",
            "Fixed: minimizing now reliably hides the window to the system tray",
            "Fixed: the command input placeholder no longer touches the left border",
        }),
        ("v0.6.22d (beta)", new[]
        {
            "The launcher is now marked as beta software: v0.6.22d (beta), shown in the window title bar, the canvas header, the footer and this change log",
            "Fresh installs now default to the text launch tiles (LLM / imgGen / Both); the SVG icons are one click away via the Tiles toggle in Settings",
            "F-key hotkeys: F1 llama server on/off, F2 OpenWebUI on/off, F3 LLM stack on/off, F4 ComfyUI on/off, F5 everything on/off, F6 restart launcher",
            "Fixed: the Launcher Activity log box was drawn past the bottom of its container, so the live tail clipped outside the panel",
            "Fixed: the CPU/RAM/GPU and uptime columns no longer flash empty on redraws (Extra's panel toggle, tab switches, dropdown menus, service changes)",
            "The live-tail pause button is now a small square pause/play button at the left of the Log Viewer command input bar",
        }),
        ("v6.22c", new[]
        {
            "Fixed another startup crash on Windows: the GUID struct was defined inside TrayIcon, but nested class bodies cannot see enclosing class names (NameError at import); GUID now lives at module level",
        }),
        ("v6.22b", new[]
        {
            "Fixed a startup crash on Windows: ctypes.wintypes has no GUID attribute on every Python build, which killed the launcher at import; TrayIcon now defines its own GUID struct (NOTIFYICONDATAW layout verified: 976 bytes on x64)",
        }),
        ("v6.22a", new[]
        {
            "Settings tab: a 'Tiles' toggle switches the launch tiles between the SVG icons and text labels (LLM / imgGen / Both); the choice is saved in Config/tile_mode.txt",
            "Margins truly unified now: 20px from the window edge, 16px inside a section box, 20px between sections, on every side",
            "The golden border of the Launch-both tile is now 1px, as sleek as every other border",
            "The Log Viewer dropdown menu measures its real height, so no empty strip is left under the last entry",
            "The play / restart / stop mini buttons moved to the right of the status text in the Systems section",
            "System Status renamed to Systems, with column headers: Usage, Uptime, Status, Options",
            "No more bullet dots in front of the service names",
            "Per-service CPU / RAM (and GPU for ComfyUI) usage, shown left of the uptime counters",
            "Matrix easter egg: the tile icons now fade with the panel instead of flashing at the end of the fade",
            "Settings tab: new 'Open Logs' button (opens the Logs folder) and 'Restart Launcher' button; 'Exit program' renamed to 'Exit Launcher'",
            "Logs moved one level deeper: Logs/Active_logs and Logs/Backup_logs",
            "Log Viewer: error lines are highlighted, and a pause/resume button under the input bar freezes the live tail",
            "Minimizing the window now hides it to the system tray instead of the taskbar (left-click the tray icon to restore)",
        }),
        ("v6.21a", new[]
        {
            "Launch tiles now fill the Launch Services box horizontally (180x128, 12px gaps); the Launch-both tile has the same background as the other tiles with a golden border",
            "All sections (Launch Services, System Status, Launcher Activity) now share the same margins: 28px outer, 20px inner, 20px between sections",
            "Tile icons are larger (112px) and rendered at 8x supersampling with a cached alpha channel, so they are smoother and theme recolors stay instant",
            "Fixed: the tile buttons flashed during the Matrix easter egg (the icons were re-rasterized per fade color on every frame; they are now hidden while the egg fades)",
            "The Launcher Activity log is exported to Backup_logs when the program closes (archived as launcher-activity_0001.log etc.)",
        }),
        ("v6.20a", new[]
        {
            "The window is fixed-size again; the resizable-window experiment is reverted",
            "Launch tiles are much larger now (132x132, spread across the whole Launch Services box); System Status moved down and Launcher Activity shrank to make room",
            "SVG tile icons are now rasterized with 4x supersampling into an anti-aliased PNG image, so they render smooth instead of pixellated, and are re-rendered in the current theme color on every redraw",
            "All themes have a slight window transparency again (alpha 0.97; Light stays at 0.90)",
            "Matrix easter egg outro: the letters keep falling while they fade out with the black",
        }),
        ("v6.19a", new[]
        {
            "Launch tiles are true squares now (84x84, centered in the Launch Services box) and the SVG icons actually fill them: the icon parser now handles transform attributes and <use>/<defs> references, which the Material-style 512-viewBox SVGs need to render at full size",
            "The Extra button's ✕ and the status rows' ▶ play glyph are drawn in the themed muted color like the wrench instead of hardcoded white",
            "Matrix easter egg outro fixed: the rain freezes and fades out together with the black, so the ending no longer stutters and no letters fall after the black has faded out",
            "All themes except Light are now fully opaque (window alpha 1.0); Light keeps its semi-transparent look",
        }),
        ("v6.18a", new[]
        {
            "Launch Services buttons are now bigger square tiles showing your SVG icons from the Icons folder (icon-message-circle.svg, icon-palette.svg, icon-sparkles.svg), drawn on the canvas in theme colors; Launcher Activity gave up some height for the tiles and the System Status box is a few px shorter at the bottom",
            "Settings tab buttons (theme dropdown, Kill all services, Exit program) are now the same size as the tab buttons above them",
            "The copyright line is drawn after the Extra panel, so it shows in the bottom-right corner of the expanded panel instead of vanishing behind it",
            "The play glyph in the status rows is smaller now, matching the stop (×) and recycle (⟳) glyphs",
            "Matrix easter egg: about a third fewer letters, spread out over time (varied speeds and head starts); some fade out before reaching the bottom",
            "The selected theme is saved to Config/theme.txt and restored during the startup loading popup",
            "The window is now resizable; the current size is the minimum size",
        }),
        ("v6.17a", new[]
        {
            "Extra's button shows an ✕ while the panel is open and turns back into the wrench when closed",
            "Matrix easter egg: the theme switches to Matrix only once the fade-to-black is fully opaque (in the middle of the transition, so it can be seen switching), and the falling letters are twice as dense",
            "Theme dropdown: no more empty strip under Matrix; the menu height is measured from its real content",
            "Scrollbars are drawn on the canvas in theme colors now (the classic tk.Scrollbar rendered pure white on some Windows/Tk builds); click the trough to page, drag the thumb to scroll",
            "The copyright line slides to the right edge when the Extra panel opens",
            "Voilet Respawn theme is a little less transparent (window alpha 0.98)",
            "System Status moved below Launch Services; every service row has a mini play (▶) / stop (×) square button left of its status text, plus a recycle (⟳) restart button while running, each with its own launch/stop/restart popup",
        }),
        ("v6.16a", new[]
        {
            "Fixed: the Extra's wrench button never appeared — the copyright line used time.localtime().year (struct_time has no .year), so draw_ui aborted with an AttributeError right before the button was drawn; scheduled-callback exceptions now also land in Active_logs/crash.log instead of vanishing under pythonw",
            "Window and popup title bars now use Icons/favicon.ico as the window icon (icon-code PNGs as fallback)",
        }),
        ("v6.15a", new[]
        {
            "Fixed: the Extra's wrench button and bottom bar disappeared — tk.Scrollbar has no -activeforeground option, and that TclError aborted draw_ui halfway",
            "Main window now opens centered on the screen (work area, so above the taskbar)",
            "Browser pages opened by the service .bat files (127.0.0.1:8188 / localhost:8080) are centered on the screen a few seconds after the service is ready",
            "Launcher activity shows a welcome line when the main panel is revealed",
            "Log Viewer dropdown now defaults to the most recently booted service (ComfyUI over OpenWebUI over llama server)",
            "New: per-service uptime next to each status row (e.g. 'up 3m 12s'), refreshed every 500ms",
        }),
        ("v6.14a", new[]
        {
            "Window title bar is painted in the theme colors (caption, text, border) via the Windows DWM attributes",
            "Startup: the whole window stays hidden until the loading popup has fully closed; a 45s safety net reveals it if the scan never finishes",
            "Popups are more transparent now (85% of the window alpha) so they don't dominate your content",
            "Bottom bar: version text moved to the bottom-left; bottom-right shows 'Copyright © <current year> Studio Hylke' with a dynamic year",
            "New theme 'Voilet Respawn' (dark purple), listed above Matrix in the theme dropdown; theme names are capitalized labels now",
            "Bloodmoon theme is darker and more red",
            "Matrix easter egg: dropdown menu, log viewer, live tail and scrollbars stay hidden during the whole fade-to-black and rain",
            "Themed scrollbars added on the right edge of the launcher activity log, the Log Viewer tail and the Change log",
            "Theme hint next to the dropdown shortened to 'Pick a theme: Dark, Light & more available'",
        }),
        ("v6.13a", new[]
        {
            "Matrix easter egg reworked: a quick fade to black first, then the green letter rain on black, then a fade out into the matrix-themed panel; any click skips the effect",
            "Popups now sit just above the Windows taskbar (bottom-right of the desktop work area) instead of over it",
            "Dark theme is graphite with a subtle blue tint again, less blue than the old dark blue",
        }),
        ("v6.12c", new[]
        {
            "Fixed freeze when stopping a service: slow taskkill/PID-scan work no longer runs under the process lock, so the UI thread never blocks; a slow shutdown no longer reports a false 'check the log' error",
            "Matrix easter egg: letters fall over the current theme with a fading background (no instant black), capped at 3 seconds",
            "Theme transparency tuned: bloodmoon/matrix 0.95, medieval 0.96, dark 0.985, light 0.90",
            "Dark theme is graphite gray now instead of dark blue",
            "Popups appear at the bottom-right corner of the desktop screen, not the window",
        }),
        ("v6.12b", new[]
        {
            "Settings theme selector is now a dropdown listing all five themes (with the current one marked), no more blind cycling",
            "Bloodmoon and Matrix themes are now fully opaque (window alpha 1.0)",
            "Popup windows get real rounded corners via a transparent window background, so the square window corners no longer show",
            "Matrix easter egg: much denser rain over the whole visible panel, hard-capped at 5 seconds; the theme switches only after full coverage",
        }),
        ("v6.12a", new[]
        {
            "New themes: Medieval (dark brown), Bloodmoon (dark red) and Matrix (black & green); the theme button cycles through all five",
            "Matrix theme easter egg: classic green falling letters fill the window top-to-bottom, then the Matrix theme stays; switching theme cancels it instantly",
            "Popups stay put when you move the main window; they are placed once at the bottom-right corner and only re-anchor when the window is resized (Extra panel)",
        }),
        ("v6.11a", new[]
        {
            "Startup loading popup now advances after every service it has checked (per-service progress % and 'checked X (n/3)' step text)",
            "Note: popups are separate windows but stay anchored to the main window's bottom-right corner on purpose (they follow moves/resizes)",
        }),
        ("v6.10a", new[]
        {
            "Progress popups are now real separate popup windows at the bottom-right of the window (with a margin), sliding up/down while growing/shrinking",
            "Fail-safe text shortened to one line: 'Kill switch: checks and kills all services'",
            "Credits simplified to: Clanker / Clanker Supervisor: Hylke",
            "Extra's tab buttons and log dropdown now span the full content width, lining up with the log viewer, send button and version text",
            "Extra button icon changed from the cogwheel glyph to a wrench",
        }),
        ("v6.9a", new[]
        {
            "Stop buttons always show the 'Stopping...' popup first; the stop itself starts about a second later so the feedback is always visible",
            "Window title bar shows only 'Server Control Center v...' (the subtitle stays inside the main panel)",
            "Startup loading popup fully closes before the main panel becomes visible",
            "Settings tab: Credits section added (Clanker, Clanker supervisor Hylke); shorter fail-safe text that fits beside the Kill all button",
            "Fixed: 'LIVE TAIL' label no longer overlaps the version text in the Extra panel",
        }),
        ("v6.8a", new[]
        {
            "Startup: main panel stays hidden behind the loading popup until the running-services check is done",
            "Extra button is now a small square cogwheel; panel slides out/in",
            "New 'Change log' tab in the Extra panel (this list); popups grow/shrink",
            "Settings tab reformatted; fail-safe text next to its button; Exit program button added",
            "Version text moves into the Extra panel while it is open",
        }),
        ("v6.7a", new[]
        {
            "Launcher folder is now its own program folder; logs live in Active_logs and are archived to Backup_logs on exit (crash_0001.log …)",
            "Startup loading popup while checking for already-running services (command line + HTTP port)",
            "Adopted services are tracked by PID: buttons show Running and can stop them",
            "Fixed: ComfyUI stuck in 'Starting' after stopping the LLM stack (stale cancel event) — this also unblocked the fail-safe",
            "Fixed: fail-safe 'Kill all services' no longer blocked by the busy state",
            "Stop buttons show a popup and log 'stopped' when done; launcher no longer opens a second browser tab",
            "Light mode is semi-transparent blue; dropdown renders above the log viewer; version in one place (WINDOW_TITLE)",
        }),
        ("v6.6b", new[]
        {
            "Fixed: launching ComfyUI after a stop left it 'Starting' forever and locked every action as busy",
            "Fail-safe kill always allowed, even mid-start/stop",
            "Safety net: services stuck in 'Starting' past their readiness timeout are force-resolved",
        }),
        ("v6.6a", new[]
        {
            "Fixed: startup scan no longer matches its own PowerShell query (false 'all running')",
            "Window title 'Server Control Center, Local AI Edition'; single WINDOW_TITLE drives title, header and footer version",
            "Loading bar hides as soon as OpenWebUI validates; log dropdown renders above the log viewer (window item)",
        }),
        ("v6.5c", new[]
        {
            "Removed the repeating watchdog thread (source of native crashes under pythonw)",
            "Canvas hit-testing instead of tag_bind; popup progress bar; startup adoption of running services",
        }),
        ("v6.5b (retro)", new[]
        {
            "Embedded widget windows (log tail, command input) are detached from the canvas before being destroyed, fixing a native access violation on redraw",
            "ComfyUI startup now waits for HTTP readiness at 127.0.0.1:8188 and reports ready/exited/timeout in the activity log",
            "Main panel split into LAUNCH SERVICES and LAUNCHER ACTIVITY sections",
        }),
        ("v6.5a (retro)", new[]
        {
            "Launch progress bar: start/update/hide_progress, lingering 8 seconds after a confirmed launch",
            "Log-source dropdown in the activity panel to pick which service log is tailed",
        }),
        ("v6.5 (retro)", new[]
        {
            "LAUNCH CONTROLS section with Launch LLM Stack / Launch ComfyUI / Launch both buttons",
            "Window resize is size-only now (no +x/+y from winfo), fixing the window jumping back to the primary monitor on negative-x displays",
        }),
        ("v5-stable (retro, snapshot)", new[]
        {
            "Stable snapshot of the v3 line: AI Workflow branding, Launch Everything / Stop Everything buttons, dark semi-transparent and light theme toggle",
        }),
        ("v6.4 (retro)", new[]
        {
            "Hover/click moved to canvas-level hit-testing (button_at + motion/press/release handlers) instead of per-item tag_bind, fixing stale bindings after a redraw and a native crash from itemconfigure on deleted items",
        }),
        ("v6.3-classic (retro, side branch)", new[]
        {
            "Text-tile variant with Launch Everything / Stop Everything labels",
        }),
        ("v6.3 (retro)", new[]
        {
            "Fixed an infinite hover->draw->event repaint storm: canvas items under the pointer are never moved/raised with coords()/tag_raise()",
        }),
        ("v6.2 (retro)", new[]
        {
            "Button action failures are logged to crash.log instead of vanishing silently under pythonw",
        }),
        ("v6.1 / v6 (retro)", new[]
        {
            "Crash guard around canvas redraws (_closed flag + guarded _draw wrapper)",
        }),
        ("v5.6 (retro)", new[]
        {
            "Window title shows the live version string",
        }),
        ("v5.5 (retro)", new[]
        {
            "Watchdog startup logged to crash.log",
        }),
        ("v5.4 (retro)", new[]
        {
            "Internal cleanup pass, no user-facing change",
        }),
        ("v5.3 (retro)", new[]
        {
            "Global excepthook writes uncaught exceptions to crash.log",
        }),
        ("v5.2 (retro)", new[]
        {
            "safe_after scheduling helper + _closed guard, so callbacks firing after the window closed can no longer touch Tk",
        }),
        ("v5.1 (retro)", new[]
        {
            "Per-service status colours (starting/running/stopped) in the systems list",
            "Idle launch buttons drawn outline-only with coloured text, no filler",
        }),
        ("v3.1 (retro)", new[]
        {
            "Renamed to AI Control Center; launcher crash log (launcher_crash.log)",
            "Size-only window geometry: re-applying +x/+y no longer fights the window manager while dragging",
            "'Launch both' button; dark semi-transparent and light themes",
            "Cooldown work is marshalled to the UI thread instead of touching Tk from the worker thread",
        }),
        ("v3.0 (retro)", new[]
        {
            "Already-running services are adopted by matching process command lines (llama-server, OpenWebUI, ComfyUI_windows_portable/run_nvidia_gpu.bat) instead of only tracking self-started PIDs",
            "Theme palettes with launch/gold/danger button roles; per-service status rows",
        }),
        ("v2.4 (retro)", new[]
        {
            "Starting/stopping states with a busy guard and a cooldown between actions",
            "Per-button Starting…/Stopping… feedback; Stop LLM Stack / Stop ComfyUI buttons",
        }),
        ("v2.3 (retro)", new[]
        {
            "Live server log panel: tail the selected process, with auto-scroll",
            "Open logs / Close logs buttons; Launch LLM Stack / Launch ComfyUI / Launch Everything buttons",
            "LAUNCHER ACTIVITY + LIVE TAIL panel layout",
        }),
        ("v2.2 (retro, baseline)", new[]
        {
            "First archived version: start/stop the llama server, OpenWebUI and ComfyUI via their .bat files, with process-tree stop",
            "Dark/light mode toggle, activity log with a 'Check log' button",
        }),
    };
}
