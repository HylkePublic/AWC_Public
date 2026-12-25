using System;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Windows.Storage.Pickers;
using WinRT.Interop;

namespace AIWorkflowCenter.WinUI;

public sealed partial class ServicePathRow : UserControl
{
    private Window? _owner;
    private SettingsStore? _store;
    private AppSettings? _settings;
    private string _serviceName = string.Empty;
    private string _pathKey = string.Empty;

    public ServicePathRow()
    {
        InitializeComponent();
    }

    public event Action<string>? StatusMessage;

    public string ServiceName
    {
        get => _serviceName;
        set
        {
            _serviceName = value;
            if (LabelText != null)
            {
                LabelText.Text = value;
            }
        }
    }

    public string PathKey
    {
        get => _pathKey;
        set => _pathKey = value;
    }

    public void Initialize(Window owner, SettingsStore store, AppSettings settings)
    {
        _owner = owner;
        _store = store;
        _settings = settings;
        Refresh();
    }

    public void Refresh()
    {
        if (_settings == null || string.IsNullOrEmpty(_pathKey))
        {
            return;
        }

        var path = _settings.GetEffectiveServicePath(_pathKey);
        var valid = ServicePathDetector.IsValidBatchPath(path);
        PathText.Text = string.IsNullOrWhiteSpace(path) ? "(not set)" : path;
        StatusText.Text = valid ? "Found" : "Not found";
        StatusText.Foreground = (Brush)Application.Current.Resources[
            valid ? "TelemetryGoodBrush" : "TelemetryErrorBrush"];
    }

    private async void BrowseButton_Click(object sender, RoutedEventArgs e)
    {
        var owner = _owner;
        var store = _store;
        var settings = _settings;
        if (owner == null || store == null || settings == null)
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
            InitializeWithWindow.Initialize(picker, WindowNative.GetWindowHandle(owner));
            var file = await picker.PickSingleFileAsync();
            if (file == null)
            {
                return;
            }

            if (!ServicePathDetector.IsValidBatchPath(file.Path))
            {
                StatusMessage?.Invoke("Select a valid .bat file.");
                return;
            }

            settings.SetServicePath(_pathKey, file.Path);
            Refresh();
            Save(store, settings);
        }
        catch (Exception ex)
        {
            StatusMessage?.Invoke($"Could not select the service path: {ex.Message}");
        }
    }

    private void Save(SettingsStore store, AppSettings settings)
    {
        try
        {
            store.Save(settings);
            StatusMessage?.Invoke("Service path saved.");
            ActivityLog.Write($"Service path saved for {_serviceName}: {settings.GetEffectiveServicePath(_pathKey)}");
        }
        catch (Exception ex)
        {
            StatusMessage?.Invoke($"Could not save settings: {ex.Message}");
        }
    }
}
