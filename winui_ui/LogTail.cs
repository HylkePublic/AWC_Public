using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Incremental file tail for the service log viewer. Tracks a read offset,
/// survives truncation, and flags lines matching the error pattern
/// (same expression as the Python launcher).
/// </summary>
public sealed class LogTail
{
    private const int MaxReadBytes = 65536;
    private static readonly Regex ErrorRegex = new(
        "error|exception|traceback|fatal|failed",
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

    public static bool IsErrorLine(string line) => ErrorRegex.IsMatch(line);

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
        catch
        {
            _offset = 0;
        }
    }

    /// <summary>Read complete new lines since the last poll.</summary>
    public List<(string Text, bool IsError)> Poll()
    {
        var result = new List<(string, bool)>();
        long size;
        try
        {
            if (!File.Exists(_path))
            {
                return result;
            }
            size = new FileInfo(_path).Length;
        }
        catch
        {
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
                result.Add((line, ErrorRegex.IsMatch(line)));
            }
        }
        catch
        {
        }

        return result;
    }
}
