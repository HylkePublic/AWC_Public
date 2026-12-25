using System;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace AIWorkflowCenter.WinUI;

public sealed partial class ServiceCard : UserControl
{
    private readonly DispatcherTimer _uptimeTimer;
    private TimeSpan _uptime;
    private bool _isRunning;
    private string _serviceName = "Service";

    public ServiceCard()
    {
        InitializeComponent();
        _uptimeTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1) };
        _uptimeTimer.Tick += UptimeTimer_Tick;
        UpdatePreviewState();
    }

    public string ServiceName
    {
        get => _serviceName;
        set
        {
            _serviceName = value;
            if (TitleText != null)
            {
                TitleText.Text = value;
            }
        }
    }

    public void SetSampleTelemetry(
        double cpu,
        double ram,
        string ramSubtitle,
        double? gpu = null,
        string gpuSubtitle = "")
    {
        GaugeGrid.Children.Clear();
        GaugeGrid.ColumnDefinitions.Clear();

        var gaugeCount = gpu.HasValue ? 3 : 2;
        for (var i = 0; i < gaugeCount; i++)
        {
            GaugeGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        }

        var cpuGauge = CreateGauge("CPU", cpu, "load", 0);
        var ramGauge = CreateGauge("RAM", ram, ramSubtitle, 1);
        GaugeGrid.Children.Add(cpuGauge);
        GaugeGrid.Children.Add(ramGauge);

        if (gpu.HasValue)
        {
            var gpuGauge = CreateGauge("GPU", gpu.Value, gpuSubtitle, 2);
            GaugeGrid.Children.Add(gpuGauge);
        }
    }

    public static string FormatUptime(TimeSpan uptime)
    {
        var totalSeconds = Math.Max(0, (int)uptime.TotalSeconds);
        if (totalSeconds < 60)
        {
            return $"{totalSeconds}s";
        }

        var totalMinutes = totalSeconds / 60;
        if (totalMinutes < 60)
        {
            return $"{totalMinutes}m";
        }

        return $"{totalMinutes / 60}h {totalMinutes % 60}m";
    }

    private TelemetryGauge CreateGauge(string label, double value, string subtitle, int column)
    {
        var gauge = new TelemetryGauge
        {
            Label = label,
            Value = value,
            Subtitle = subtitle,
            HorizontalAlignment = HorizontalAlignment.Stretch,
            Margin = new Thickness(2, 0, 2, 0)
        };
        Grid.SetColumn(gauge, column);
        return gauge;
    }

    private void StartButton_Click(object sender, RoutedEventArgs e)
    {
        _isRunning = true;
        _uptime = TimeSpan.Zero;
        _uptimeTimer.Start();
        UpdatePreviewState();
    }

    private void StopButton_Click(object sender, RoutedEventArgs e)
    {
        _isRunning = false;
        _uptime = TimeSpan.Zero;
        _uptimeTimer.Stop();
        UpdatePreviewState();
    }

    private void RestartButton_Click(object sender, RoutedEventArgs e)
    {
        _uptime = TimeSpan.Zero;
        _isRunning = true;
        _uptimeTimer.Stop();
        _uptimeTimer.Start();
        UpdatePreviewState();
    }

    private void UptimeTimer_Tick(object? sender, object e)
    {
        _uptime = _uptime.Add(TimeSpan.FromSeconds(1));
        UptimeText.Text = FormatUptime(_uptime);
    }

    public void RefreshTheme()
    {
        UpdatePreviewState();
        foreach (var child in GaugeGrid.Children)
        {
            if (child is TelemetryGauge gauge)
            {
                gauge.RefreshTheme();
            }
        }
    }

    private void UpdatePreviewState()
    {
        StartButton.Visibility = _isRunning ? Visibility.Collapsed : Visibility.Visible;
        StopButton.Visibility = _isRunning ? Visibility.Visible : Visibility.Collapsed;
        RestartButton.Visibility = _isRunning ? Visibility.Visible : Visibility.Collapsed;
        StateText.Text = _isRunning ? "RUNNING - LOCAL" : "STOPPED - LOCAL";
        StateText.Foreground = (Microsoft.UI.Xaml.Media.Brush)Application.Current.Resources[
            _isRunning ? "TelemetryGoodBrush" : "ConceptMutedBrush"];
        UptimeText.Text = FormatUptime(_uptime);
        TitleText.Text = _serviceName;
    }
}
