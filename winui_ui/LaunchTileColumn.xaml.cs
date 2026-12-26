using System;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Grid of square launch tiles placed next to the service cards: LLM stack
/// (llama + OpenWebUI) and ComfyUI side by side, Everything below, and a
/// Restart-all tile that appears only when all four services are running.
/// Tiles turn into stop buttons for their service(s) while running.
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
        _allActive = IsActive("llama") && IsActive("openwebui") && IsActive("comfy") && IsActive("chatterbox");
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

        RestartAllTile.Visibility = _allActive ? Visibility.Visible : Visibility.Collapsed;
        if (_allActive)
        {
            var resources = Application.Current.Resources;
            var accent = (Brush)resources["TelemetryWarningBrush"];
            RestartAllTile.BorderBrush = accent;
            var panel = new StackPanel
            {
                Spacing = 4,
                HorizontalAlignment = HorizontalAlignment.Center,
                VerticalAlignment = VerticalAlignment.Center
            };
            panel.Children.Add(new FontIcon
            {
                Glyph = "\uE72C",
                FontSize = _tileMode == "icons" ? 26 : 20,
                Foreground = accent
            });
            if (_tileMode != "icons")
            {
                panel.Children.Add(new TextBlock
                {
                    Text = "Restart all",
                    FontSize = 11,
                    MaxWidth = 70,
                    TextWrapping = TextWrapping.Wrap,
                    TextAlignment = TextAlignment.Center,
                    Foreground = (Brush)resources["ConceptTextBrush"]
                });
            }
            RestartAllTile.Content = panel;
            ToolTipService.SetToolTip(RestartAllTile, "Restart all services");
            RestartAllTile.IsEnabled = !busy;
        }
    }

    private void SetTile(Button tile, bool stopMode, string launchLabel, string stopLabel,
        string launchTip, string stopTip, bool busy, string launchBorderKey)
    {
        var resources = Application.Current.Resources;
        var iconBrush = (Brush)resources[
            stopMode ? "TelemetryErrorBrush" : launchBorderKey];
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

    private void RestartAllTile_Click(object sender, RoutedEventArgs e)
    {
        if (_controller == null)
        {
            return;
        }
        _ = _controller.RestartAllAsync();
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
