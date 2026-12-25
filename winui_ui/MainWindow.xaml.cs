using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;

namespace AIWorkflowCenter.WinUI;

public sealed partial class MainWindow : Window
{
    private bool _useAcrylic = true;

    public MainWindow()
    {
        InitializeComponent();
        AppWindow.Resize(new Windows.Graphics.SizeInt32(1180, 760));
    }

    private void BackdropButton_Click(object sender, RoutedEventArgs e)
    {
        _useAcrylic = !_useAcrylic;
        SystemBackdrop = _useAcrylic ? new DesktopAcrylicBackdrop() : null;
        BackdropButton.Content = _useAcrylic ? "Use solid fallback" : "Use Desktop Acrylic";
        BackdropStatusText.Text = _useAcrylic
            ? "Backdrop: native Desktop Acrylic"
            : "Backdrop: solid Windows fallback";
    }

    private void NavButton_Click(object sender, RoutedEventArgs e)
    {
        if (sender is not Button button || button.Tag?.ToString() is not { } page)
        {
            return;
        }

        var isDashboard = page == "Dashboard";
        DashboardPage.Visibility = isDashboard ? Visibility.Visible : Visibility.Collapsed;
        PlaceholderPage.Visibility = isDashboard ? Visibility.Collapsed : Visibility.Visible;
        PageTitleText.Text = page;
        PageSubtitleText.Text = isDashboard
            ? "Native Desktop Acrylic and translucent cards"
            : "Page shell only";
        PlaceholderText.Text = $"{page} will be built in a later iteration.";
    }
}
