using System;
using System.Collections.Generic;
using System.Linq;

namespace AIWorkflowCenter.WinUI;

public enum NoticeKind
{
    Error,
    Warning,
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
    private static readonly Dictionary<NoticeKind, int> _unseen = new();
    private static DateTime _lastShown = DateTime.MinValue;

    public static event Action<NoticeKind, string>? NoticeRequested;

    /// <summary>Raised when the unseen-notification set changes (bell tint updates).</summary>
    public static event Action? UnseenChanged;

    /// <summary>Severity rank: error beats warning beats info beats success.</summary>
    private static int Rank(NoticeKind kind) => kind switch
    {
        NoticeKind.Error => 3,
        NoticeKind.Warning => 2,
        NoticeKind.Info => 1,
        _ => 0,
    };

    /// <summary>Most severe kind among unseen notices, or null when all seen.</summary>
    public static NoticeKind? UnseenTopKind
    {
        get
        {
            lock (Gate)
            {
                NoticeKind? top = null;
                foreach (var (kind, count) in _unseen)
                {
                    if (count > 0 && (top == null || Rank(kind) > Rank(top.Value)))
                    {
                        top = kind;
                    }
                }
                return top;
            }
        }
    }

    /// <summary>Called when the bell flyout opens: clears the unseen set.</summary>
    public static void MarkAllSeen()
    {
        lock (Gate)
        {
            _unseen.Clear();
        }
        UnseenChanged?.Invoke();
    }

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
            _unseen[kind] = _unseen.TryGetValue(kind, out var n) ? n + 1 : 1;
        }
        UnseenChanged?.Invoke();
        NoticeRequested?.Invoke(kind, message);
    }
}
