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
        RootGrid.Loaded += RootGrid_Loaded;
        RootGrid.Loaded += RootGrid_SetupLoaded;
        var initialPresenter = OverlappedPresenter.Create();
        initialPresenter.PreferredMinimumWidth = 800;
        initialPresenter.PreferredMinimumHeight = 600;
        AppWindow.SetPresenter(initialPresenter);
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
        AppWindow.Resize(new Windows.Graphics.SizeInt32(1180, 760));
        Closed += Window_Closed;
        ApplyTheme(_settings.Theme);
        ApplyTileMode(_settings.TileMode);
        UpdateDiagnostics();
    }

    private void RootGrid_Loaded(object sender, RoutedEventArgs e)
    {
        RootGrid.Loaded -= RootGrid_Loaded;
        var dashboardVisibility = DashboardPage.Visibility;
        var settingsVisibility = SettingsPageView.Visibility;
        var placeholderVisibility = PlaceholderPage.Visibility;
        var currentTitle = PageTitleText.Text;
        var currentPlaceholder = PlaceholderText.Text;
        var contentWidth = 0.0;
        var contentHeight = 0.0;

        try
        {
            var sizes = new[]
            {
                MeasurePage(DashboardPage, "Dashboard"),
                MeasurePage(SettingsPageView, "Settings"),
                MeasurePage(PlaceholderPage, "Services")
            };
            foreach (var size in sizes)
            {
                contentWidth = Math.Max(contentWidth, size.Width);
                contentHeight = Math.Max(contentHeight, size.Height);
            }
        }
        finally
        {
            DashboardPage.Visibility = dashboardVisibility;
            SettingsPageView.Visibility = settingsVisibility;
            PlaceholderPage.Visibility = placeholderVisibility;
            PageTitleText.Text = currentTitle;
            PlaceholderText.Text = currentPlaceholder;
            PageContent.InvalidateMeasure();
        }

        ServiceCardRow.Measure(new Windows.Foundation.Size(double.PositiveInfinity, double.PositiveInfinity));
        contentWidth = Math.Max(
            contentWidth,
            ServiceCardRow.DesiredSize.Width + PageContent.Padding.Left + PageContent.Padding.Right);

        if (contentWidth <= 0 || contentHeight <= 0)
        {
            return;
        }

        var scale = RootGrid.XamlRoot?.RasterizationScale ?? 1.0;
        if (scale <= 0)
        {
            scale = 1.0;
        }

        var frameWidth = Math.Max(0, AppWindow.Size.Width - RootGrid.ActualWidth * scale);
        var frameHeight = Math.Max(0, AppWindow.Size.Height - RootGrid.ActualHeight * scale);
        var titleBarHeight = Math.Max(AppTitleBar.ActualHeight, AppTitleBar.DesiredSize.Height);
        var requiredWidth = (int)Math.Ceiling((SidebarBorder.ActualWidth + contentWidth) * scale + frameWidth);
        var requiredHeight = (int)Math.Ceiling((titleBarHeight + contentHeight) * scale + frameHeight);
        var workArea = DisplayArea.GetFromWindowId(AppWindow.Id, DisplayAreaFallback.Nearest)?.WorkArea;
        var minimumWidth = workArea.HasValue ? Math.Min(requiredWidth, workArea.Value.Width) : requiredWidth;
        var minimumHeight = workArea.HasValue ? Math.Min(requiredHeight, workArea.Value.Height) : requiredHeight;
        var presenter = OverlappedPresenter.Create();
        presenter.PreferredMinimumWidth = minimumWidth;
        presenter.PreferredMinimumHeight = minimumHeight;
        AppWindow.SetPresenter(presenter);
        ExtendsContentIntoTitleBar = true;
        SetTitleBar(AppTitleBar);
        AppWindow.Resize(new Windows.Graphics.SizeInt32(minimumWidth, minimumHeight));

        if (workArea.HasValue)
        {
            var x = workArea.Value.X + Math.Max(0, (workArea.Value.Width - minimumWidth) / 2);
            var y = workArea.Value.Y + Math.Max(0, (workArea.Value.Height - minimumHeight) / 2);
            AppWindow.Move(new Windows.Graphics.PointInt32(x, y));
        }
    }

    private Windows.Foundation.Size MeasurePage(FrameworkElement page, string title)
    {
        DashboardPage.Visibility = Visibility.Collapsed;
        SettingsPageView.Visibility = Visibility.Collapsed;
        PlaceholderPage.Visibility = Visibility.Collapsed;
        page.Visibility = Visibility.Visible;
        PageTitleText.Text = title;
        if (ReferenceEquals(page, PlaceholderPage))
        {
            PlaceholderText.Text = title;
        }

        var width = double.PositiveInfinity;
        for (var pass = 0; pass < 3; pass++)
        {
            PageContent.Measure(new Windows.Foundation.Size(width, double.PositiveInfinity));
            width = PageContent.DesiredSize.Width;
        }

        return PageContent.DesiredSize;
    }

    private async void RootGrid_SetupLoaded(object sender, RoutedEventArgs e)
    {
        RootGrid.Loaded -= RootGrid_SetupLoaded;
        if (!_settings.RequiresSetup)
        {
            return;
        }

        try
        {
            var view = new SetupView();
            view.Initialize(this, _settingsStore, _settings);
            var dialog = new ContentDialog
            {
                XamlRoot = RootGrid.XamlRoot,
                Title = "First-Time Setup",
                Content = view,
                PrimaryButtonText = "Continue",
                CloseButtonText = "Exit",
                DefaultButton = ContentDialogButton.Primary,
                RequestedTheme = RootGrid.RequestedTheme
            };
            dialog.PrimaryButtonClick += (_, args) =>
            {
                if (!view.Save())
                {
                    args.Cancel = true;
                }
            };

            var result = await dialog.ShowAsync();
            if (result == ContentDialogResult.Primary)
            {
                SettingsPageView.RefreshPaths();
                return;
            }

            Close();
        }
        catch (Exception ex)
        {
            SettingsPageView.SetStatus($"Could not open setup: {ex.Message}");
        }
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
        RootGrid.Loaded -= RootGrid_Loaded;
        RootGrid.Loaded -= RootGrid_SetupLoaded;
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
        PlaceholderText.Text = page;
    }
}
