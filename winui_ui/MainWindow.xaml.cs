using System.Diagnostics;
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
    private const int FullHdWidth = 1920;
    private const int FullHdHeight = 1080;

    private readonly SettingsStore _settingsStore = new();
    private DesktopAcrylicController? _acrylicController;
    private SystemBackdropConfiguration? _configurationSource;
    private Button? _activeNavButton;
    private AppSettings _settings = new();
    private bool _useAcrylic = true;
    private bool _isLightTheme;

    public MainWindow()
    {
        InitializeComponent();
        var workArea = DisplayArea.GetFromWindowId(AppWindow.Id, DisplayAreaFallback.Nearest)?.WorkArea;
        var minimumWidth = workArea.HasValue ? Math.Min(FullHdWidth, workArea.Value.Width) : FullHdWidth;
        var minimumHeight = workArea.HasValue ? Math.Min(FullHdHeight, workArea.Value.Height) : FullHdHeight;
        var presenter = OverlappedPresenter.Create();
        presenter.PreferredMinimumWidth = minimumWidth;
        presenter.PreferredMinimumHeight = minimumHeight;
        AppWindow.SetPresenter(presenter);
        _settings = _settingsStore.Load();
        SettingsPageView.Initialize(this, _settingsStore, _settings);
        SettingsPageView.ThemeChanged += ApplyTheme;
        SettingsPageView.TileModeChanged += ApplyTileMode;
        SettingsPageView.RestartRequested += RestartApplication;
        SettingsPageView.ExitRequested += CloseApplication;
        ExtendsContentIntoTitleBar = true;
        SetTitleBar(AppTitleBar);
        SetActiveNavButton(DashboardNavButton);
        LlamaCard.SetSampleTelemetry(42, 67, "10.7 GB");
        OpenWebUiCard.SetSampleTelemetry(22, 31, "4.9 GB");
        ComfyUiCard.SetSampleTelemetry(73, 58, "9.2 GB", 86, "9.2 GB");
        AppWindow.Resize(new Windows.Graphics.SizeInt32(minimumWidth, minimumHeight));
        if (workArea.HasValue)
        {
            AppWindow.Move(new Windows.Graphics.PointInt32(workArea.Value.X, workArea.Value.Y));
        }

        Closed += Window_Closed;
        ApplyTheme(_settings.Theme);
        ApplyTileMode(_settings.TileMode);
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
            Theme = _isLightTheme ? SystemBackdropTheme.Light : SystemBackdropTheme.Dark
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

    private void ApplyTheme(string themeName)
    {
        var preset = ThemeCatalog.Get(themeName);
        _settings.Theme = preset.Name;
        ThemeManager.Apply(preset);
        _useAcrylic = preset.IsGlass;
        _isLightTheme = preset.IsLight;
        RootGrid.RequestedTheme = _isLightTheme ? ElementTheme.Light : ElementTheme.Dark;
        BackdropButton.IsEnabled = preset.IsGlass;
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

        DashboardTelemetryGraph.RefreshTheme();
        LlamaCard.RefreshTheme();
        OpenWebUiCard.RefreshTheme();
        ComfyUiCard.RefreshTheme();
        UpdateBackdropStatus();
    }

    private void ApplyTileMode(string mode)
    {
        _settings.TileMode = mode == "icons" ? "icons" : "text";
        LaunchEverythingButton.Content = CreateQuickActionContent("Launch everything", "\uE768");
        StopAllButton.Content = CreateQuickActionContent("Stop all", "\uE71A");
    }

    private object CreateQuickActionContent(string text, string glyph)
    {
        return _settings.TileMode == "icons"
            ? new FontIcon { Glyph = glyph, FontSize = 18 }
            : text;
    }

    private void RestartApplication()
    {
        try
        {
            var executable = Environment.ProcessPath;
            if (string.IsNullOrWhiteSpace(executable))
            {
                SettingsPageView.SetStatus("Could not restart: the application executable path is unavailable.");
                return;
            }

            Process.Start(new ProcessStartInfo
            {
                FileName = executable,
                UseShellExecute = true
            });
            Close();
        }
        catch (Exception ex)
        {
            SettingsPageView.SetStatus($"Could not restart the launcher: {ex.Message}");
        }
    }

    private void CloseApplication()
    {
        Close();
    }

    private void Window_Closed(object sender, WindowEventArgs args)
    {
        SettingsPageView.ThemeChanged -= ApplyTheme;
        SettingsPageView.TileModeChanged -= ApplyTileMode;
        SettingsPageView.RestartRequested -= RestartApplication;
        SettingsPageView.ExitRequested -= CloseApplication;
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
        var isSettings = page == "Settings";
        DashboardPage.Visibility = isDashboard ? Visibility.Visible : Visibility.Collapsed;
        SettingsPageView.Visibility = isSettings ? Visibility.Visible : Visibility.Collapsed;
        PlaceholderPage.Visibility = !isDashboard && !isSettings ? Visibility.Visible : Visibility.Collapsed;
        PageTitleText.Text = page;
        PageSubtitleText.Text = isDashboard
            ? "Acrylic Thin and translucent cards"
            : isSettings
                ? "Theme, service paths and app actions"
                : "Page shell only";
        PlaceholderText.Text = $"{page} will be built in a later iteration.";
    }
}
