using System;
using System.Threading.Tasks;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Tools overview page: one glass card per app tool, Qt-style. Selecting a
/// card raises <see cref="ToolSelected"/> so the shell can navigate to the
/// tool's own page.
/// </summary>
public sealed partial class ToolsPage : UserControl
{
    public event Action<string>? ToolSelected;

    public ToolsPage()
    {
        InitializeComponent();
    }

    private async void ToolCard_Tapped(object sender, TappedRoutedEventArgs e)
    {
        if (sender is FrameworkElement element && element.Tag?.ToString() is { } tool)
        {
            if (sender is GlassCard card)
            {
                // Flash the whole card accent-blue before navigating.
                var original = card.Background;
                card.Background = (Brush)Application.Current.Resources["ConceptAccentBrush"];
                await Task.Delay(200);
                card.Background = original;
            }
            ToolSelected?.Invoke(tool);
        }
    }
}
