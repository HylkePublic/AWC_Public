using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using Microsoft.UI.Dispatching;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Central activity log. Every line is timestamped, appended to the shared
/// Logs/Active_logs/launcher-activity.log file (the same file the Python app
/// and its webpage live-tail) and broadcast to UI subscribers on the
/// dispatcher thread.
/// </summary>
public static class ActivityLog
{
    private static readonly object Gate = new();
    private static string? _filePath;
    private static DispatcherQueue? _dispatcher;

    public static event Action<string>? LineAppended;

    public static string? FilePath
    {
        get { lock (Gate) { return _filePath; } }
    }

    public static void Configure(string activeLogsDirectory, string backupLogsDirectory, DispatcherQueue dispatcher)
    {
        lock (Gate)
        {
            try
            {
                Directory.CreateDirectory(activeLogsDirectory);
                ArchivePreviousSessionLog(activeLogsDirectory, backupLogsDirectory);
                _filePath = Path.Combine(activeLogsDirectory, "launcher-activity.log");
            }
            catch (Exception ex)
            {
                Debug.WriteLine($"ActivityLog.Configure: {ex.Message}");
                _filePath = null;
            }
            _dispatcher = dispatcher;
        }
    }

    /// <summary>
    /// Moves the previous session's launcher-activity.log into Backup_logs with
    /// an incremental name (launcher-activity_0001.log, ...), so every new
    /// session starts with a clean activity log and a clean dashboard feed.
    /// Runs at startup (not exit) so the log is clean even after a kill or
    /// crash. Never throws: a failed archive must not disable logging.
    /// </summary>
    private static void ArchivePreviousSessionLog(string activeLogsDirectory, string backupLogsDirectory)
    {
        try
        {
            var source = Path.Combine(activeLogsDirectory, "launcher-activity.log");
            if (!File.Exists(source))
            {
                return;
            }
            Directory.CreateDirectory(backupLogsDirectory);
            var index = 1;
            string destination;
            do
            {
                destination = Path.Combine(backupLogsDirectory, $"launcher-activity_{index:D4}.log");
                index++;
            }
            while (File.Exists(destination));
            File.Move(source, destination);
        }
        catch (Exception ex)
        {
            Debug.WriteLine($"ActivityLog.Archive: {ex.Message}");
        }
    }

    public static void Write(string message)
    {
        var line = $"{DateTime.Now:HH:mm:ss}  {message}";
        lock (Gate)
        {
            if (_filePath != null)
            {
                try
                {
                    File.AppendAllText(_filePath, line + Environment.NewLine);
                }
                catch (Exception ex)
                {
                    Debug.WriteLine($"ActivityLog.Write: {ex.Message}");
                }
            }
        }

        var handler = LineAppended;
        if (handler == null)
        {
            return;
        }

        var dispatcher = _dispatcher;
        if (dispatcher != null && !dispatcher.HasThreadAccess)
        {
            dispatcher.TryEnqueue(() => handler(line));
        }
        else
        {
            handler(line);
        }
    }

    /// <summary>Read the last bytes of the activity log for feed prefill.</summary>
    public static string ReadTail(int maxBytes = 65536)
    {
        lock (Gate)
        {
            if (_filePath == null || !File.Exists(_filePath))
            {
                return string.Empty;
            }

            try
            {
                using var stream = new FileStream(_filePath, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
                var offset = Math.Max(0, stream.Length - maxBytes);
                stream.Seek(offset, SeekOrigin.Begin);
                var buffer = new byte[stream.Length - offset];
                stream.ReadExactly(buffer);
                var text = Encoding.UTF8.GetString(buffer);
                if (offset > 0)
                {
                    var firstNewline = text.IndexOf('\n');
                    if (firstNewline >= 0)
                    {
                        text = text[(firstNewline + 1)..];
                    }
                }
                return text;
            }
            catch (Exception ex)
            {
                Debug.WriteLine($"ActivityLog.ReadTail: {ex.Message}");
                return string.Empty;
            }
        }
    }
}
