using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using Microsoft.UI;
using Microsoft.UI.Composition;
using Microsoft.UI.Composition.SystemBackdrops;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Controls.Primitives;
using Microsoft.UI.Xaml.Documents;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Windowing;
using WinRT;
using WinRT.Interop;

namespace AIWorkflowCenter.WinUI;

public sealed partial class MainWindow : Window
{
    private readonly SettingsStore _settingsStore = new();
    private ServiceController _controller = null!;
    private GpuClockLock _gpuClockLock = null!;
    private DesktopAcrylicController? _acrylicController;
    private SystemBackdropConfiguration? _configurationSource;
    private Button? _activeNavButton;
    private readonly DispatcherTimer _toolsHoverTimer = new() { Interval = TimeSpan.FromMilliseconds(250) };
    private readonly DispatcherTimer _toolsPollTimer = new() { Interval = TimeSpan.FromMilliseconds(200) };
    private bool _toolsOverlayOpen;
    private bool _hoveringTools;
    private readonly StackPanel _bellList = new() { Spacing = 8 };
    private AppSettings _settings = new();
    private bool _useAcrylic = true;
    private bool _isLightTheme;
    private int _lastWindowX = int.MinValue;
    private int _lastWindowY = int.MinValue;

    public MainWindow()
    {
        InitializeComponent();
        Title = AppVersion.TitleBarText;
        VersionText.Text = AppVersion.Version;
        var toolsPanel = new StackPanel { Spacing = 2, MinWidth = 190 };
        foreach (var (label, tag) in new[]
                 {
                     ("Data Viewer", "DataViewer"),
                     ("Image Extractor", "ImageExtractor"),
                     ("Diagnostics", "Diagnostics"),
                     ("Voice Cloning", "VoiceCloning"),
                     ("Voice Isolator", "VoiceIsolator"),
                 })
        {
            var item = new Button
            {
                Content = label,
                Tag = tag,
                Style = (Style)Application.Current.Resources["ToolMenuItemStyle"],
            };
            item.Click += ToolMenuItem_Click;
            toolsPanel.Children.Add(item);
        }
        ToolsOverlay.Content = toolsPanel;
        _toolsHoverTimer.Tick += (_, _) =>
        {
            _toolsHoverTimer.Stop();
            if (_hoveringTools && !_toolsOverlayOpen)
            {
                OpenToolsOverlay();
            }
        };
        _toolsPollTimer.Tick += (_, _) => ToolsPollTick();
        var bellHeader = new TextBlock
        {
            Text = "Notifications",
            FontSize = 14,
            FontWeight = Microsoft.UI.Text.FontWeights.SemiBold,
            Foreground = (Brush)Application.Current.Resources["ConceptTextBrush"],
            Margin = new Thickness(0, 0, 0, 2),
        };
        var bellPanel = new StackPanel { Spacing = 6 };
        bellPanel.Children.Add(bellHeader);
        bellPanel.Children.Add(new ScrollViewer { MaxHeight = 360, Width = 340, Content = _bellList });
        BellOverlay.Content = bellPanel;
        NoticeHub.UnseenChanged += OnUnseenChanged;
        UpdateBellTint();
        RootGrid.KeyDown += RootGrid_KeyDown;
        RootGrid.PointerPressed += RootGrid_PointerPressed;
        RootGrid.SizeChanged += (_, _) =>
        {
            PositionNoticeBanner();
            if (_toolsOverlayOpen)
            {
                PositionToolsOverlay();
            }
            if (BellOverlay.Visibility == Visibility.Visible)
            {
                PositionBellOverlay();
            }
        };
        RootGrid.Loaded += RootGrid_Loaded;
        RootGrid.Loaded += RootGrid_SetupLoaded;
        PageHostScroll.SizeChanged += (_, _) => UpdatePageHeights();
        var initialPresenter = OverlappedPresenter.Create();
        initialPresenter.PreferredMinimumWidth = 800;
        initialPresenter.PreferredMinimumHeight = 600;
        AppWindow.SetPresenter(initialPresenter);
        _settings = _settingsStore.Load();
        SettingsPageView.Initialize(this, _settingsStore, _settings);
        ActivityLog.Configure(_settingsStore.ActiveLogsDirectory, _settingsStore.BackupLogsDirectory, DispatcherQueue);
        _controller = new ServiceController(_settings, _settingsStore.ActiveLogsDirectory);
        _controller.ConfirmDestructive = ConfirmDestructiveAsync;
        var serviceKeys = new string[ServiceController.Specs.Length];
        for (var i = 0; i < ServiceController.Specs.Length; i++)
        {
            serviceKeys[i] = ServiceController.Specs[i].Key;
        }
        _gpuClockLock = new GpuClockLock(_settings, key => _controller.GetStatus(key), serviceKeys);
        _controller.StatusChanged += OnServiceStatusChanged;
        LlamaCard.Initialize(_controller, "llama");
        OpenWebUiCard.Initialize(_controller, "openwebui");
        ComfyUiCard.Initialize(_controller, "comfy");
        ChatterboxCard.Initialize(_controller, "chatterbox");
        ServicesPageView.Initialize(this, _controller, _settingsStore, _settings);
        ToolsPageView.ToolSelected += OnToolSelected;
        DataViewerPageView.Initialize(this);
        ExtractorPageView.Initialize(this, _settingsStore);
        DiagnosticsPageView.Initialize(_settingsStore, _settings, _controller, () =>
        {
            ShowPage("Settings");
            SetActiveNavButton(SettingsNavButton);
        });
        VoiceCloningPageView.Initialize(this, _settingsStore);
        VoiceIsolatorPageView.Initialize(this, _settingsStore);
        DashboardTileColumn.Initialize(_controller);
        DashboardActivityFeed.Initialize();
        DashboardActivityFeed.SuppressErrorNotices = () => _controller.IsAnyStarting;
        SettingsPageView.ThemeChanged += ApplyTheme;
        SettingsPageView.RestartRequested += RestartApplication;
        SettingsPageView.ExitRequested += CloseApplication;
        SettingsPageView.GpuLockChanged += OnGpuLockChanged;
        ExtendsContentIntoTitleBar = true;
        AppWindow.TitleBar.PreferredHeightOption = TitleBarHeightOption.Collapsed;
        SetTitleBar(TopMenuBar);
        SetActiveNavButton(DashboardNavButton);
        TopMenuBar.SizeChanged += (_, _) => UpdateBarPanel();
        AppWindow.Changed += OnAppWindowChanged;
        AppWindow.Resize(new Windows.Graphics.SizeInt32(1180, 760));
        Closed += Window_Closed;
        ApplyTheme(_settings.Theme);
    }

    /// <summary>
    /// Locks the dashboard and services pages to the scroll viewer viewport so
    /// their star rows absorb all leftover space and no scrollbar is needed.
    /// The reserved height must cover everything above the page: padding, the
    /// title block, the banner slot (height plus its negative margins) and the
    /// StackPanel spacing on both sides of the slot — missing the slot locks
    /// the page too tall and produces a permanent scrollbar.
    /// </summary>
    private void UpdatePageHeights()
    {
        var viewport = PageHostScroll.ViewportHeight;
        if (viewport <= 0)
        {
            return;
        }
        var reserved = PageContent.Padding.Top + PageContent.Padding.Bottom
            + TitleRow.ActualHeight + PageContent.Spacing;
        var height = Math.Max(0, viewport - reserved);
        if (double.IsNaN(DashboardPage.Height) || Math.Abs(DashboardPage.Height - height) > 0.5)
        {
            DashboardPage.Height = height;
        }
        if (double.IsNaN(ServicesPageView.Height) || Math.Abs(ServicesPageView.Height - height) > 0.5)
        {
            ServicesPageView.Height = height;
        }
        if (double.IsNaN(ExtractorPageView.Height) || Math.Abs(ExtractorPageView.Height - height) > 0.5)
        {
            ExtractorPageView.Height = height;
        }
    }

    private void RootGrid_Loaded(object sender, RoutedEventArgs e)
    {
        RootGrid.Loaded -= RootGrid_Loaded;
        PositionNoticeBanner();
        _controller.Start();
        _ = _controller.AdoptRunningServicesAsync();
        var dashboardVisibility = DashboardPage.Visibility;
        var settingsVisibility = SettingsPageView.Visibility;
        var servicesVisibility = ServicesPageView.Visibility;
        var toolsVisibility = ToolsPageView.Visibility;
        var dataViewerVisibility = DataViewerPageView.Visibility;
        var extractorVisibility = ExtractorPageView.Visibility;
        var diagnosticsVisibility = DiagnosticsPageView.Visibility;
        var voiceCloningVisibility = VoiceCloningPageView.Visibility;
        var voiceIsolatorVisibility = VoiceIsolatorPageView.Visibility;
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
                MeasurePage(ToolsPageView, "Tools"),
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
            ServicesPageView.Visibility = servicesVisibility;
            ToolsPageView.Visibility = toolsVisibility;
            DataViewerPageView.Visibility = dataViewerVisibility;
            ExtractorPageView.Visibility = extractorVisibility;
            DiagnosticsPageView.Visibility = diagnosticsVisibility;
            VoiceCloningPageView.Visibility = voiceCloningVisibility;
            VoiceIsolatorPageView.Visibility = voiceIsolatorVisibility;
            PlaceholderPage.Visibility = placeholderVisibility;
            PreviewCard.Visibility = Visibility.Visible;
            DashboardActivityCard.Visibility = Visibility.Visible;
            DispatcherQueue.TryEnqueue(UpdatePageHeights);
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
        var titleBarHeight = Math.Max(TopMenuBar.ActualHeight, TopMenuBar.DesiredSize.Height);
        var requiredWidth = (int)Math.Ceiling(Math.Max(contentWidth, TopMenuBar.DesiredSize.Width) * scale + frameWidth);
        var requiredHeight = (int)Math.Ceiling((titleBarHeight + contentHeight) * scale + frameHeight);
        var workArea = DisplayArea.GetFromWindowId(AppWindow.Id, DisplayAreaFallback.Nearest)?.WorkArea;
        var minimumWidth = workArea.HasValue ? Math.Min(requiredWidth, workArea.Value.Width) : requiredWidth;
        var minimumHeight = workArea.HasValue ? Math.Min(requiredHeight, workArea.Value.Height) : requiredHeight;
        var presenter = OverlappedPresenter.Create();
        presenter.PreferredMinimumWidth = minimumWidth;
        presenter.PreferredMinimumHeight = minimumHeight;
        AppWindow.SetPresenter(presenter);
        ExtendsContentIntoTitleBar = true;
        AppWindow.TitleBar.PreferredHeightOption = TitleBarHeightOption.Collapsed;
        SetTitleBar(TopMenuBar);
        AppWindow.Resize(new Windows.Graphics.SizeInt32(minimumWidth, minimumHeight));

        if (workArea.HasValue)
        {
            int x;
            int y;
            if (_settings.HasWindowPosition)
            {
                // Restore the previous session's position, clamped so the title
                // bar stays reachable even if the monitor layout changed.
                var savedPoint = new Windows.Graphics.PointInt32(_settings.WindowX, _settings.WindowY);
                var savedArea = DisplayArea.GetFromPoint(savedPoint, DisplayAreaFallback.Nearest)?.WorkArea ?? workArea.Value;
                var minX = savedArea.X - minimumWidth + 200;
                var maxX = savedArea.X + savedArea.Width - 200;
                if (minX > maxX)
                {
                    minX = maxX;
                }
                x = Math.Clamp(_settings.WindowX, minX, maxX);
                y = Math.Clamp(_settings.WindowY, savedArea.Y, savedArea.Y + Math.Max(0, savedArea.Height - 60));
            }
            else
            {
                x = workArea.Value.X + Math.Max(0, (workArea.Value.Width - minimumWidth) / 2);
                y = workArea.Value.Y + Math.Max(0, (workArea.Value.Height - minimumHeight) / 2);
            }
            AppWindow.Move(new Windows.Graphics.PointInt32(x, y));
            _lastWindowX = x;
            _lastWindowY = y;
        }
        UpdateMaximizeGlyph();
        DispatcherQueue.TryEnqueue(UpdateBarPanel);
    }

    private Windows.Foundation.Size MeasurePage(FrameworkElement page, string title)
    {
        DashboardPage.Visibility = Visibility.Collapsed;
        SettingsPageView.Visibility = Visibility.Collapsed;
        ServicesPageView.Visibility = Visibility.Collapsed;
        ToolsPageView.Visibility = Visibility.Collapsed;
        DataViewerPageView.Visibility = Visibility.Collapsed;
        ExtractorPageView.Visibility = Visibility.Collapsed;
        DiagnosticsPageView.Visibility = Visibility.Collapsed;
        VoiceCloningPageView.Visibility = Visibility.Collapsed;
        VoiceIsolatorPageView.Visibility = Visibility.Collapsed;
        PlaceholderPage.Visibility = Visibility.Collapsed;
        DashboardPage.Height = double.NaN;
        ServicesPageView.Height = double.NaN;
        ExtractorPageView.Height = double.NaN;
        PreviewCard.Visibility = Visibility.Collapsed;
        DashboardActivityCard.Visibility = Visibility.Collapsed;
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

    private TaskCompletionSource<bool>? _setupTcs;
    private SetupView? _setupView;

    private async void RootGrid_SetupLoaded(object sender, RoutedEventArgs e)
    {
        RootGrid.Loaded -= RootGrid_SetupLoaded;
        if (!_settings.RequiresSetup)
        {
            return;
        }

        try
        {
            _setupView = new SetupView();
            _setupView.Initialize(this, _settingsStore, _settings);
            SetupViewHost.Child = _setupView;

            var tcs = new TaskCompletionSource<bool>();
            _setupTcs = tcs;
            SetupOverlay.Visibility = Visibility.Visible;

            var confirmed = await tcs.Task;
            SetupViewHost.Child = null;
            _setupView = null;

            if (confirmed)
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

    private void SetupContinueButton_Click(object sender, RoutedEventArgs e)
    {
        if (_setupView != null)
        {
            // Continuing while paths are still unset counts as a skip; remember
            // it so the setup screen does not reappear on every launch.
            _settings.SetupSkipped = _settings.RequiresSetup;
            if (!_setupView.Save())
            {
                return; // Save failed; status is shown inside the SetupView.
            }
        }
        CompleteSetup(true);
    }

    private void SetupExitButton_Click(object sender, RoutedEventArgs e) => CompleteSetup(false);

    private void SetupCard_Tapped(object sender, TappedRoutedEventArgs e) => e.Handled = true;

    private void SetupOverlay_Tapped(object sender, TappedRoutedEventArgs e) => CompleteSetup(false);

    private void CompleteSetup(bool result)
    {
        SetupOverlay.Visibility = Visibility.Collapsed;
        var tcs = _setupTcs;
        _setupTcs = null;
        tcs?.TrySetResult(result);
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
        _acrylicController.AddSystemBackdropTarget(this.As<ICompositionSupportsSystemBackdrop>());
        _acrylicController.SetSystemBackdropConfiguration(_configurationSource);
        return true;
    }

    private void RemoveAcrylicBackdrop()
    {
        if (_acrylicController != null)
        {
            _acrylicController.Dispose();
            _acrylicController = null;
        }

        _configurationSource = null;
    }

    private void ApplyTheme(string themeName)
    {
        var preset = ThemeCatalog.Get(themeName);
        _settings.Theme = preset.Name;
        ThemeManager.Apply(preset);
        _useAcrylic = preset.IsGlass;
        _isLightTheme = preset.IsLight;
        RootGrid.RequestedTheme = _isLightTheme ? ElementTheme.Light : ElementTheme.Dark;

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

        ServicesPageView.RefreshTheme();
        LlamaCard.RefreshTheme();
        OpenWebUiCard.RefreshTheme();
        ComfyUiCard.RefreshTheme();
    }

    private TaskCompletionSource<bool>? _confirmTcs;

    /// <summary>
    /// In-app modal confirmation: dims the entire window and shows a glass
    /// card, instead of a ContentDialog (which opens as a separate Windows
    /// popup in unpackaged apps). Resolves true on the action button, false on
    /// Cancel, Escape, or a tap on the dimmed area.
    /// </summary>
    private Task<bool> ConfirmDestructiveAsync(string action, string subject, string detail)
    {
        var tcs = new TaskCompletionSource<bool>();
        _confirmTcs = tcs;
        ConfirmTitleText.Text = $"{action} {subject}?";
        ConfirmDetailText.Text = detail;
        ConfirmActionButton.Content = action;
        ConfirmOverlay.Visibility = Visibility.Visible;
        return tcs.Task;
    }

    private void CompleteConfirm(bool result)
    {
        ConfirmOverlay.Visibility = Visibility.Collapsed;
        var tcs = _confirmTcs;
        _confirmTcs = null;
        tcs?.TrySetResult(result);
    }

    private void ConfirmActionButton_Click(object sender, RoutedEventArgs e) => CompleteConfirm(true);

    private void ConfirmCancelButton_Click(object sender, RoutedEventArgs e) => CompleteConfirm(false);

    private void ConfirmCard_Tapped(object sender, TappedRoutedEventArgs e) => e.Handled = true;

    private void ConfirmOverlay_Tapped(object sender, TappedRoutedEventArgs e) => CompleteConfirm(false);

    private void RestartApplication()
    {
        try
        {
            ActivityLog.Write("Restarting launcher…");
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
        ActivityLog.Write("Exiting launcher.");
        Close();
    }

    private void OnServiceStatusChanged(string key, string state) => _ = _gpuClockLock.EvaluateAsync();

    private void OnGpuLockChanged() => _ = _gpuClockLock.EvaluateAsync();

    private void OnAppWindowChanged(AppWindow sender, AppWindowChangedEventArgs args)
    {
        if (args.DidPositionChange)
        {
            // Skip position tracking while maximized so closing the app in that
            // state does not persist the maximized coordinates; the restore
            // position equals the last tracked restored position anyway.
            var maximized = sender.Presenter is OverlappedPresenter p &&
                p.State == OverlappedPresenterState.Maximized;
            if (!maximized)
            {
                _lastWindowX = sender.Position.X;
                _lastWindowY = sender.Position.Y;
            }
        }
        UpdateMaximizeGlyph();
    }

    private void MinimizeButton_Click(object sender, RoutedEventArgs e)
    {
        if (AppWindow.Presenter is OverlappedPresenter presenter)
        {
            presenter.Minimize();
        }
    }

    private void MaximizeButton_Click(object sender, RoutedEventArgs e) => ToggleMaximize();

    private void CloseButton_Click(object sender, RoutedEventArgs e) => Close();

    private void ToggleMaximize()
    {
        if (AppWindow.Presenter is not OverlappedPresenter presenter)
        {
            return;
        }
        if (presenter.State == OverlappedPresenterState.Maximized)
        {
            presenter.Restore();
        }
        else
        {
            presenter.Maximize();
        }
    }

    private void UpdateMaximizeGlyph()
    {
        var maximized = AppWindow.Presenter is OverlappedPresenter presenter &&
            presenter.State == OverlappedPresenterState.Maximized;
        MaximizeButton.Content = maximized ? "\uE923" : "\uE922";
    }

    private void BellButton_Click(object sender, RoutedEventArgs e)
    {
        if (BellOverlay.Visibility == Visibility.Visible)
        {
            CloseBellOverlay();
        }
        else
        {
            // Opening the notification center marks everything as seen.
            NoticeHub.MarkAllSeen();
            RebuildBellList();
            PositionBellOverlay();
            BellOverlay.Visibility = Visibility.Visible;
            CloseToolsOverlay();
        }
    }

    private void CloseBellOverlay() => BellOverlay.Visibility = Visibility.Collapsed;

    /// <summary>
    /// Anchors the notice banner under the bell icon: right-aligned with a
    /// 10px margin from the window's right edge, 8px below the top bar
    /// (the overlay canvas origin is the bar's bottom edge).
    /// </summary>
    private void PositionNoticeBanner()
    {
        Canvas.SetLeft(PageNoticeBanner, Math.Max(0, RootGrid.ActualWidth - PageNoticeBanner.Width - 10));
        Canvas.SetTop(PageNoticeBanner, 8);
    }

    private void PositionBellOverlay()
    {
        // Right-aligned under the top bar with a 10px margin from the window's
        // right edge, mirroring the old flyout placement.
        Canvas.SetLeft(BellOverlay, Math.Max(0, RootGrid.ActualWidth - BellOverlay.Width - 10));
        Canvas.SetTop(BellOverlay, 8);
    }

    private void OpenToolsOverlay()
    {
        PositionToolsOverlay();
        ToolsOverlay.Visibility = Visibility.Visible;
        _toolsOverlayOpen = true;
        _toolsPollTimer.Start();
        CloseBellOverlay();
    }

    private void CloseToolsOverlay()
    {
        if (!_toolsOverlayOpen)
        {
            return;
        }
        ToolsOverlay.Visibility = Visibility.Collapsed;
        _toolsOverlayOpen = false;
        _toolsPollTimer.Stop();
    }

    private void PositionToolsOverlay()
    {
        // Left-aligned with the Tools tab, 8px below the top bar. The overlay
        // canvas lives in the row below the bar, so its origin is the bar's
        // bottom edge.
        var pos = ToolsNavButton.TransformToVisual(OverlayCanvas)
            .TransformPoint(new Windows.Foundation.Point(0, ToolsNavButton.ActualHeight));
        Canvas.SetLeft(ToolsOverlay, pos.X);
        Canvas.SetTop(ToolsOverlay, pos.Y + 8);
    }

    /// <summary>
    /// Click-outside dismiss for the notification center: any press that is not
    /// on the bell button itself (its Click toggles) or inside the overlay card
    /// closes it. Clicks pass through the empty overlay canvas to the page.
    /// </summary>
    private void RootGrid_PointerPressed(object sender, PointerRoutedEventArgs e)
    {
        if (BellOverlay.Visibility != Visibility.Visible)
        {
            return;
        }
        for (var current = e.OriginalSource as DependencyObject; current != null;
             current = VisualTreeHelper.GetParent(current))
        {
            if (current == BellOverlay || current == BellButton)
            {
                return;
            }
            if (current == RootGrid)
            {
                break;
            }
        }
        CloseBellOverlay();
    }

    private void OnUnseenChanged() => DispatcherQueue.TryEnqueue(UpdateBellTint);

    private void UpdateBellTint()
    {
        // The bell glyph itself carries the severity of the most severe unseen
        // notice: error red, warning yellow, info blue, success green.
        BellButton.Foreground = NoticeHub.UnseenTopKind switch
        {
            NoticeKind.Error => (Brush)Application.Current.Resources["TelemetryErrorBrush"],
            NoticeKind.Warning => (Brush)Application.Current.Resources["TelemetryWarningBrush"],
            NoticeKind.Info => (Brush)Application.Current.Resources["ConceptAccentBrush"],
            NoticeKind.Success => (Brush)Application.Current.Resources["TelemetryGoodBrush"],
            _ => (Brush)Application.Current.Resources["ConceptMutedBrush"],
        };
    }

    private void RebuildBellList()
    {
        _bellList.Children.Clear();
        var history = NoticeHub.History;
        var muted = (Brush)Application.Current.Resources["ConceptMutedBrush"];
        if (history.Count == 0)
        {
            _bellList.Children.Add(new TextBlock
            {
                Text = "No notifications yet.",
                Foreground = muted,
                TextWrapping = TextWrapping.Wrap,
            });
            return;
        }
        foreach (var entry in history)
        {
            var (argb, glyph) = NoticeStyle.ForBell(entry.Kind);
            var brush = ColorHelper.ToBrush(argb);
            var text = new TextBlock
            {
                TextWrapping = TextWrapping.Wrap,
                FontSize = 12,
                MaxWidth = 300,
            };
            text.Inlines.Add(new Run { Text = $"{entry.Time:HH:mm:ss}  ", Foreground = muted });
            text.Inlines.Add(new Run { Text = entry.Message, Foreground = brush });
            _bellList.Children.Add(new StackPanel
            {
                Orientation = Orientation.Horizontal,
                Spacing = 8,
                Children =
                {
                    new FontIcon
                    {
                        Glyph = glyph,
                        Foreground = brush,
                        FontSize = 12,
                        VerticalAlignment = VerticalAlignment.Top,
                        Margin = new Thickness(0, 2, 0, 0),
                    },
                    text,
                },
            });
        }
    }

    private void RootGrid_KeyDown(object sender, KeyRoutedEventArgs e)
    {
        // Escape dismisses the topmost in-window layer: the confirm modal,
        // then the tools dropdown / notification center overlays.
        if (e.Key == Windows.System.VirtualKey.Escape)
        {
            if (SetupOverlay.Visibility == Visibility.Visible)
            {
                CompleteSetup(false);
                e.Handled = true;
                return;
            }
            if (ConfirmOverlay.Visibility == Visibility.Visible)
            {
                CompleteConfirm(false);
                e.Handled = true;
                return;
            }
            if (_toolsOverlayOpen || BellOverlay.Visibility == Visibility.Visible)
            {
                CloseToolsOverlay();
                CloseBellOverlay();
                e.Handled = true;
                return;
            }
        }
        // Safety net: Alt+F4 closes the window even if the collapsed title bar
        // ever swallows the native system handling.
        if (e.Key == Windows.System.VirtualKey.F4 &&
            (Microsoft.UI.Input.InputKeyboardSource.GetKeyStateForCurrentThread(Windows.System.VirtualKey.Menu) &
             Windows.UI.Core.CoreVirtualKeyStates.Down) != 0)
        {
            Close();
        }
    }

    /// <summary>
    /// Sizes the two panel borders around the active tab, so the notch behind it
    /// keeps only the page's own layer stack (shell brush over acrylic) — an exact
    /// page-background match that flows seamlessly into the page below.
    /// </summary>
    private void UpdateBarPanel()
    {
        if (_activeNavButton == null || TopMenuBar.ActualWidth <= 0 || _activeNavButton.ActualWidth <= 0)
        {
            return;
        }
        var origin = _activeNavButton.TransformToVisual(TopMenuBar)
            .TransformPoint(new Windows.Foundation.Point(0, 0));
        BarPanelLeft.Width = Math.Max(0, origin.X);
        BarPanelRight.Width = Math.Max(0, TopMenuBar.ActualWidth - (origin.X + _activeNavButton.ActualWidth));
    }

    private void Window_Closed(object sender, WindowEventArgs args)
    {
        // Prefer the LIVE window rect: AppWindow.Changed can miss interactive
        // title-bar drags, which left the tracked position stale and made the
        // app reopen where it launched instead of where it was closed.
        // Skip while maximized so maximized coordinates are never persisted.
        var x = _lastWindowX;
        var y = _lastWindowY;
        var hwnd = WindowNative.GetWindowHandle(this);
        if (hwnd != IntPtr.Zero && !IsZoomed(hwnd) && GetWindowRect(hwnd, out var rect))
        {
            x = rect.Left;
            y = rect.Top;
        }
        if (x != int.MinValue && y != int.MinValue)
        {
            try
            {
                _settings.WindowX = x;
                _settings.WindowY = y;
                _settingsStore.Save(_settings);
            }
            catch (IOException)
            {
            }
        }
        AppWindow.Changed -= OnAppWindowChanged;
        NoticeHub.UnseenChanged -= OnUnseenChanged;
        RootGrid.Loaded -= RootGrid_Loaded;
        RootGrid.Loaded -= RootGrid_SetupLoaded;
        _gpuClockLock.RevertOnExit();
        _controller.StatusChanged -= OnServiceStatusChanged;
        _controller.Dispose();
        SettingsPageView.ThemeChanged -= ApplyTheme;
        SettingsPageView.RestartRequested -= RestartApplication;
        SettingsPageView.ExitRequested -= CloseApplication;
        SettingsPageView.GpuLockChanged -= OnGpuLockChanged;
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
            _activeNavButton.Foreground = (Brush)Application.Current.Resources["ConceptMutedBrush"];
            _activeNavButton.BorderBrush = new SolidColorBrush(Colors.Transparent);
        }

        // Active tab: accent text only. Background stays transparent so the shell
        // brush RootGrid already paints behind the bar shows through unchanged
        // (a second fill here double-darkened the tab vs the page area), and no
        // underline so the tab flows into the page background.
        _activeNavButton = button;
        button.Foreground = (Brush)Application.Current.Resources["ConceptAccentBrush"];
        button.BorderBrush = new SolidColorBrush(Colors.Transparent);
        UpdateBarPanel();
    }

    private void NavButton_Click(object sender, RoutedEventArgs e)
    {
        if (sender is not Button button || button.Tag?.ToString() is not { } page)
        {
            return;
        }

        CloseToolsOverlay();
        CloseBellOverlay();
        ShowPage(page);
        SetActiveNavButton(button);
    }

    private void OnToolSelected(string tool)
    {
        ShowPage(tool);
        SetActiveNavButton(ToolsNavButton);
    }

    private void ToolMenuItem_Click(object sender, RoutedEventArgs e)
    {
        if (sender is Button item && item.Tag?.ToString() is { } tool)
        {
            CloseToolsOverlay();
            OnToolSelected(tool);
        }
    }

    private void ToolsTab_PointerEntered(object sender, PointerRoutedEventArgs e)
    {
        _hoveringTools = true;
        if (!_toolsOverlayOpen)
        {
            _toolsHoverTimer.Start();
        }
    }

    private void ToolsTab_PointerExited(object sender, PointerRoutedEventArgs e)
    {
        _hoveringTools = false;
        _toolsHoverTimer.Stop();
    }

    private void NavTab_PointerEntered(object sender, PointerRoutedEventArgs e)
    {
        // Moving onto a neighboring tab cancels the tools dropdown immediately
        // so it never blocks the hover states of the buttons next to it.
        CloseToolsOverlay();
    }

    /// <summary>
    /// While the tools dropdown is open, poll the physical cursor position and
    /// close the overlay once the cursor leaves the tab + overlay card zone.
    /// Kept (rather than pure event tracking) because the cursor can cross the
    /// gap between the tab and the card without entering either.
    /// </summary>
    private void ToolsPollTick()
    {
        if (!_toolsOverlayOpen)
        {
            return;
        }
        var hwnd = WindowNative.GetWindowHandle(this);
        if (hwnd == IntPtr.Zero || !GetCursorPos(out var cursor))
        {
            return;
        }
        var origin = new POINT { X = 0, Y = 0 };
        if (!ClientToScreen(hwnd, ref origin))
        {
            return;
        }
        var scale = GetDpiForWindow(hwnd) / 96.0;
        if (!GetScreenRect(ToolsNavButton, origin, scale, out var tab))
        {
            return;
        }
        var onTab = cursor.X >= tab.Left && cursor.X <= tab.Right &&
            cursor.Y >= tab.Top && cursor.Y <= tab.Bottom;
        var inOverlay = false;
        if (GetScreenRect(ToolsOverlay, origin, scale, out var overlay))
        {
            // Extend the zone upward to the tab's bottom edge so the gap
            // between the tab and the card does not flicker the overlay shut.
            inOverlay = cursor.X >= overlay.Left - 12 && cursor.X <= overlay.Right + 12 &&
                cursor.Y >= tab.Bottom - 4 && cursor.Y <= overlay.Bottom + 12;
        }
        if (!onTab && !inOverlay)
        {
            CloseToolsOverlay();
        }
    }

    /// <summary>Screen-space rect of an element, using the same client-origin +
    /// DPI math as the cursor poll.</summary>
    private bool GetScreenRect(FrameworkElement element, POINT origin, double scale, out RECT rect)
    {
        rect = default;
        if (element.ActualWidth <= 0 || element.ActualHeight <= 0 ||
            element.Visibility != Visibility.Visible)
        {
            return false;
        }
        var pos = element.TransformToVisual(RootGrid)
            .TransformPoint(new Windows.Foundation.Point(0, 0));
        rect = new RECT
        {
            Left = (int)(origin.X + pos.X * scale),
            Top = (int)(origin.Y + pos.Y * scale),
            Right = (int)(origin.X + (pos.X + element.ActualWidth) * scale),
            Bottom = (int)(origin.Y + (pos.Y + element.ActualHeight) * scale),
        };
        return true;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct POINT { public int X; public int Y; }

    [StructLayout(LayoutKind.Sequential)]
    private struct RECT { public int Left; public int Top; public int Right; public int Bottom; }

    [DllImport("user32.dll")] private static extern bool GetCursorPos(out POINT lpPoint);
    [DllImport("user32.dll")] private static extern bool ClientToScreen(IntPtr hWnd, ref POINT lpPoint);
    [DllImport("user32.dll")] private static extern uint GetDpiForWindow(IntPtr hWnd);
    [DllImport("user32.dll")] private static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);
    [DllImport("user32.dll")] private static extern bool IsZoomed(IntPtr hWnd);

    private static string ToolDisplayName(string page) => page switch
    {
        "DataViewer" => "Data Viewer",
        "ImageExtractor" => "Image Extractor",
        "Diagnostics" => "Diagnostics",
        "VoiceCloning" => "Voice Cloning",
        "VoiceIsolator" => "Voice Isolator",
        _ => page
    };

    private void ShowPage(string page)
    {
        var isDashboard = page == "Dashboard";
        var isSettings = page == "Settings";
        var isServices = page == "Services";
        var isTools = page == "Tools";
        var isDataViewer = page == "DataViewer";
        var isExtractor = page == "ImageExtractor";
        var isDiagnostics = page == "Diagnostics";
        var isVoiceCloning = page == "VoiceCloning";
        var isVoiceIsolator = page == "VoiceIsolator";

        DashboardPage.Visibility = isDashboard ? Visibility.Visible : Visibility.Collapsed;
        SettingsPageView.Visibility = isSettings ? Visibility.Visible : Visibility.Collapsed;
        ServicesPageView.Visibility = isServices ? Visibility.Visible : Visibility.Collapsed;
        ToolsPageView.Visibility = isTools ? Visibility.Visible : Visibility.Collapsed;
        DataViewerPageView.Visibility = isDataViewer ? Visibility.Visible : Visibility.Collapsed;
        ExtractorPageView.Visibility = isExtractor ? Visibility.Visible : Visibility.Collapsed;
        DiagnosticsPageView.Visibility = isDiagnostics ? Visibility.Visible : Visibility.Collapsed;
        VoiceCloningPageView.Visibility = isVoiceCloning ? Visibility.Visible : Visibility.Collapsed;
        VoiceIsolatorPageView.Visibility = isVoiceIsolator ? Visibility.Visible : Visibility.Collapsed;
        PlaceholderPage.Visibility = Visibility.Collapsed;
        PageTitleText.Text = isDataViewer || isExtractor || isDiagnostics || isVoiceCloning || isVoiceIsolator ? ToolDisplayName(page) : page;

        if (isDashboard || isServices || isExtractor)
        {
            UpdatePageHeights();
        }
    }
}
