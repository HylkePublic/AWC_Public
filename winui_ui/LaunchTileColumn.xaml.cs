using System;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Column of three square launch tiles placed next to the service cards.
/// Each tile turns into a stop button for its respective service(s) while
/// they are running: LLM stack (llama + OpenWebUI), ComfyUI, and Everything
/// (becomes Stop all when all three services are running).
/// </summary>
public sealed partial class LaunchTileColumn : UserControl
{
    private readonly DispatcherTimer _refreshTimer;
    private ServiceController? _controller;
    private string _tileMode = "text";
    private bool _llmActive;
    private bool _comfyActive;
    private bool _allActive;
    private (bool Llm, bool Comfy, bool All, bool Busy, string Mode)? _lastState;

    public LaunchTileColumn()
    {
        InitializeComponent();
        _refreshTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1) };
        _refreshTimer.Tick += (_, _) => UpdateTiles();
    }

    public void Initialize(ServiceController controller)
    {
        _controller = controller;
        controller.StatusChanged -= OnStatusChanged;
        controller.StatusChanged += OnStatusChanged;
        _lastState = null;
        UpdateTiles();
        _refreshTimer.Start();
    }

    public void ApplyTileMode(string mode)
    {
        _tileMode = mode == "icons" ? "icons" : "text";
        UpdateTiles();
    }

    private void OnStatusChanged(string key, string state) => UpdateTiles();

    private bool IsActive(string key) =>
        _controller!.GetStatus(key) is "running" or "starting";

    private void UpdateTiles()
    {
        if (_controller == null)
        {
            return;
        }
        _llmActive = IsActive("llama") || IsActive("openwebui");
        _comfyActive = IsActive("comfy");
        _allActive = IsActive("llama") && IsActive("openwebui") && IsActive("comfy");
        var busy = _controller.IsBusy;
        var state = (_llmActive, _comfyActive, _allActive, busy, _tileMode);
        if (_lastState == state)
        {
            return;
        }
        _lastState = state;

        SetTile(LlmTile, _llmActive, "LLM stack", "Stop LLM",
            "Launch LLM stack (llama server + OpenWebUI)", "Stop llama server and OpenWebUI", busy, launchBorderKey: "TelemetryGoodBrush");
        SetTile(ComfyTile, _comfyActive, "ComfyUI", "Stop Comfy",
            "Launch ComfyUI", "Stop ComfyUI", busy, launchBorderKey: "TelemetryGoodBrush");
        SetTile(EverythingTile, _allActive, "Everything", "Stop all",
            "Launch everything", "Stop all services", busy, launchBorderKey: "TelemetryWarningBrush");
    }

    private void SetTile(Button tile, bool stopMode, string launchLabel, string stopLabel,
        string launchTip, string stopTip, bool busy, string launchBorderKey)
    {
        var resources = Application.Current.Resources;
        var iconBrush = (Brush)resources[
            stopMode ? "TelemetryErrorBrush" : "ConceptAccentBrush"];
        tile.BorderBrush = stopMode
            ? (Brush)resources["TelemetryErrorBrush"]
            : (Brush)resources[launchBorderKey];
        var panel = new StackPanel
        {
            Spacing = 4,
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center
        };
        panel.Children.Add(new FontIcon
        {
            Glyph = stopMode ? "\uE71A" : "\uE768",
            FontSize = _tileMode == "icons" ? 26 : 20,
            Foreground = iconBrush
        });
        if (_tileMode != "icons")
        {
            panel.Children.Add(new TextBlock
            {
                Text = stopMode ? stopLabel : launchLabel,
                FontSize = 11,
                MaxWidth = 70,
                TextWrapping = TextWrapping.Wrap,
                TextAlignment = TextAlignment.Center,
                Foreground = (Brush)Application.Current.Resources["ConceptTextBrush"]
            });
        }
        tile.Content = panel;
        ToolTipService.SetToolTip(tile, stopMode ? stopTip : launchTip);
        tile.IsEnabled = stopMode || !busy;
    }

    private void LlmTile_Click(object sender, RoutedEventArgs e)
    {
        if (_controller == null)
        {
            return;
        }
        if (_llmActive)
        {
            _ = _controller.StopLlmStackAsync();
        }
        else
        {
            _ = _controller.LaunchLlmStackAsync();
        }
    }

    private void ComfyTile_Click(object sender, RoutedEventArgs e)
    {
        if (_controller == null)
        {
            return;
        }
        if (_comfyActive)
        {
            _ = _controller.StopServiceAsync("comfy");
        }
        else
        {
            _ = _controller.StartServiceAsync("comfy");
        }
    }

    private void EverythingTile_Click(object sender, RoutedEventArgs e)
    {
        if (_controller == null)
        {
            return;
        }
        if (_allActive)
        {
            _ = _controller.StopAllAsync();
        }
        else
        {
            _ = _controller.LaunchAllAsync();
        }
    }
}
