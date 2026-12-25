using System;
using System.Collections.Generic;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media.Imaging;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// In-page zoom overlay for image previews (port of the Qt in-window zoom):
/// shows one image large, scroll wheel or arrow keys cycle through the loaded
/// images (wrapping at both ends), Esc or a click outside the image closes.
/// </summary>
public sealed partial class ZoomOverlay : UserControl
{
    private IReadOnlyList<string> _paths = Array.Empty<string>();
    private int _index;

    public ZoomOverlay()
    {
        InitializeComponent();
        KeyDown += ZoomOverlay_KeyDown;
        PointerWheelChanged += ZoomOverlay_PointerWheelChanged;
        ZoomImage.Tapped += (_, e) =>
        {
            e.Handled = true;
            Cycle(1);
        };
    }

    public void Show(IReadOnlyList<string> paths, int startIndex = 0)
    {
        if (paths.Count == 0)
        {
            return;
        }

        _paths = paths;
        _index = Math.Clamp(startIndex, 0, paths.Count - 1);
        Visibility = Visibility.Visible;
        Render();
        Focus(FocusState.Programmatic);
    }

    public void HideOverlay()
    {
        Visibility = Visibility.Collapsed;
        ZoomImage.Source = null;
    }

    private void Render()
    {
        var path = _paths[_index];
        var bitmap = new BitmapImage();
        bitmap.UriSource = new Uri(path);
        ZoomImage.Source = bitmap;
        CounterText.Text = $"{_index + 1} / {_paths.Count}";
        HintText.Text = _paths.Count > 1
            ? "Scroll or ← → to cycle · Esc or click outside the image to close"
            : "Esc or click outside the image to close";
    }

    private void Cycle(int delta)
    {
        if (_paths.Count == 0)
        {
            return;
        }

        _index = (_index + delta + _paths.Count) % _paths.Count;
        Render();
    }

    private void ZoomOverlay_KeyDown(object sender, KeyRoutedEventArgs e)
    {
        switch (e.Key)
        {
            case Windows.System.VirtualKey.Left:
                Cycle(-1);
                e.Handled = true;
                break;
            case Windows.System.VirtualKey.Right:
                Cycle(1);
                e.Handled = true;
                break;
            case Windows.System.VirtualKey.Escape:
                HideOverlay();
                e.Handled = true;
                break;
        }
    }

    private void ZoomOverlay_PointerWheelChanged(object sender, PointerRoutedEventArgs e)
    {
        var delta = e.GetCurrentPoint(this).Properties.MouseWheelDelta;
        Cycle(delta > 0 ? -1 : 1);
        e.Handled = true;
    }

    private void RootGrid_Tapped(object sender, TappedRoutedEventArgs e)
    {
        HideOverlay();
    }
}
