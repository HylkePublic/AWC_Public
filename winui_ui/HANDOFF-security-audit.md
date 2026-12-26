# Handoff — Security & Code-Quality Audit Agent (READ-ONLY until green light)

> **HARD RULE — READ ONLY.** Do not modify, create, delete, or rename any file in the
> repository. Do not commit, push, or stage anything. Do not change any code, XAML,
> config, or batch files. Your job is to **find, test, report, and propose** — nothing
> else — until the user (Hylke) explicitly gives the green light for a specific fix or
> batch of fixes. Even test artifacts (screenshots, logs, scripts) must be written
> OUTSIDE the repo (use `%TEMP%` or
> `C:\Users\USER\AppData\Roaming\le-chat-desktop\code-attachments\cd50f14a-8b4b-4edc-8de5-7797a4b6b564\`).
> When in doubt whether an action is a "change": don't do it, ask.

## Mission

Audit the **latest WinUI 3 version** of the AI Workflow Center for:

1. **Cybersecurity issues** — injection, unsafe process/script launching, elevation
   risk, network exposure, untrusted-input parsing, secrets, file-handling risks.
2. **Bugs and leaks** — event-handler leaks, timer leaks, handle/process leaks,
   race conditions, stale state, error paths that silently swallow failures.
3. **Duplication and redundancy** — repeated logic, copied color/glyph tables,
   duplicated styles, dead code, unused settings, anything not needed anymore.
4. **Performance** — unnecessary process spawns, polling overhead, redundant work
   on UI threads.
5. **Anything else not needed** for the current WinUI version (leftovers from
   earlier iterations, dead settings, orphaned resources).

**Goal: quality-optimized code.** Every finding must end in a concrete proposal,
not just a complaint.

## Target

- **Repo:** `C:\DEV\Custom Programs\AI Workflow Center` (Git Bash:
  `/c/DEV/Custom Programs/AI Workflow Center`)
- **In scope:** `winui_ui/` on branch `vibe/winui3-topbar-layout`, current version
  **v0.10.3b** (see `winui_ui/AppVersion.cs`). Read `winui_ui/HANDOFF.md` first —
  it contains the full architecture map, build/run/verify conventions, and lessons
  learned. Do not repeat what it already documents as intentional.
- **Out of scope unless the user says otherwise:** `python/`, `qt_ui/`, tkinter
  versions, the old stable branch `vibe/winui3-concept-17d8db`, and the
  version-compare launcher outside the repo. Mention them only as observations.
- The app: a local launcher/controller for 4 AI services (llama.cpp, OpenWebUI,
  ComfyUI, Chatterbox TTS) plus 5 tools (Data Viewer, Image Extractor,
  Diagnostics, Voice Cloning, Voice Isolator), telemetry gauges/graphs, live log
  tails, notifications, GPU clock lock, themes. WinUI 3, .NET 10, unpackaged.

## How to build, run, and test (read-only-safe)

- Build: `taskkill //F //IM AIWorkflowCenter.WinUI.exe` first, then
  `dotnet build winui_ui/AIWorkflowCenter.WinUI.csproj -p:Configuration=Debug -p:Platform=x64`
  — must stay 0 warnings / 0 errors. Building writes to `bin/`/`obj/` only, which
  is allowed (build output, not source).
- Run: `winapp run ./winui_ui/AIWorkflowCenter.WinUI.csproj --arch x64 --devtools off`
  (forward slashes). Never launch the exe in `bin/` directly after a plain build.
- Driving the UI for tests: UI Automation (InvokePattern on buttons,
  ValuePattern.SetValue on the service-log command Edit, then invoke "Send").
  Commands like `status`, `start/stop <service>`, `notify error|warning|info|success`
  work from the Services page command bar. Synthetic mouse clicks do NOT work;
  `SetCursorPos` does fire real hover. Existing test scripts live in the
  code-attachments folder listed above.
- **Service safety:** starting services loads AI models (llama ~16 GB system RAM +
  ~4.5 GB VRAM in middle-path mode; ComfyUI several GB VRAM). The GPU clock lock
  (if its toggles are on) engages an admin scheduled task while services run.
  **Coordinate with the user before starting any service** — they are hands-on and
  may be using the GPU. Prefer testing with services stopped; use `notify ...`
  commands and log-file fixtures for notification/log testing.
- Measuring things: `nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader`,
  process working sets via PowerShell `Get-Process`, app logs in
  `Logs/Active_logs/`.

## What the report must contain

Write the full report to a file OUTSIDE the repo (e.g.
`%TEMP%\awc-audit-report.md` or the code-attachments folder) and summarize it in
chat. **One entry per finding**, each with:

| Field | Required content |
|---|---|
| ID + title | Short, searchable |
| Category | security / bug / leak / duplication / redundancy / performance / dead code |
| Severity | critical / high / medium / low / nit |
| Evidence | exact `file:line` references and what you observed (test output, log lines, screenshots) |
| Impact | what actually goes wrong, for whom, when |
| Proposed fix | the concrete change you would make |
| **Fix risk** | low / medium / high + one-line why (e.g. "touches launch path of all 4 services") |
| **User actions required** | what Hylke must do if this is fixed (none / restart app / re-run admin installer / re-test their bat / re-check a workflow) |
| **Less-intrusive alternative** | mandatory for medium/high risk — the smallest change that gets most of the benefit |
| Status | proposed (default) |

## How to finish your audit turn

1. Present the findings grouped by category, worst first, **briefly** (the user
   hates long technical walls — concrete and short wins).
2. **Ask the user what to fix and what to leave** — per item or in batches, using
   structured questions where possible. For each item surface: fix risk and what
   you need from them. For risky items, offer the less-intrusive alternative as a
   separate option.
3. **Stop there.** Do not start editing. Wait for an explicit green light
   (e.g. "fix 3, 5 and 7", or "green light for the low-risk batch").
4. Only after green light: make the approved changes, keep the build at
   0 warnings / 0 errors, test what you changed, then **ask before committing or
   pushing** (the user pre-authorizes push per batch, never assume it).

## Known leads to verify (not confirmed findings — check them yourself)

- `ConceptDiagnosticBrush` is defined (App.xaml) and set (ThemeCatalog.cs) but
  appears unreferenced anywhere — dead resource?
- `LogTail.IsErrorLine` appears unused.
- Notice kind colors/glyphs look duplicated between `NoticeBanner.xaml.cs` and
  `MainWindow.RebuildBellList`.
- Telemetry sampling appears to spawn `powershell.exe` (Get-CimInstance) and
  `nvidia-smi` every 2 seconds — measure the actual cost.
- Many empty `catch {}` blocks — which ones hide real failures?
- The first-time-setup dialog still uses ContentDialog (separate Windows popup)
  while everything else moved to in-app modals — intentional or leftover?
- The Settings "Hotkeys" card advertises F1–F6 but no hotkeys are registered —
  known gap, do NOT fix without asking; the user knows.
- `TileMode` setting persists but its selector was removed (user chose to keep
  the saved style) — verify whether the remaining plumbing is still needed.
- Security: review `tools/InstallGpuClockTask.ps1` + `tools/GpuClockLock.ps1`
  (admin scheduled task), `RunPowerShellAsync` call sites, argument quoting in
  the python/ffmpeg bridges (`tools/extract_exr.py`, voice tools) with
  user-supplied paths, the PNG metadata parser against malformed files, and
  whether any service is reachable off-localhost (llama's own log warns
  "no API key is set and CORS allows all origins" — it binds 127.0.0.1; verify
  all four).

## User preferences (important for how you communicate)

- Brief, concrete replies. No long explanations unless asked. No emoji.
- Loves being consulted: ask before decisions that change behavior or visuals.
- Blanket permission for read/test commands in this folder — but **never** write
  without the green light (this handoff overrides that for writes).
- Asks before commit/push; direct pushes to `vibe/winui3-topbar-layout`, no PRs.
- Repo is CRLF: any future edit must be followed by `unix2dos` on touched files.
- Commit trailer when eventually committing:
  `Generated by Mistral Vibe.` + `Co-Authored-By: Mistral Vibe <vibe@mistral.ai>`.
- Version scheme: `v<release>.<largeFeature>.<smallerChanges><bugfixLetter>`;
  the user picks the bump for each batch.
