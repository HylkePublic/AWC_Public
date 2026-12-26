using System;
using Microsoft.UI;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Media.Animation;
using Windows.Foundation;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Thin notice banner. Hidden when there is no message; slides down from
/// above into its own row (clipped to that row) when a notice arrives, and
/// auto-hides after 10 seconds. Colors follow the notice kind: red error,
/// blue system/info, green success.
/// </summary>
public sealed partial class NoticeBanner : UserControl
{
    private static readonly TimeSpan HideAfter = TimeSpan.FromSeconds(10);
    private readonly DispatcherTimer _hideTimer;
    private Storyboard? _currentStoryboard;

    public NoticeBanner()
    {
        InitializeComponent();
        _hideTimer = new DispatcherTimer { Interval = HideAfter };
        _hideTimer.Tick += (_, _) => Hide();
        ClipRoot.SizeChanged += (_, _) => UpdateClip();
        NoticeHub.NoticeRequested += OnNotice;
        Unloaded += (_, _) => NoticeHub.NoticeRequested -= OnNotice;
    }

    private void OnNotice(NoticeKind kind, string message) => Show(kind, message);

    public void Show(NoticeKind kind, string message)
    {
        ApplyKind(kind);
        NoticeText.Text = message;
        _hideTimer.Stop();
        _hideTimer.Start();
        if (ClipRoot.Visibility == Visibility.Visible)
        {
            return;
        }

        ClipRoot.Visibility = Visibility.Visible;
        UpdateClip();
        ClipRoot.UpdateLayout();
        AnimateSlide(from: -BannerHeight, to: 0, hideAfter: false);
    }

    private void Hide()
    {
        _hideTimer.Stop();
        if (ClipRoot.Visibility != Visibility.Visible)
        {
            return;
        }
        AnimateSlide(from: SlideTransform.Y, to: -BannerHeight, hideAfter: true);
    }

    private double BannerHeight => BannerBorder.ActualHeight > 0 ? BannerBorder.ActualHeight : 36;

    private void UpdateClip()
    {
        ClipRoot.Clip = new RectangleGeometry
        {
            Rect = new Rect(0, 0, ClipRoot.ActualWidth, ClipRoot.ActualHeight)
        };
    }

    private void AnimateSlide(double from, double to, bool hideAfter)
    {
        _currentStoryboard?.Stop();
        SlideTransform.Y = from;
        var storyboard = new Storyboard();
        var animation = new DoubleAnimation
        {
            From = from,
            To = to,
            Duration = TimeSpan.FromMilliseconds(220),
            EasingFunction = new CubicEase { EasingMode = EasingMode.EaseOut }
        };
        Storyboard.SetTarget(animation, SlideTransform);
        Storyboard.SetTargetProperty(animation, "Y");
        storyboard.Children.Add(animation);
        if (hideAfter)
        {
            storyboard.Completed += (_, _) => ClipRoot.Visibility = Visibility.Collapsed;
        }
        _currentStoryboard = storyboard;
        storyboard.Begin();
    }

    private void ApplyKind(NoticeKind kind)
    {
        var (background, border, foreground, glyph) = kind switch
        {
            NoticeKind.Error => (0x33FF6B6Bu, 0x80FF6B6Bu, 0xFFFF6B6Bu, "\uE7BA"),
            NoticeKind.Warning => (0x33E5B567u, 0x80E5B567u, 0xFFE5B567u, "\uE7BA"),
            NoticeKind.Info => (0x331598E6u, 0x801598E6u, 0xFF8CC8FFu, "\uE82F"),
            _ => (0x3342D392u, 0x8042D392u, 0xFF42D392u, "\uE73E"),
        };
        BannerBorder.Background = ToBrush(background);
        BannerBorder.BorderBrush = ToBrush(border);
        NoticeIcon.Foreground = ToBrush(foreground);
        NoticeIcon.Glyph = glyph;
        NoticeText.Foreground = ToBrush(foreground);
    }

    private static Brush ToBrush(uint argb)
    {
        return new SolidColorBrush(ColorHelper.FromArgb(
            (byte)(argb >> 24),
            (byte)(argb >> 16),
            (byte)(argb >> 8),
            (byte)argb));
    }
}
