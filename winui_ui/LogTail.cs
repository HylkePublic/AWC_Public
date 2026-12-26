using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;

namespace AIWorkflowCenter.WinUI;

/// <summary>Severity of a feed line, driving its color in the log views.</summary>
public enum LogSeverity
{
    Neutral,
    Error,
    Warning,
    Success,
}

/// <summary>
/// Incremental file tail for the service log viewer. Tracks a read offset,
/// survives truncation, and classifies lines by severity
/// (same error expression as the Python launcher).
/// </summary>
public sealed class LogTail
{
    private const int MaxReadBytes = 65536;
    internal static readonly Regex ErrorRegex = new(
        "error|exception|traceback|fatal|failed",
        RegexOptions.IgnoreCase | RegexOptions.Compiled);
    private static readonly Regex WarningRegex = new(
        "warning|warn|caution|deprecated",
        RegexOptions.IgnoreCase | RegexOptions.Compiled);
    private static readonly Regex SuccessRegex = new(
        "success|successfully|completed|finished|ready|\\bdone\\b",
        RegexOptions.IgnoreCase | RegexOptions.Compiled);
    // Known-benign lines that match the error expression but are harmless
    // (llama.cpp logs this at Error level during every boot; the line itself
    // says the warning is normal during memory fitting).
    private static readonly Regex BenignRegex = new(
        "requires ctx_other to be set|this warning is normal during memory fitting",
        RegexOptions.IgnoreCase | RegexOptions.Compiled);

    private string _path;
    private long _offset;
    private string _partial = string.Empty;

    public LogTail(string path)
    {
        _path = path;
    }

    public string Path
    {
        get => _path;
        set
        {
            _path = value;
            Reset();
        }
    }

    /// <summary>Classifies a line: error beats warning beats success beats neutral.</summary>
    public static LogSeverity Classify(string line)
    {
        if (BenignRegex.IsMatch(line))
        {
            return LogSeverity.Neutral;
        }
        if (ErrorRegex.IsMatch(line))
        {
            return LogSeverity.Error;
        }
        if (WarningRegex.IsMatch(line))
        {
            return LogSeverity.Warning;
        }
        if (SuccessRegex.IsMatch(line))
        {
            return LogSeverity.Success;
        }
        return LogSeverity.Neutral;
    }

    public void Reset()
    {
        _offset = 0;
        _partial = string.Empty;
    }

    /// <summary>Position the tail near the end of the file (like the Python live tail).</summary>
    public void ResetToTail(int maxBytes = MaxReadBytes)
    {
        _partial = string.Empty;
        try
        {
            var size = File.Exists(_path) ? new FileInfo(_path).Length : 0;
            _offset = Math.Max(0, size - maxBytes);
        }
        catch (Exception ex)
        {
            Debug.WriteLine($"LogTail.ResetToTail: {ex.Message}");
            _offset = 0;
        }
    }

    /// <summary>Read complete new lines since the last poll.</summary>
    public List<(string Text, LogSeverity Severity)> Poll()
    {
        var result = new List<(string, LogSeverity)>();
        long size;
        try
        {
            if (!File.Exists(_path))
            {
                return result;
            }
            size = new FileInfo(_path).Length;
        }
        catch (Exception ex)
        {
            Debug.WriteLine($"LogTail.Poll size check: {ex.Message}");
            return result;
        }

        if (size < _offset)
        {
            // Log was truncated or rotated; start over.
            _offset = 0;
            _partial = string.Empty;
        }
        if (size == _offset)
        {
            return result;
        }

        try
        {
            using var stream = new FileStream(_path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
            stream.Seek(_offset, SeekOrigin.Begin);
            var toRead = (int)Math.Min(size - _offset, MaxReadBytes);
            var buffer = new byte[toRead];
            stream.ReadExactly(buffer, 0, toRead);
            _offset += toRead;
            var text = _partial + Encoding.UTF8.GetString(buffer, 0, toRead);
            var lines = text.Split('\n');
            _partial = lines[^1];
            for (var i = 0; i < lines.Length - 1; i++)
            {
                var line = lines[i].TrimEnd('\r');
                result.Add((line, Classify(line)));
            }
        }
        catch (Exception ex)
        {
            Debug.WriteLine($"LogTail.Poll read: {ex.Message}");
        }

        return result;
    }
}
