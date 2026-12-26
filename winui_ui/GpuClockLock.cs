using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Threading.Tasks;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Locks the GPU graphics and/or memory clocks to their maximum while any
/// service is running, and reverts them when the last service stops.
///
/// nvidia-smi clock locking requires administrator rights, which the app does
/// not have on purpose: running elevated would break drag-and-drop from
/// Explorer (UIPI). Instead a one-time scheduled task ("AIWorkflowCenter GPU
/// Clock Lock", installed via tools\InstallGpuClockTask.ps1) runs
/// tools\GpuClockLock.ps1 elevated on demand. Protocol: the app writes a
/// command to %LOCALAPPDATA%\AIWorkflowCenter\gpu_clock_command.txt, triggers
/// the task with "schtasks /run", and polls gpu_clock_result.txt for
/// "ok|message" / "fail|message". See tools\GpuClockLock.ps1.
/// </summary>
public sealed class GpuClockLock
{
    public const string TaskName = "AIWorkflowCenter GPU Clock Lock";

    private readonly AppSettings _settings;
    private readonly Func<string, string> _getStatus;
    private readonly string[] _serviceKeys;
    private readonly string _dataDirectory;
    private readonly SemaphoreSlim _gate = new(1, 1);
    private bool _graphicsApplied;
    private bool _memoryApplied;

    public GpuClockLock(AppSettings settings, Func<string, string> getStatus, string[] serviceKeys)
    {
        _settings = settings;
        _getStatus = getStatus;
        _serviceKeys = serviceKeys;
        _dataDirectory = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "AIWorkflowCenter");
    }

    public static bool IsTaskInstalled()
    {
        try
        {
            using var process = Process.Start(new ProcessStartInfo
            {
                FileName = "schtasks",
                Arguments = $"/query /tn \"{TaskName}\"",
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
            })!;
            process.WaitForExit(5000);
            return process.ExitCode == 0;
        }
        catch
        {
            return false;
        }
    }

    /// <summary>Queries the GPU's maximum graphics/memory clocks via nvidia-smi.</summary>
    public static (int Graphics, int Memory)? QueryMaxClocks()
    {
        try
        {
            using var process = Process.Start(new ProcessStartInfo
            {
                FileName = "nvidia-smi",
                Arguments = "--query-gpu=clocks.max.gr,clocks.max.mem --format=csv,noheader,nounits",
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
            })!;
            var output = process.StandardOutput.ReadToEnd();
            process.WaitForExit(5000);
            var parts = output.Split('\n')[0].Trim().Split(',');
            if (parts.Length >= 2 &&
                int.TryParse(parts[0].Trim(), out var graphics) &&
                int.TryParse(parts[1].Trim(), out var memory))
            {
                return (graphics, memory);
            }
        }
        catch
        {
        }
        return null;
    }

    private bool AnyServiceActive()
    {
        foreach (var key in _serviceKeys)
        {
            if (_getStatus(key) is "running" or "starting")
            {
                return true;
            }
        }
        return false;
    }

    /// <summary>
    /// Re-evaluates the desired lock state against the current service statuses
    /// and settings. Safe to call on every status change; no-ops when nothing
    /// needs to change.
    /// </summary>
    public async Task EvaluateAsync()
    {
        await _gate.WaitAsync();
        try
        {
            var wantGraphics = _settings.GpuLockGraphics;
            var wantMemory = _settings.GpuLockMemory;

            if (!AnyServiceActive())
            {
                if (_graphicsApplied || _memoryApplied)
                {
                    var revertCommand = (_graphicsApplied, _memoryApplied) switch
                    {
                        (true, true) => "revert-all",
                        (true, false) => "revert-graphics",
                        _ => "revert-memory",
                    };
                    await SendCommandAsync(revertCommand);
                    _graphicsApplied = false;
                    _memoryApplied = false;
                }
                return;
            }

            // A toggle switched off while its lock is active reverts just that clock.
            if (_graphicsApplied && !wantGraphics)
            {
                await SendCommandAsync("revert-graphics");
                _graphicsApplied = false;
            }
            if (_memoryApplied && !wantMemory)
            {
                await SendCommandAsync("revert-memory");
                _memoryApplied = false;
            }

            var needGraphics = wantGraphics && !_graphicsApplied;
            var needMemory = wantMemory && !_memoryApplied;
            if (!needGraphics && !needMemory)
            {
                return;
            }

            var command = (needGraphics, needMemory) switch
            {
                (true, true) => "lock-all",
                (true, false) => "lock-graphics",
                _ => "lock-memory",
            };
            var (ok, _) = await SendCommandAsync(command);
            if (ok)
            {
                if (needGraphics)
                {
                    _graphicsApplied = true;
                }
                if (needMemory)
                {
                    _memoryApplied = true;
                }
            }
        }
        finally
        {
            _gate.Release();
        }
    }

    /// <summary>
    /// Best-effort revert while the window closes. The scheduled task runs
    /// independently of the app, so triggering without waiting still works.
    /// Locks are kept when services are still running (they survive app exit).
    /// </summary>
    public void RevertOnExit()
    {
        if (!_graphicsApplied && !_memoryApplied)
        {
            return;
        }
        if (AnyServiceActive())
        {
            return;
        }
        try
        {
            WriteCommandAndTrigger("revert-all");
        }
        catch
        {
        }
        _graphicsApplied = false;
        _memoryApplied = false;
    }

    private async Task<(bool Ok, string Message)> SendCommandAsync(string command)
    {
        try
        {
            await Task.Run(() => WriteCommandAndTrigger(command));

            // The task runs asynchronously; poll for its result file.
            var resultFile = Path.Combine(_dataDirectory, "gpu_clock_result.txt");
            var deadline = DateTime.UtcNow.AddSeconds(15);
            while (DateTime.UtcNow < deadline)
            {
                string? line = null;
                try
                {
                    if (File.Exists(resultFile))
                    {
                        line = (await File.ReadAllTextAsync(resultFile)).Trim();
                    }
                }
                catch (IOException)
                {
                    // Result file is mid-write; retry on the next poll.
                }
                if (!string.IsNullOrEmpty(line))
                {
                    var separator = line.IndexOf('|');
                    var ok = separator > 0 && line[..separator] == "ok";
                    var message = separator > 0 ? line[(separator + 1)..] : line;
                    ActivityLog.Write($"GPU clocks: {message}");
                    if (!ok)
                    {
                        NoticeHub.Show(NoticeKind.Error, $"GPU clock lock failed: {message}", force: true);
                    }
                    return (ok, message);
                }
                await Task.Delay(250);
            }

            const string timeout = "helper task did not report a result within 15 seconds";
            ActivityLog.Write($"GPU clocks: {timeout}.");
            NoticeHub.Show(NoticeKind.Error, $"GPU clock lock failed: {timeout}.", force: true);
            return (false, timeout);
        }
        catch (Exception ex)
        {
            ActivityLog.Write($"GPU clocks: {ex.Message}");
            NoticeHub.Show(NoticeKind.Error, $"GPU clock lock failed: {ex.Message}", force: true);
            return (false, ex.Message);
        }
    }

    private void WriteCommandAndTrigger(string command)
    {
        Directory.CreateDirectory(_dataDirectory);
        var commandFile = Path.Combine(_dataDirectory, "gpu_clock_command.txt");
        var resultFile = Path.Combine(_dataDirectory, "gpu_clock_result.txt");
        if (File.Exists(resultFile))
        {
            File.Delete(resultFile);
        }
        File.WriteAllText(commandFile, command);

        using var process = Process.Start(new ProcessStartInfo
        {
            FileName = "schtasks",
            Arguments = $"/run /tn \"{TaskName}\"",
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        })!;
        process.WaitForExit(5000);
        if (process.ExitCode != 0)
        {
            var error = process.StandardOutput.ReadToEnd().Trim();
            throw new InvalidOperationException(
                string.IsNullOrEmpty(error) ? $"schtasks exited with code {process.ExitCode}" : error);
        }
    }
}
