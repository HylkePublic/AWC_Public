using System;
using System.Diagnostics;
using System.IO;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace AIWorkflowCenter.WinUI;

public sealed partial class SettingsPage : UserControl
{
    private SettingsStore? _store;
    private AppSettings? _settings;
    private bool _initializing;

    public SettingsPage()
    {
        InitializeComponent();
        BuildChangelog();
    }

    private void BuildChangelog()
    {
        ChangelogList.Children.Clear();
        var textBrush = (Microsoft.UI.Xaml.Media.Brush)Application.Current.Resources["ConceptTextBrush"];
        var mutedBrush = (Microsoft.UI.Xaml.Media.Brush)Application.Current.Resources["ConceptMutedBrush"];
        var first = true;
        foreach (var (version, entries) in AppVersion.Changelog)
        {
            ChangelogList.Children.Add(new TextBlock
            {
                Text = version,
                Foreground = textBrush,
                FontWeight = Microsoft.UI.Text.FontWeights.SemiBold,
                FontSize = 14,
                Margin = new Thickness(0, first ? 0 : 12, 0, 2),
                TextWrapping = TextWrapping.Wrap
            });
            first = false;
            foreach (var entry in entries)
            {
                ChangelogList.Children.Add(new TextBlock
                {
                    Text = "• " + entry,
                    Foreground = mutedBrush,
                    FontSize = 12,
                    TextWrapping = TextWrapping.Wrap
                });
            }
        }
    }

    public event Action<string>? ThemeChanged;
    public event Action<string>? TileModeChanged;
    public event Action? RestartRequested;
    public event Action? ExitRequested;
    public event Action? GpuLockChanged;

    public void Initialize(Window owner, SettingsStore store, AppSettings settings)
    {
        _store = store;
        _settings = settings;
        _initializing = true;
        ThemeSelector.Items.Clear();
        foreach (var preset in ThemeCatalog.Presets)
        {
            ThemeSelector.Items.Add(new ComboBoxItem { Content = preset.Label, Tag = preset.Name });
        }

        SelectValue(ThemeSelector, settings.Theme);
        SelectValue(TileModeSelector, settings.TileMode);
        InitializePathRow(LlamaPathRow, owner, store, settings);
        InitializePathRow(OpenWebUiPathRow, owner, store, settings);
        InitializePathRow(ComfyPathRow, owner, store, settings);
        InitializePathRow(ChatterboxPathRow, owner, store, settings);
        GpuLockGraphicsToggle.IsOn = settings.GpuLockGraphics;
        GpuLockMemoryToggle.IsOn = settings.GpuLockMemory;
        var helperInstalled = GpuClockLock.IsTaskInstalled();
        GpuLockStatusText.Text = helperInstalled
            ? string.Empty
            : "Helper missing: run tools\\InstallGpuClockTask.ps1 as admin once.";
        GpuLockStatusText.Visibility = helperInstalled ? Visibility.Collapsed : Visibility.Visible;
        var maxClocks = GpuClockLock.QueryMaxClocks();
        GpuMaxGraphicsText.Text = maxClocks.HasValue ? $"max {maxClocks.Value.Graphics} MHz" : "max n/a";
        GpuMaxMemoryText.Text = maxClocks.HasValue ? $"max {maxClocks.Value.Memory} MHz" : "max n/a";
        _initializing = false;
    }

    public void SetStatus(string message)
    {
        SettingsStatusText.Text = message;
    }

    public void RefreshPaths()
    {
        LlamaPathRow.Refresh();
        OpenWebUiPathRow.Refresh();
        ComfyPathRow.Refresh();
    }

    private void InitializePathRow(ServicePathRow row, Window owner, SettingsStore store, AppSettings settings)
    {
        row.StatusMessage -= SetStatus;
        row.StatusMessage += SetStatus;
        row.Initialize(owner, store, settings);
    }

    private void ThemeSelector_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (_initializing || _settings == null || ThemeSelector.SelectedItem is not ComboBoxItem item)
        {
            return;
        }

        _settings.Theme = ThemeCatalog.Get(item.Tag?.ToString()).Name;
        var saved = SaveSettings();
        ThemeChanged?.Invoke(_settings.Theme);
        if (saved)
        {
            SetStatus($"Theme applied: {ThemeCatalog.Get(_settings.Theme).Label}.");
            ActivityLog.Write($"Theme applied: {ThemeCatalog.Get(_settings.Theme).Label}.");
        }
    }

    private void TileModeSelector_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (_initializing || _settings == null || TileModeSelector.SelectedItem is not ComboBoxItem item)
        {
            return;
        }

        _settings.TileMode = item.Tag?.ToString() == "icons" ? "icons" : "text";
        var saved = SaveSettings();
        TileModeChanged?.Invoke(_settings.TileMode);
        if (saved)
        {
            SetStatus($"Quick-action style applied: {_settings.TileMode}.");
            ActivityLog.Write($"Quick-action style applied: {_settings.TileMode}.");
        }
    }

    private void GpuLockToggle_Toggled(object sender, RoutedEventArgs e)
    {
        if (_initializing || _settings == null)
        {
            return;
        }

        _settings.GpuLockGraphics = GpuLockGraphicsToggle.IsOn;
        _settings.GpuLockMemory = GpuLockMemoryToggle.IsOn;
        if (!SaveSettings())
        {
            return;
        }

        var state = (_settings.GpuLockGraphics, _settings.GpuLockMemory) switch
        {
            (true, true) => "graphics + memory",
            (true, false) => "graphics only",
            (false, true) => "memory only",
            _ => "off",
        };
        SetStatus($"GPU clock lock: {state}.");
        ActivityLog.Write($"GPU clock lock setting: {state}.");
        GpuLockChanged?.Invoke();
    }

    private void OpenLogsButton_Click(object sender, RoutedEventArgs e)
    {
        if (_store == null)
        {
            return;
        }

        try
        {
            Directory.CreateDirectory(_store.LogsDirectory);
            Process.Start(new ProcessStartInfo
            {
                FileName = _store.LogsDirectory,
                UseShellExecute = true
            });
            SetStatus("Opened the local Logs folder.");
            ActivityLog.Write("Opened the local Logs folder.");
        }
        catch (Exception ex)
        {
            SetStatus($"Could not open the Logs folder: {ex.Message}");
        }
    }

    private void RestartButton_Click(object sender, RoutedEventArgs e)
    {
        RestartRequested?.Invoke();
    }

    private void ExitButton_Click(object sender, RoutedEventArgs e)
    {
        ExitRequested?.Invoke();
    }

    private bool SaveSettings()
    {
        if (_store == null || _settings == null)
        {
            return false;
        }

        try
        {
            _store.Save(_settings);
            return true;
        }
        catch (Exception ex)
        {
            SetStatus($"Could not save settings: {ex.Message}");
            return false;
        }
    }

    private static void SelectValue(ComboBox comboBox, string value)
    {
        foreach (var item in comboBox.Items)
        {
            if (item is ComboBoxItem comboItem && comboItem.Tag?.ToString() == value)
            {
                comboBox.SelectedItem = comboItem;
                return;
            }
        }

        if (comboBox.Items.Count > 0)
        {
            comboBox.SelectedIndex = 0;
        }
    }
}
