using Microsoft.UI;
using Microsoft.UI.Composition;
using Microsoft.UI.Composition.SystemBackdrops;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using WinRT;

namespace AIWorkflowCenter.WinUI;

public sealed partial class MainWindow : Window
{
    private DesktopAcrylicController? _acrylicController;
    private SystemBackdropConfiguration? _configurationSource;
    private bool _useAcrylic = true;

    public MainWindow()
    {
        InitializeComponent();
        ExtendsContentIntoTitleBar = true;
        SetTitleBar(AppTitleBar);
        AppWindow.Resize(new Windows.Graphics.SizeInt32(1180, 760));
        Activated += Window_Activated;
        Closed += Window_Closed;

        if (!TrySetAcrylicBackdrop())
        {
            RootGrid.Background = new SolidColorBrush(Colors.Black);
        }

        UpdateDiagnostics();
    }

    private bool TrySetAcrylicBackdrop()
    {
        RemoveAcrylicBackdrop();

        if (!DesktopAcrylicController.IsSupported())
        {
            return false;
        }

        DispatcherQueue.EnsureSystemDispatcherQueue();
        _configurationSource = new SystemBackdropConfiguration
        {
            IsInputActive = true,
            Theme = SystemBackdropTheme.Dark
        };
        _acrylicController = new DesktopAcrylicController
        {
            Kind = DesktopAcrylicKind.Thin
        };
        _acrylicController.StateChanged += AcrylicController_StateChanged;
        _acrylicController.AddSystemBackdropTarget(this.As<ICompositionSupportsSystemBackdrop>());
        _acrylicController.SetSystemBackdropConfiguration(_configurationSource);
        return true;
    }

    private void RemoveAcrylicBackdrop()
    {
        if (_acrylicController != null)
        {
            _acrylicController.StateChanged -= AcrylicController_StateChanged;
            _acrylicController.Dispose();
            _acrylicController = null;
        }

        _configurationSource = null;
    }

    private void BackdropButton_Click(object sender, RoutedEventArgs e)
    {
        _useAcrylic = !_useAcrylic;
        BackdropButton.Content = _useAcrylic ? "Use solid fallback" : "Use Acrylic Thin";

        if (_useAcrylic)
        {
            RootGrid.Background = new SolidColorBrush(Colors.Transparent);
            if (!TrySetAcrylicBackdrop())
            {
                RootGrid.Background = new SolidColorBrush(Colors.Black);
            }
        }
        else
        {
            RemoveAcrylicBackdrop();
            RootGrid.Background = new SolidColorBrush(Colors.Black);
        }

        UpdateBackdropStatus();
    }

    private void AcrylicController_StateChanged(ISystemBackdropControllerWithTargets sender, object args)
    {
        DispatcherQueue.TryEnqueue(UpdateBackdropStatus);
    }

    private void Window_Activated(object sender, WindowActivatedEventArgs args)
    {
        if (_configurationSource != null)
        {
            _configurationSource.IsInputActive = args.WindowActivationState != WindowActivationState.Deactivated;
        }

        UpdateBackdropStatus();
    }

    private void Window_Closed(object sender, WindowEventArgs args)
    {
        RemoveAcrylicBackdrop();
        Activated -= Window_Activated;
        Closed -= Window_Closed;
    }

    private void UpdateDiagnostics()
    {
        DiagnosticsText.Text = $"Windows {Environment.OSVersion.Version} | Acrylic supported: {DesktopAcrylicController.IsSupported()}";
        UpdateBackdropStatus();
    }

    private void UpdateBackdropStatus()
    {
        if (!_useAcrylic)
        {
            BackdropStatusText.Text = "Backdrop: solid Windows fallback";
            return;
        }

        if (_acrylicController is ISystemBackdropControllerWithTargets controller)
        {
            var state = controller.State.ToString();
            BackdropStatusText.Text = state == "Active"
                ? "Acrylic Thin: Active"
                : $"Acrylic Thin: {state} (solid fallback)";
            return;
        }

        BackdropStatusText.Text = DesktopAcrylicController.IsSupported()
            ? "Acrylic Thin: initialization failed"
            : "Acrylic Thin: unsupported by Windows";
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
            ? "Acrylic Thin and translucent cards"
            : "Page shell only";
        PlaceholderText.Text = $"{page} will be built in a later iteration.";
    }
}
