using System;
using System.Diagnostics;
using System.IO;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Windows.Storage.Pickers;
using WinRT.Interop;

namespace AIWorkflowCenter.WinUI;

public sealed partial class SettingsPage : UserControl
{
    private Window? _owner;
    private SettingsStore? _store;
    private AppSettings? _settings;
    private bool _initializing;

    public SettingsPage()
    {
        InitializeComponent();
        ChangelogText.Text =
            "WinUI 3 concept\n" +
            "• Runtime-growing deterministic telemetry with selectable time viewports.\n" +
            "• Compact service cards, native Acrylic Thin, and interactive window minimums.\n" +
            "• Settings ported from the PySide6 Appearance, Service Paths, Actions, Hotkeys, and Changelog sections.\n\n" +
            "The full Python/PySide6 changelog remains in app/launcher_config.py on the PySide6 branch.";
    }

    public event Action<string>? ThemeChanged;
    public event Action<string>? TileModeChanged;
    public event Action? RestartRequested;
    public event Action? ExitRequested;

    public void Initialize(Window owner, SettingsStore store, AppSettings settings)
    {
        _owner = owner;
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
        UpdatePathTexts();
        _initializing = false;
    }

    public void SetStatus(string message)
    {
        SettingsStatusText.Text = message;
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
        }
    }

    private async void BrowseButton_Click(object sender, RoutedEventArgs e)
    {
        if (_owner == null || _store == null || _settings == null ||
            sender is not Button button || button.Tag?.ToString() is not { } key)
        {
            return;
        }

        try
        {
            var picker = new FileOpenPicker
            {
                SuggestedStartLocation = PickerLocationId.Desktop
            };
            picker.FileTypeFilter.Add(".bat");
            InitializeWithWindow.Initialize(picker, WindowNative.GetWindowHandle(_owner));
            var file = await picker.PickSingleFileAsync();
            if (file == null)
            {
                return;
            }

            SetPath(key, file.Path);
            if (SaveSettings())
            {
                SetStatus("Service path saved locally. WinUI service control is not connected yet.");
            }
        }
        catch (Exception ex)
        {
            SetStatus($"Could not select the service path: {ex.Message}");
        }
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

    private void SetPath(string key, string path)
    {
        if (_settings == null)
        {
            return;
        }

        switch (key)
        {
            case "llama_bat":
                _settings.LlamaBat = path;
                break;
            case "openwebui_bat":
                _settings.OpenWebUiBat = path;
                break;
            case "comfy_bat":
                _settings.ComfyBat = path;
                break;
        }

        UpdatePathTexts();
    }

    private void UpdatePathTexts()
    {
        if (_settings == null)
        {
            return;
        }

        LlamaPathText.Text = DisplayPath(_settings.LlamaBat);
        OpenWebUiPathText.Text = DisplayPath(_settings.OpenWebUiBat);
        ComfyPathText.Text = DisplayPath(_settings.ComfyBat);
    }

    private static string DisplayPath(string path)
    {
        return string.IsNullOrWhiteSpace(path) ? "(not set)" : path;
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
