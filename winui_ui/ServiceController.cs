using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.UI.Dispatching;
using Microsoft.UI.Xaml;

namespace AIWorkflowCenter.WinUI;

public sealed record ServiceSpec(
    string Key,
    string Label,
    string LogFile,
    string[] MatchPatterns,
    string[] Urls,
    int TimeoutSeconds);

public sealed record ServiceUsage(double Cpu, double RamPercent, long RamBytes, double? Gpu);

/// <summary>
/// Port of the PySide6 ServiceController: launches/stops/restarts the three
/// local AI services, adopts already-running instances, waits for HTTP
/// readiness, and samples per-service CPU/RAM/GPU usage. All events are
/// raised on the dispatcher thread.
/// </summary>
public sealed class ServiceController : IDisposable
{
    public static readonly ServiceSpec[] Specs =
    {
        new(
            "llama", "llama server", "llama-server.log",
            new[] { "llama server.bat", "llama-server", "llama_server", "llama.exe" },
            new[] { "http://127.0.0.1:1235/health", "http://127.0.0.1:1235/v1/models" },
            600),
        new(
            "openwebui", "OpenWebUI", "openwebui.log",
            new[] { "open-webui", "OpenWebUI", "start-openwebui.bat" },
            new[] { "http://127.0.0.1:8080/" },
            180),
        new(
            "comfy", "ComfyUI", "comfyui.log",
            new[] { "ComfyUI_windows_portable", "run_nvidia_gpu.bat", "ComfyUI\\main.py" },
            new[] { "http://127.0.0.1:8188/" },
            300),
        new(
            "chatterbox", "Chatterbox", "chatterbox.log",
            new[] { "chatterbox_server", "chatterbox-tts-server", "Chatterbox server.bat", "8880" },
            new[] { "http://127.0.0.1:8880/docs" },
            180),
    };

    private const string SampleScript =
        "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine } | " +
        "ForEach-Object { \"$($_.ProcessId)`t$($_.WorkingSetSize)`t" +
        "$([math]::Round(($_.KernelModeTime+$_.UserModeTime)/10000000,3))`t" +
        "$($_.CommandLine)\" }";

    internal static readonly HttpClient Http = new()
    {
        Timeout = TimeSpan.FromSeconds(2)
    };

    private readonly AppSettings _settings;
    private readonly string _logsDirectory;
    private readonly DispatcherQueue _dispatcher;
    private readonly DispatcherTimer _monitorTimer;
    private readonly DispatcherTimer _usageTimer;
    private readonly object _lock = new();
    private readonly Dictionary<string, Process> _processes = new();
    private readonly Dictionary<string, StreamWriter> _logWriters = new();
    private readonly Dictionary<string, CancellationTokenSource> _waitCancels = new();
    private readonly Dictionary<string, string> _status = new();
    private readonly Dictionary<string, DateTime> _statusSince = new();
    private readonly Dictionary<string, (DateTime When, double CpuSeconds)> _lastCpu = new();
    private bool _sampling;
    private DateTime _cooldownUntil = DateTime.MinValue;
    private long _totalRamBytes = -1;

    public event Action<string, string>? StatusChanged;
    public event Action<IReadOnlyDictionary<string, ServiceUsage>>? UsageUpdated;

    /// <summary>UI callback for destructive-action confirmation (Qt style).</summary>
    public Func<string, string, string, Task<bool>>? ConfirmDestructive { get; set; }

    public ServiceController(AppSettings settings, string logsDirectory)
    {
        _settings = settings;
        _logsDirectory = logsDirectory;
        _dispatcher = DispatcherQueue.GetForCurrentThread();
        foreach (var spec in Specs)
        {
            _status[spec.Key] = "stopped";
            _statusSince[spec.Key] = DateTime.UtcNow;
        }
        _monitorTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(500) };
        _monitorTimer.Tick += MonitorTick;
        _usageTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(2) };
        _usageTimer.Tick += UsageTick;
    }

    public static ServiceSpec SpecOf(string key) => Specs.First(spec => spec.Key == key);

    /// <summary>PIDs whose command line matches the service's patterns (diagnostics).</summary>
    public static async Task<List<int>> FindPidsForSpecAsync(string key) =>
        await FindPidsAsync(SpecOf(key).MatchPatterns);

    public static string StatusText(string state) => state switch
    {
        "running" => "Running",
        "starting" => "Starting…",
        "stopping" => "Stopping…",
        "error" => "Check log",
        _ => "Stopped",
    };

    public void Start()
    {
        _monitorTimer.Start();
        _usageTimer.Start();
    }

    public string GetStatus(string key)
    {
        lock (_lock)
        {
            return _status.TryGetValue(key, out var state) ? state : "stopped";
        }
    }

    /// <summary>Marks a start attempt as failed and banners it once.</summary>
    private void FailStart(string key)
    {
        var spec = SpecOf(key);
        SetStatus(key, "error");
        NoticeHub.Show(NoticeKind.Error,
            $"{spec.Label} failed to start — check Active_logs/{spec.LogFile}.", force: true);
    }

    public bool IsRunning(string key) => GetStatus(key) == "running";

    /// <summary>True while any service is booting — used to suppress boot-time log noise.</summary>
    public bool IsAnyStarting
    {
        get
        {
            lock (_lock)
            {
                return _status.Values.Any(state => state == "starting");
            }
        }
    }

    public bool IsBusy
    {
        get
        {
            lock (_lock)
            {
                if (_status.Values.Any(state => state is "starting" or "stopping"))
                {
                    return true;
                }
                return DateTime.UtcNow < _cooldownUntil;
            }
        }
    }

    public TimeSpan GetUptime(string key)
    {
        lock (_lock)
        {
            if (_status.TryGetValue(key, out var state) && state == "running" &&
                _statusSince.TryGetValue(key, out var since))
            {
                var uptime = DateTime.UtcNow - since;
                return uptime < TimeSpan.Zero ? TimeSpan.Zero : uptime;
            }
            return TimeSpan.Zero;
        }
    }

    private void SetStatus(string key, string state)
    {
        void Apply()
        {
            lock (_lock)
            {
                _status[key] = state;
                _statusSince[key] = DateTime.UtcNow;
            }
            StatusChanged?.Invoke(key, state);
        }

        if (_dispatcher.HasThreadAccess)
        {
            Apply();
        }
        else
        {
            _dispatcher.TryEnqueue(Apply);
        }
    }

    private static void Log(string message) => ActivityLog.Write(message);

    // ----- Start -----------------------------------------------------------

    public async Task StartServiceAsync(string key)
    {
        if (IsBusy)
        {
            Log("Another action is in progress; try again shortly.");
            return;
        }
        await StartServiceCoreAsync(key);
    }

    private async Task StartServiceCoreAsync(string key)
    {
        try
        {
            var spec = SpecOf(key);
            var current = GetStatus(key);
            if (current is "running" or "starting")
            {
                Log($"{spec.Label} is already running.");
                return;
            }

            var bat = _settings.GetEffectiveServicePath(key + "_bat");
            if (string.IsNullOrWhiteSpace(bat))
            {
                Log($"{spec.Label} path is not configured. Set it in Settings → Service paths.");
                FailStart(key);
                return;
            }
            if (!ServicePathDetector.IsValidBatchPath(bat))
            {
                Log($"Missing batch file: {bat}");
                FailStart(key);
                return;
            }

            SetStatus(key, "starting");
            Log($"Starting {spec.Label}…");

            Process process;
            try
            {
                Directory.CreateDirectory(_logsDirectory);
                var logPath = Path.Combine(_logsDirectory, spec.LogFile);
                var writer = new StreamWriter(
                    new FileStream(logPath, FileMode.Append, FileAccess.Write, FileShare.ReadWrite))
                { AutoFlush = true };
                writer.WriteLine($"\n--- WinUI Launcher start {DateTime.Now:yyyy-MM-dd HH:mm:ss} ---");
                lock (_lock)
                {
                    CloseWriterLocked(key);
                    _logWriters[key] = writer;
                }

                var startInfo = new ProcessStartInfo
                {
                    FileName = "cmd.exe",
                    WorkingDirectory = Path.GetDirectoryName(bat) ?? _logsDirectory,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                };
                startInfo.ArgumentList.Add("/d");
                startInfo.ArgumentList.Add("/c");
                startInfo.ArgumentList.Add("call");
                startInfo.ArgumentList.Add(bat);
                startInfo.Environment["PYTHONUNBUFFERED"] = "1";
                if (key == "llama" && _settings.LlamaCpuMoe)
                {
                    // Official llama.cpp env var (LLAMA_ARG_CPU_MOE): keeps MoE
                    // expert weights in system RAM, freeing VRAM for other
                    // services. Controlled by the Settings toggle; the bat
                    // file itself is never modified.
                    startInfo.Environment["LLAMA_ARG_CPU_MOE"] = "1";
                }
                process = new Process { StartInfo = startInfo };
                process.OutputDataReceived += (_, e) => SafeWrite(writer, e.Data);
                process.ErrorDataReceived += (_, e) => SafeWrite(writer, e.Data);
                process.Start();
                process.BeginOutputReadLine();
                process.BeginErrorReadLine();
                lock (_lock)
                {
                    _processes[key] = process;
                }
                Log($"Started {spec.Label} (PID {process.Id}).");
                Log($"Log: {logPath}");
            }
            catch (Exception ex)
            {
                Log($"Could not start {spec.Label}: {ex.Message}");
                FailStart(key);
                return;
            }

            var cts = new CancellationTokenSource();
            lock (_lock)
            {
                _waitCancels[key] = cts;
            }
            var result = await WaitForReadyAsync(key, process, cts.Token);
            lock (_lock)
            {
                _waitCancels.Remove(key);
            }

            switch (result)
            {
                case "ready":
                    SetStatus(key, "running");
                    Log($"{spec.Label} is ready.");
                    NoticeHub.Show(NoticeKind.Success, $"{spec.Label} is ready.", force: true);
                    break;
                case "exited":
                    FailStart(key);
                    Log($"{spec.Label} exited during startup. Check Active_logs/{spec.LogFile}.");
                    break;
                case "timeout":
                    SetStatus(key, "running");
                    Log($"{spec.Label} is up but HTTP did not respond within {spec.TimeoutSeconds / 60} minutes; check Active_logs/{spec.LogFile}.");
                    NoticeHub.Show(NoticeKind.Warning,
                        $"{spec.Label} is up but not responding yet — check Active_logs/{spec.LogFile}.", force: true);
                    break;
                case "cancelled":
                    if (GetStatus(key) == "starting")
                    {
                        SetStatus(key, "stopped");
                    }
                    Log($"{spec.Label} startup was cancelled.");
                    break;
            }
        }
        catch (Exception ex)
        {
            Log($"Could not start {SpecOf(key).Label}: {ex.Message}");
            FailStart(key);
        }
    }

    private static void SafeWrite(StreamWriter writer, string? data)
    {
        if (data == null)
        {
            return;
        }
        try
        {
            lock (writer)
            {
                writer.WriteLine(data);
            }
        }
        catch
        {
        }
    }

    private async Task<string> WaitForReadyAsync(string key, Process process, CancellationToken token)
    {
        var spec = SpecOf(key);
        var deadline = DateTime.UtcNow.AddSeconds(spec.TimeoutSeconds);
        while (true)
        {
            if (token.IsCancellationRequested)
            {
                return "cancelled";
            }
            bool exited;
            try
            {
                exited = process.HasExited;
            }
            catch
            {
                exited = true;
            }
            if (exited)
            {
                return "exited";
            }
            foreach (var url in spec.Urls)
            {
                if (await HttpRespondingAsync(url))
                {
                    return "ready";
                }
            }
            if (DateTime.UtcNow >= deadline)
            {
                return "timeout";
            }
            try
            {
                await Task.Delay(2000, token);
            }
            catch (OperationCanceledException)
            {
                return "cancelled";
            }
        }
    }

    public async Task LaunchAllAsync()
    {
        if (IsBusy)
        {
            Log("Another action is in progress; try again shortly.");
            return;
        }
        Log("Launching everything…");
        _ = StartServiceCoreAsync("comfy");
        _ = StartServiceCoreAsync("chatterbox");
        await LaunchLlmStackCoreAsync();
    }

    public async Task LaunchLlmStackAsync()
    {
        if (IsBusy)
        {
            Log("Another action is in progress; try again shortly.");
            return;
        }
        await LaunchLlmStackCoreAsync();
    }

    public async Task StopLlmStackAsync() =>
        await StopServicesAsync(new[] { "llama", "openwebui" }, confirm: true);

    private async Task LaunchLlmStackCoreAsync()
    {
        await StartServiceCoreAsync("llama");
        if (GetStatus("llama") == "running")
        {
            await StartServiceCoreAsync("openwebui");
        }
        else
        {
            Log("OpenWebUI was not started because llama server did not become ready.");
        }
    }

    // ----- Stop ------------------------------------------------------------

    public async Task StopServiceAsync(string key) => await StopServicesAsync(new[] { key }, confirm: true);

    public async Task StopAllAsync() => await StopServicesAsync(Specs.Select(spec => spec.Key).ToArray(), confirm: true);

    /// <summary>Stop and relaunch every service that is currently running or starting.</summary>
    public async Task RestartAllAsync()
    {
        if (IsBusy)
        {
            return;
        }
        var targets = Specs
            .Where(spec => GetStatus(spec.Key) is "running" or "starting")
            .Select(spec => spec.Key)
            .ToArray();
        if (targets.Length == 0)
        {
            Log("No running services to restart.");
            return;
        }
        if (ConfirmDestructive != null)
        {
            var labels = string.Join(", ", targets.Select(key => SpecOf(key).Label));
            var confirmed = await ConfirmDestructive(
                "Restart", labels,
                "This stops and relaunches all running services, terminating matching processes including instances started outside the app.");
            if (!confirmed)
            {
                Log("Restart cancelled.");
                return;
            }
        }
        await StopServicesAsync(targets, confirm: false);
        await LaunchAllAsync();
    }

    public async Task RestartServiceAsync(string key)
    {
        var spec = SpecOf(key);
        if (!IsRunning(key) || IsBusy)
        {
            return;
        }
        if (ConfirmDestructive != null)
        {
            var confirmed = await ConfirmDestructive(
                "Restart", spec.Label,
                "This stops the service and starts it again, terminating matching processes including instances started outside the app.");
            if (!confirmed)
            {
                Log($"Restart cancelled for: {spec.Label}.");
                return;
            }
        }
        await StopServicesAsync(new[] { key }, confirm: false);
        await StartServiceCoreAsync(key);
    }

    private async Task StopServicesAsync(IReadOnlyList<string> keys, bool confirm)
    {
        try
        {
            var targets = keys
                .Where(key => GetStatus(key) is "running" or "starting")
                .ToList();
            if (targets.Count == 0)
            {
                Log("No running services to stop.");
                return;
            }

            var subject = string.Join(", ", targets.Select(key => SpecOf(key).Label));
            if (confirm && ConfirmDestructive != null)
            {
                var confirmed = await ConfirmDestructive(
                    "Stop", subject,
                    "This terminates matching service processes, including instances started outside the app.");
                if (!confirmed)
                {
                    Log($"Stop cancelled for: {subject}.");
                    return;
                }
            }

            foreach (var key in targets)
            {
                SetStatus(key, "stopping");
                CancelWait(key);
            }

            await Task.Run(() =>
            {
                foreach (var key in targets)
                {
                    StopNow(key);
                }
            });

            foreach (var key in targets)
            {
                SetStatus(key, "stopped");
                Log($"{SpecOf(key).Label} stopped.");
            }
            lock (_lock)
            {
                _cooldownUntil = DateTime.UtcNow.AddSeconds(2);
            }
        }
        catch (Exception ex)
        {
            Log($"Could not stop services: {ex.Message}");
        }
    }

    private void CancelWait(string key)
    {
        lock (_lock)
        {
            if (_waitCancels.TryGetValue(key, out var cts))
            {
                try { cts.Cancel(); } catch (Exception ex) { Debug.WriteLine($"CancelWait: {ex.Message}"); }
            }
        }
    }

    /// <summary>Background stop: kill tracked tree, sweep matching PIDs, verify.</summary>
    private void StopNow(string key)
    {
        var spec = SpecOf(key);
        Process? process = null;
        lock (_lock)
        {
            if (_processes.TryGetValue(key, out var tracked))
            {
                process = tracked;
                _processes.Remove(key);
            }
            CloseWriterLocked(key);
        }

        try
        {
            if (process != null)
            {
                bool exited;
                try { exited = process.HasExited; } catch { exited = true; }
                if (!exited)
                {
                    Log($"Stopping {spec.Label} (PID {process.Id})…");
                    TaskKill(process.Id);
                    try { process.WaitForExit(15000); } catch (Exception ex) { Debug.WriteLine($"WaitForExit: {ex.Message}"); }
                }
            }

            // The .bat wrapper often exits right after launching the actual
            // server detached — sweep for remaining matching processes so a
            // next start does not spawn a second instance.
            var pids = FindPidsAsync(spec.MatchPatterns).GetAwaiter().GetResult();
            foreach (var pid in pids)
            {
                TaskKill(pid);
            }
            if (pids.Count > 0)
            {
                Log($"{spec.Label}: killed {pids.Count} remaining process(es).");
            }

            var deadline = DateTime.UtcNow.AddSeconds(10);
            var remaining = FindPidsAsync(spec.MatchPatterns).GetAwaiter().GetResult();
            while (remaining.Count > 0 && DateTime.UtcNow < deadline)
            {
                Thread.Sleep(500);
                remaining = FindPidsAsync(spec.MatchPatterns).GetAwaiter().GetResult();
            }
            if (remaining.Count > 0)
            {
                Log($"Warning: {spec.Label} still has {remaining.Count} process(es) after stop: {string.Join(", ", remaining)}");
            }
        }
        catch (Exception ex)
        {
            Log($"Could not stop {spec.Label}: {ex.Message}");
        }
    }

    public async Task KillAllAsync()
    {
        try
        {
            if (ConfirmDestructive != null)
            {
                var confirmed = await ConfirmDestructive(
                    "Kill all", "all configured services",
                    "This force-terminates every matching service process, including instances started outside the app.");
                if (!confirmed)
                {
                    Log("Kill-all cancelled.");
                    return;
                }
            }

            Log("Fail-safe: scanning for llama / OpenWebUI / ComfyUI processes…");
            var total = 0;
            await Task.Run(async () =>
            {
                foreach (var spec in Specs)
                {
                    CancelWait(spec.Key);
                    var pids = await FindPidsAsync(spec.MatchPatterns);
                    var killed = 0;
                    foreach (var pid in pids)
                    {
                        if (TaskKill(pid))
                        {
                            killed++;
                        }
                    }
                    total += killed;
                    Log(killed > 0
                        ? $"Killed {killed} {spec.Label} process(es)."
                        : $"No running {spec.Label} processes found.");
                }
            });

            lock (_lock)
            {
                foreach (var key in _processes.Keys.ToList())
                {
                    CloseWriterLocked(key);
                }
                _processes.Clear();
                _cooldownUntil = DateTime.UtcNow.AddSeconds(2);
            }
            foreach (var spec in Specs)
            {
                if (GetStatus(spec.Key) is "running" or "starting" or "stopping")
                {
                    SetStatus(spec.Key, "stopped");
                }
            }
            Log($"Fail-safe done. {total} process(es) killed in total.");
        }
        catch (Exception ex)
        {
            Log($"Fail-safe could not complete: {ex.Message}");
        }
    }

    // ----- Monitoring ------------------------------------------------------

    public async Task AdoptRunningServicesAsync()
    {
        try
        {
            await Task.Run(async () =>
            {
                foreach (var spec in Specs)
                {
                    var pids = await FindPidsAsync(spec.MatchPatterns);
                    var portUp = false;
                    foreach (var url in spec.Urls)
                    {
                        if (await HttpRespondingAsync(url))
                        {
                            portUp = true;
                            break;
                        }
                    }
                    if (pids.Count > 0 || portUp)
                    {
                        var details = new List<string>();
                        if (pids.Count > 0)
                        {
                            details.Add($"PID {string.Join(", ", pids)}");
                        }
                        if (portUp)
                        {
                            details.Add("HTTP responding");
                        }
                        SetStatus(spec.Key, "running");
                        Log($"Detected {spec.Label} already running ({string.Join("; ", details)}); marked as Running.");
                    }
                    else
                    {
                        Log($"No running {spec.Label} processes found.");
                    }
                }
                Log("Startup check complete.");
            });
        }
        catch (Exception ex)
        {
            Log($"Startup check failed: {ex.Message}");
        }
    }

    private void MonitorTick(object? sender, object e)
    {
        var exited = new List<(string Key, int Code)>();
        lock (_lock)
        {
            foreach (var pair in _processes.ToList())
            {
                bool hasExited;
                try { hasExited = pair.Value.HasExited; } catch { continue; }
                if (!hasExited)
                {
                    continue;
                }
                int code;
                try { code = pair.Value.ExitCode; } catch { code = -1; }
                _processes.Remove(pair.Key);
                CloseWriterLocked(pair.Key);
                exited.Add((pair.Key, code));
            }
        }

        foreach (var (key, code) in exited)
        {
            var status = GetStatus(key);
            if (status is "stopped" or "error" or "stopping")
            {
                continue;
            }
            var spec = SpecOf(key);
            SetStatus(key, code == 0 ? "stopped" : "error");
            Log($"{spec.Label} exited with code {code}. See Active_logs/{spec.LogFile}.");
        }
    }

    private void UsageTick(object? sender, object e)
    {
        lock (_lock)
        {
            if (_sampling)
            {
                return;
            }
            _sampling = true;
        }
        _ = Task.Run(async () =>
        {
            try
            {
                await SampleUsageAsync();
            }
            catch
            {
            }
            finally
            {
                lock (_lock)
                {
                    _sampling = false;
                }
            }
        });
    }

    private async Task SampleUsageAsync()
    {
        var output = await RunPowerShellAsync(SampleScript, 20);
        var samples = ParseSampleOutput(output);
        var now = DateTime.UtcNow;
        var result = new Dictionary<string, ServiceUsage>();
        var statusUpdates = new List<(string Key, string State)>();
        var adoptedKeys = new List<string>();
        int? gpu = null;

        foreach (var spec in Specs)
        {
            var pids = samples
                .Where(pair => spec.MatchPatterns.Any(pattern =>
                    pair.Value.CommandLine.Contains(pattern, StringComparison.OrdinalIgnoreCase)))
                .Select(pair => pair.Key)
                .ToList();
            long ram = 0;
            double cpuTotal = 0;
            foreach (var pid in pids)
            {
                ram += samples[pid].WorkingSet;
                cpuTotal += samples[pid].CpuSeconds;
            }

            double cpuPercent = 0;
            lock (_lock)
            {
                if (_lastCpu.TryGetValue(spec.Key, out var previous) && pids.Count > 0)
                {
                    var elapsed = (now - previous.When).TotalSeconds;
                    if (elapsed > 0)
                    {
                        cpuPercent = Math.Clamp(
                            (cpuTotal - previous.CpuSeconds) / (elapsed * Environment.ProcessorCount) * 100.0,
                            0, 100);
                    }
                }
                _lastCpu[spec.Key] = (now, cpuTotal);
            }

            var isGpuService = spec.Key is "comfy" or "chatterbox";
            if (isGpuService && pids.Count > 0 && gpu == null)
            {
                gpu = await GpuUtilizationAsync();
            }

            var totalRam = TotalRamBytes;
            var ramPercent = totalRam > 0 ? ram / (double)totalRam * 100.0 : 0.0;
            result[spec.Key] = new ServiceUsage(
                cpuPercent, ramPercent, ram, isGpuService && pids.Count > 0 ? gpu : null);

            // Sync status with process detection: services started outside the
            // app show up as starting (ready-wait follows); services that
            // disappeared stop.
            var current = GetStatus(spec.Key);
            if (pids.Count > 0 && current is "stopped" or "error")
            {
                // Adopted service: mark starting now (synchronously, so the
                // ready-wait below sees it). Fire StatusChanged directly on
                // the dispatcher instead of queueing a SetStatus call — a
                // queued SetStatus could overwrite a newer status (e.g. if
                // WaitForAdoptedReadyAsync already marked it running).
                lock (_lock)
                {
                    _status[spec.Key] = "starting";
                    _statusSince[spec.Key] = DateTime.UtcNow;
                }
                _dispatcher.TryEnqueue(() =>
                {
                    StatusChanged?.Invoke(spec.Key, "starting");
                    Log($"{spec.Label} detected — waiting for it to finish booting.");
                });
                adoptedKeys.Add(spec.Key);
            }
            else if (pids.Count == 0 && current == "running")
            {
                bool tracked;
                lock (_lock)
                {
                    tracked = _processes.TryGetValue(spec.Key, out var process) && !process.HasExited;
                }
                if (!tracked)
                {
                    var portUp = false;
                    foreach (var url in spec.Urls)
                    {
                        if (await HttpRespondingAsync(url))
                        {
                            portUp = true;
                            break;
                        }
                    }
                    if (!portUp)
                    {
                        statusUpdates.Add((spec.Key, "stopped"));
                    }
                }
            }
        }

        _dispatcher.TryEnqueue(() =>
        {
            foreach (var (key, state) in statusUpdates)
            {
                SetStatus(key, state);
                Log(state switch
                {
                    "running" => $"{SpecOf(key).Label} detected running.",
                    "starting" => $"{SpecOf(key).Label} detected — waiting for it to finish booting.",
                    _ => $"{SpecOf(key).Label} is no longer running.",
                });
            }
            UsageUpdated?.Invoke(result);
        });

        foreach (var key in adoptedKeys)
        {
            _ = WaitForAdoptedReadyAsync(key);
        }
    }

    /// <summary>
    /// Waits for an adopted (externally started) service to become HTTP-ready
    /// before marking it running, so boot-time log noise stays suppressed and
    /// the user gets one clear ready/failed notification instead.
    /// </summary>
    private async Task WaitForAdoptedReadyAsync(string key)
    {
        var spec = SpecOf(key);
        var deadline = DateTime.UtcNow.AddSeconds(spec.TimeoutSeconds);
        while (DateTime.UtcNow < deadline)
        {
            if (GetStatus(key) != "starting")
            {
                return; // stopped or failed meanwhile
            }
            var pids = await FindPidsAsync(spec.MatchPatterns);
            if (pids.Count == 0)
            {
                Log($"{spec.Label} disappeared during startup.");
                FailStart(key);
                return;
            }
            foreach (var url in spec.Urls)
            {
                if (await HttpRespondingAsync(url))
                {
                    SetStatus(key, "running");
                    Log($"{spec.Label} is ready.");
                    NoticeHub.Show(NoticeKind.Success, $"{spec.Label} is ready.", force: true);
                    return;
                }
            }
            await Task.Delay(2000);
        }
        SetStatus(key, "running");
        Log($"{spec.Label} is up but HTTP did not respond within {spec.TimeoutSeconds / 60} minutes; check Active_logs/{spec.LogFile}.");
        NoticeHub.Show(NoticeKind.Warning,
            $"{spec.Label} is up but not responding yet — check Active_logs/{spec.LogFile}.", force: true);
    }

    // ----- Native helpers --------------------------------------------------

    private long TotalRamBytes
    {
        get
        {
            if (_totalRamBytes >= 0)
            {
                return _totalRamBytes;
            }
            try
            {
                var status = new MEMORYSTATUSEX { dwLength = (uint)Marshal.SizeOf<MEMORYSTATUSEX>() };
                _totalRamBytes = GlobalMemoryStatusEx(ref status) ? (long)status.ullTotalPhys : 0;
            }
            catch
            {
                _totalRamBytes = 0;
            }
            return _totalRamBytes;
        }
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Auto)]
    private struct MEMORYSTATUSEX
    {
        public uint dwLength;
        public uint dwMemoryLoad;
        public ulong ullTotalPhys;
        public ulong ullAvailPhys;
        public ulong ullTotalPageFile;
        public ulong ullAvailPageFile;
        public ulong ullTotalVirtual;
        public ulong ullAvailVirtual;
        public ulong ullAvailExtendedVirtual;
    }

    [DllImport("kernel32.dll", CharSet = CharSet.Auto, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GlobalMemoryStatusEx(ref MEMORYSTATUSEX lpBuffer);

    private static async Task<bool> HttpRespondingAsync(string url)
    {
        try
        {
            using var response = await Http.GetAsync(url, HttpCompletionOption.ResponseHeadersRead);
            // Require a success status: llama.cpp answers /health with 503
            // "loading model" while the model is still loading, and counting
            // that as ready flipped the service to running mid-boot, which
            // re-enabled error notifications during startup.
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }

    private static async Task<int?> GpuUtilizationAsync()
    {
        try
        {
            var startInfo = new ProcessStartInfo
            {
                FileName = "nvidia-smi",
                Arguments = "--query-gpu=utilization.gpu --format=csv,noheader,nounits",
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
            };
            using var process = Process.Start(startInfo)!;
            var output = await process.StandardOutput.ReadToEndAsync();
            await Task.Run(() => process.WaitForExit(5000));
            var line = output.Split('\n', StringSplitOptions.RemoveEmptyEntries).FirstOrDefault()?.Trim();
            return int.TryParse(line, out var value) ? value : null;
        }
        catch
        {
            return null;
        }
    }

    private static bool TaskKill(int pid)
    {
        try
        {
            var startInfo = new ProcessStartInfo
            {
                FileName = "taskkill",
                Arguments = $"/PID {pid} /T /F",
                UseShellExecute = false,
                CreateNoWindow = true,
            };
            using var process = Process.Start(startInfo)!;
            return process.WaitForExit(15000) && process.ExitCode == 0;
        }
        catch
        {
            return false;
        }
    }

    private static readonly SemaphoreSlim ScanGate = new(1, 1);

    private static async Task<string> RunPowerShellAsync(string script, int timeoutSeconds)
    {
        await ScanGate.WaitAsync();
        try
        {
            var encoded = Convert.ToBase64String(Encoding.Unicode.GetBytes(script));
            var startInfo = new ProcessStartInfo
            {
                FileName = "powershell.exe",
                Arguments = $"-NoProfile -EncodedCommand {encoded}",
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
            };
            using var process = Process.Start(startInfo)!;
            var outputTask = process.StandardOutput.ReadToEndAsync();
            _ = process.StandardError.ReadToEndAsync();
            var exitTask = process.WaitForExitAsync();
            var finished = await Task.WhenAny(exitTask, Task.Delay(timeoutSeconds * 1000));
            if (finished != exitTask)
            {
                try { process.Kill(true); } catch (Exception ex) { Debug.WriteLine($"PowerShell kill: {ex.Message}"); }
                return string.Empty;
            }
            return await outputTask;
        }
        catch
        {
            return string.Empty;
        }
        finally
        {
            ScanGate.Release();
        }
    }

    private sealed record ProcessSample(long WorkingSet, double CpuSeconds, string CommandLine);

    private static Dictionary<int, ProcessSample> ParseSampleOutput(string output)
    {
        var result = new Dictionary<int, ProcessSample>();
        foreach (var line in output.Split('\n', StringSplitOptions.RemoveEmptyEntries))
        {
            var parts = line.Split('\t');
            if (parts.Length < 4 || !int.TryParse(parts[0], out var pid))
            {
                continue;
            }
            if (!long.TryParse(parts[1], out var workingSet))
            {
                continue;
            }
            if (!double.TryParse(parts[2], NumberStyles.Float, CultureInfo.InvariantCulture, out var cpuSeconds) &&
                !double.TryParse(parts[2], NumberStyles.Float, CultureInfo.CurrentCulture, out cpuSeconds))
            {
                continue;
            }
            result[pid] = new ProcessSample(workingSet, cpuSeconds, string.Join('\t', parts[3..]));
        }
        return result;
    }

    private static async Task<List<int>> FindPidsAsync(string[] patterns)
    {
        var output = await RunPowerShellAsync(SampleScript, 20);
        var samples = ParseSampleOutput(output);
        return samples
            .Where(pair => patterns.Any(pattern =>
                pair.Value.CommandLine.Contains(pattern, StringComparison.OrdinalIgnoreCase)))
            .Select(pair => pair.Key)
            .OrderBy(pid => pid)
            .ToList();
    }

    private void CloseWriterLocked(string key)
    {
        if (_logWriters.TryGetValue(key, out var writer))
        {
            _logWriters.Remove(key);
            try { writer.Dispose(); } catch (Exception ex) { Debug.WriteLine($"Writer dispose: {ex.Message}"); }
        }
    }

    public void Dispose()
    {
        _monitorTimer.Stop();
        _usageTimer.Stop();
        lock (_lock)
        {
            foreach (var cts in _waitCancels.Values)
            {
                try { cts.Cancel(); } catch (Exception ex) { Debug.WriteLine($"Dispose cancel: {ex.Message}"); }
            }
            _waitCancels.Clear();
            foreach (var key in _logWriters.Keys.ToList())
            {
                CloseWriterLocked(key);
            }
        }
        // Services keep running after the app exits (PySide6 behavior); they
        // are adopted again on the next launch.
    }
}
