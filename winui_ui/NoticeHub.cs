using System;
using System.Collections.Generic;
using System.Linq;

namespace AIWorkflowCenter.WinUI;

public enum NoticeKind
{
    Error,
    Info,
    Success,
}

/// <summary>One notification-bar message, kept for the bell notification center.</summary>
public sealed record NoticeEntry(NoticeKind Kind, string Message, DateTime Time);

/// <summary>
/// Central hub for notice-banner messages. Automatic notices (tail errors)
/// are throttled so a burst of error lines produces one banner; explicit
/// notices (command bar) bypass the throttle with force. Every notice that
/// passes the throttle is kept in a capped history for the bell dropdown.
/// </summary>
public static class NoticeHub
{
    private const int MaxHistory = 50;
    private static readonly object Gate = new();
    private static readonly List<NoticeEntry> _history = new();
    private static DateTime _lastShown = DateTime.MinValue;

    public static event Action<NoticeKind, string>? NoticeRequested;

    /// <summary>Newest first; only notices that actually passed the throttle.</summary>
    public static IReadOnlyList<NoticeEntry> History
    {
        get { lock (Gate) { return _history.ToArray(); } }
    }

    public static void Show(NoticeKind kind, string message, bool force = false)
    {
        lock (Gate)
        {
            if (!force)
            {
                var now = DateTime.UtcNow;
                if ((now - _lastShown).TotalSeconds < 3)
                {
                    return;
                }
                _lastShown = now;
            }
            _history.Insert(0, new NoticeEntry(kind, message, DateTime.Now));
            if (_history.Count > MaxHistory)
            {
                _history.RemoveRange(MaxHistory, _history.Count - MaxHistory);
            }
        }
        NoticeRequested?.Invoke(kind, message);
    }
}
