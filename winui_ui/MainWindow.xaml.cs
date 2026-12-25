using Microsoft.UI;
using Microsoft.UI.Composition;
using Microsoft.UI.Composition.SystemBackdrops;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Windowing;
using WinRT;

namespace AIWorkflowCenter.WinUI;

public sealed partial class MainWindow : Window
{
    private const int MinimumWindowWidth = 800;
    private const int MinimumWindowHeight = 600;

    private DesktopAcrylicController? _acrylicController;
    private SystemBackdropConfiguration? _configurationSource;
    private Button? _activeNavButton;
    private WindowSizeLimits? _sizeLimits;
    private bool _useAcrylic = true;

    public MainWindow()
    {
        InitializeComponent();
        ExtendsContentIntoTitleBar = true;
        SetTitleBar(AppTitleBar);
        SetActiveNavButton(DashboardNavButton);
        LlamaCard.SetSampleTelemetry(42, 67, "10.7 GB");
        OpenWebUiCard.SetSampleTelemetry(22, 31, "4.9 GB");
        ComfyUiCard.SetSampleTelemetry(73, 58, "9.2 GB", 86, "9.2 GB");
        if (AppWindow.Presenter is OverlappedPresenter presenter)
        {
            presenter.PreferredMinimumWidth = MinimumWindowWidth;
            presenter.PreferredMinimumHeight = MinimumWindowHeight;
        }

        _sizeLimits = new WindowSizeLimits(this, MinimumWindowWidth, MinimumWindowHeight);
        AppWindow.Resize(new Windows.Graphics.SizeInt32(1180, 760));
        Closed += Window_Closed;

        if (!TrySetAcrylicBackdrop())
        {
            SetRootBackground("ConceptSolidBrush");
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
            SetRootBackground("ConceptShellBrush");
            if (!TrySetAcrylicBackdrop())
            {
                SetRootBackground("ConceptSolidBrush");
            }
        }
        else
        {
            RemoveAcrylicBackdrop();
            SetRootBackground("ConceptSolidBrush");
        }

        UpdateBackdropStatus();
    }

    private void AcrylicController_StateChanged(ISystemBackdropControllerWithTargets sender, object args)
    {
        DispatcherQueue.TryEnqueue(UpdateBackdropStatus);
    }

    private void Window_Closed(object sender, WindowEventArgs args)
    {
        _sizeLimits?.Dispose();
        _sizeLimits = null;
        RemoveAcrylicBackdrop();
        Closed -= Window_Closed;
    }

    private void SetRootBackground(string resourceKey)
    {
        RootGrid.Background = (Brush)Application.Current.Resources[resourceKey];
    }

    private void SetActiveNavButton(Button button)
    {
        if (_activeNavButton != null)
        {
            _activeNavButton.Background = new SolidColorBrush(Colors.Transparent);
            _activeNavButton.BorderBrush = (Brush)Application.Current.Resources["ConceptPillBorderBrush"];
        }

        _activeNavButton = button;
        button.Background = (Brush)Application.Current.Resources["ConceptAccentBrush"];
        button.BorderBrush = (Brush)Application.Current.Resources["ConceptAccentBrush"];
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

        SetActiveNavButton(button);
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
