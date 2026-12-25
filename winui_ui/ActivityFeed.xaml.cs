using System;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Dashboard activity feed: live tail of the shared launcher-activity.log,
/// reporting what the app is executing and any errors.
/// </summary>
public sealed partial class ActivityFeed : UserControl
{
    public ActivityFeed()
    {
        InitializeComponent();
        Unloaded += ActivityFeed_Unloaded;
    }

    public void Initialize()
    {
        var tail = ActivityLog.ReadTail();
        foreach (var raw in tail.Split('\n', StringSplitOptions.RemoveEmptyEntries))
        {
            var line = raw.TrimEnd('\r');
            Feed.AppendLine(line, LogTail.Classify(line));
        }
        Feed.ScrollToEnd();
        ActivityLog.LineAppended -= OnLineAppended;
        ActivityLog.LineAppended += OnLineAppended;
    }

    private void OnLineAppended(string line)
    {
        var severity = LogTail.Classify(line);
        Feed.AppendLine(line, severity);
        if (severity == LogSeverity.Error)
        {
            var message = StripTimestamp(line);
            NoticeHub.Show(NoticeKind.Error, message.Length > 140 ? message[..140] + "…" : message);
        }
    }

    private static string StripTimestamp(string line)
    {
        // Activity lines are formatted "HH:mm:ss  message".
        return line.Length > 10 && line[2] == ':' && line[5] == ':'
            ? line[10..].TrimStart()
            : line;
    }

    private void ActivityFeed_Unloaded(object sender, RoutedEventArgs e)
    {
        ActivityLog.LineAppended -= OnLineAppended;
    }
}
