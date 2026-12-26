using System;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace AIWorkflowCenter.WinUI;

public sealed partial class SetupView : UserControl
{
    private SettingsStore? _store;
    private AppSettings? _settings;

    public SetupView()
    {
        InitializeComponent();
    }

    public void Initialize(Window owner, SettingsStore store, AppSettings settings)
    {
        _store = store;
        _settings = settings;
        InitializePathRow(LlamaPathRow, owner, store, settings);
        InitializePathRow(OpenWebUiPathRow, owner, store, settings);
        InitializePathRow(ComfyPathRow, owner, store, settings);
        InitializePathRow(ChatterboxPathRow, owner, store, settings);
    }

    public bool Save()
    {
        if (_store == null || _settings == null)
        {
            return false;
        }

        try
        {
            _store.Save(_settings);
            SetupStatusText.Text = string.Empty;
            ActivityLog.Write("Settings saved from first-time setup.");
            return true;
        }
        catch (Exception ex)
        {
            SetStatus($"Could not save settings: {ex.Message}");
            return false;
        }
    }

    private void InitializePathRow(ServicePathRow row, Window owner, SettingsStore store, AppSettings settings)
    {
        row.StatusMessage -= SetStatus;
        row.StatusMessage += SetStatus;
        row.Initialize(owner, store, settings);
    }

    private void SetStatus(string message)
    {
        SetupStatusText.Text = message;
    }
}
