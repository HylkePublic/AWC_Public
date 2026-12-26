using System.Collections.ObjectModel;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Windows.ApplicationModel.DataTransfer;

namespace AIWorkflowCenter.WinUI;

public sealed record LogLine(string Text, Brush Brush);

/// <summary>
/// Scrolling monospace line feed with error highlighting and auto-scroll
/// that yields when the user scrolls up. Shared by the dashboard activity
/// feed and the services page log tail.
/// </summary>
public sealed partial class LogFeedView : UserControl
{
    private const int MaxLines = 2000;
    private readonly ObservableCollection<LogLine> _lines = new();
    private bool _autoScroll = true;
    private bool _pendingScroll;

    public LogFeedView()
    {
        InitializeComponent();
        FeedItems.ItemsSource = _lines;
        FeedScroll.LayoutUpdated += FeedScroll_LayoutUpdated;
    }

    public void AppendLine(string text, LogSeverity severity = LogSeverity.Neutral)
    {
        var brush = (Brush)Application.Current.Resources[severity switch
        {
            LogSeverity.Error => "TelemetryErrorBrush",
            LogSeverity.Warning => "TelemetryWarningBrush",
            LogSeverity.Success => "TelemetryGoodBrush",
            _ => "ConceptTextBrush",
        }];
        _lines.Add(new LogLine(text, brush));
        while (_lines.Count > MaxLines)
        {
            _lines.RemoveAt(0);
        }
        if (_autoScroll)
        {
            _pendingScroll = true;
        }
    }

    public void Clear() => _lines.Clear();

    /// <summary>Jump to the latest line (used after prefilling a tail).</summary>
    public void ScrollToEnd()
    {
        _autoScroll = true;
        if (FeedScroll.ScrollableHeight > 0)
        {
            _pendingScroll = false;
            FeedScroll.ChangeView(null, FeedScroll.ScrollableHeight, null, true);
        }
        else
        {
            _pendingScroll = true;
        }
    }

    private void FeedScroll_LayoutUpdated(object? sender, object e)
    {
        if (!_pendingScroll || !_autoScroll || FeedScroll.ScrollableHeight <= 0)
        {
            return;
        }
        _pendingScroll = false;
        FeedScroll.ChangeView(null, FeedScroll.ScrollableHeight, null, true);
    }

    private void FeedScroll_ViewChanged(object sender, ScrollViewerViewChangedEventArgs e)
    {
        if (e.IsIntermediate)
        {
            return;
        }
        _autoScroll = FeedScroll.VerticalOffset >= FeedScroll.ScrollableHeight - 40;
    }

    private void FeedLine_DoubleTapped(object sender, DoubleTappedRoutedEventArgs e)
    {
        if (sender is FrameworkElement { DataContext: LogLine line })
        {
            var package = new DataPackage();
            package.SetText(line.Text);
            Clipboard.SetContent(package);
        }
        e.Handled = true;
    }
}
