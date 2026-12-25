using System;

namespace AIWorkflowCenter.WinUI;

public enum NoticeKind
{
    Error,
    Info,
    Success,
}

/// <summary>
/// Central hub for notice-banner messages. Automatic notices (tail errors)
/// are throttled so a burst of error lines produces one banner; explicit
/// notices (command bar) bypass the throttle with force.
/// </summary>
public static class NoticeHub
{
    private static readonly object Gate = new();
    private static DateTime _lastShown = DateTime.MinValue;

    public static event Action<NoticeKind, string>? NoticeRequested;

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
        }
        NoticeRequested?.Invoke(kind, message);
    }
}
