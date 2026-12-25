using System;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;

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

    private void ToolCard_Tapped(object sender, TappedRoutedEventArgs e)
    {
        if (sender is FrameworkElement element && element.Tag?.ToString() is { } tool)
        {
            ToolSelected?.Invoke(tool);
        }
    }
}
