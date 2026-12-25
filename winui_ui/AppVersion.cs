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
    public const string Version = "v0.9.0a (beta)";
    public const string TitleBarText = "AI Workflow Center " + Version;

    /// <summary>Newest first, same order as the Python CHANGELOG.</summary>
    public static readonly (string Version, string[] Entries)[] Changelog =
    {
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
    };
}
