using System;
using System.Collections.Generic;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;

namespace AIWorkflowCenter.WinUI;

public sealed partial class ServiceCard : UserControl
{
    private readonly DispatcherTimer _uptimeTimer;
    private ServiceController? _controller;
    private string _serviceKey = string.Empty;
    private string _serviceName = "Service";
    private string _status = "stopped";
    private TelemetryGauge? _cpuGauge;
    private TelemetryGauge? _ramGauge;
    private TelemetryGauge? _gpuGauge;

    public ServiceCard()
    {
        InitializeComponent();
        _uptimeTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1) };
        _uptimeTimer.Tick += UptimeTimer_Tick;
        Loaded += (_, _) => _uptimeTimer.Start();
        Unloaded += (_, _) => _uptimeTimer.Stop();
        UpdateDisplay();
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

    public void Initialize(ServiceController controller, string serviceKey)
    {
        _controller = controller;
        _serviceKey = serviceKey;
        controller.StatusChanged -= OnStatusChanged;
        controller.StatusChanged += OnStatusChanged;
        controller.UsageUpdated -= OnUsageUpdated;
        controller.UsageUpdated += OnUsageUpdated;
        EnsureGauges(serviceKey is "comfy" or "chatterbox");
        _status = controller.GetStatus(serviceKey);
        UpdateDisplay();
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

    private void EnsureGauges(bool includeGpu)
    {
        if (_cpuGauge != null)
        {
            return;
        }

        GaugeGrid.Children.Clear();
        GaugeGrid.ColumnDefinitions.Clear();
        GaugeGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(GaugeSlotWidth) });
        GaugeGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        GaugeGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(GaugeSlotWidth) });

        _cpuGauge = CreateGauge("CPU", "load", 0);
        _ramGauge = CreateGauge("RAM", "0.0 GB", 1);
        _gpuGauge = CreateGauge("GPU", "n/a", 2);
        GaugeGrid.Children.Add(_cpuGauge);
        GaugeGrid.Children.Add(_ramGauge);
        GaugeGrid.Children.Add(_gpuGauge);

        // Non-GPU services keep an invisible GPU slot so the CPU/RAM gauges
        // sit at identical positions on every card.
        if (!includeGpu)
        {
            _gpuGauge.Opacity = 0;
            _gpuGauge.IsHitTestVisible = false;
        }
    }

    private const double GaugeSlotWidth = 50;

    private TelemetryGauge CreateGauge(string label, string subtitle, int column)
    {
        var gauge = new TelemetryGauge
        {
            Label = label,
            Value = 0,
            Subtitle = subtitle,
            Width = GaugeSlotWidth,
            HorizontalAlignment = HorizontalAlignment.Stretch,
            Margin = new Thickness(0)
        };
        Grid.SetColumn(gauge, column);
        return gauge;
    }

    private void OnStatusChanged(string key, string state)
    {
        if (key != _serviceKey)
        {
            return;
        }
        _status = state;
        UpdateDisplay();
    }

    private void OnUsageUpdated(IReadOnlyDictionary<string, ServiceUsage> usage)
    {
        if (!usage.TryGetValue(_serviceKey, out var usage1))
        {
            return;
        }
        if (_cpuGauge != null)
        {
            _cpuGauge.Value = usage1.Cpu;
            _cpuGauge.Subtitle = "load";
        }
        if (_ramGauge != null)
        {
            _ramGauge.Value = usage1.RamPercent;
            _ramGauge.Subtitle = $"{usage1.RamBytes / 1073741824.0:0.0} GB";
        }
        if (_gpuGauge != null)
        {
            _gpuGauge.Value = usage1.Gpu ?? 0;
            _gpuGauge.Subtitle = usage1.Gpu.HasValue ? "util" : "n/a";
        }
    }

    private void StartButton_Click(object sender, RoutedEventArgs e)
    {
        if (_controller != null)
        {
            _ = _controller.StartServiceAsync(_serviceKey);
        }
    }

    private void StopButton_Click(object sender, RoutedEventArgs e)
    {
        if (_controller != null)
        {
            _ = _controller.StopServiceAsync(_serviceKey);
        }
    }

    private void RestartButton_Click(object sender, RoutedEventArgs e)
    {
        if (_controller != null)
        {
            _ = _controller.RestartServiceAsync(_serviceKey);
        }
    }

    private void UptimeTimer_Tick(object? sender, object e)
    {
        UpdateDisplay();
    }

    public void RefreshTheme()
    {
        UpdateDisplay();
        foreach (var child in GaugeGrid.Children)
        {
            if (child is TelemetryGauge gauge)
            {
                gauge.RefreshTheme();
            }
        }
    }

    private void UpdateDisplay()
    {
        if (StartButton == null || StateText == null)
        {
            return;
        }

        var busy = _controller?.IsBusy ?? false;
        var running = _status == "running";
        var transitional = _status is "starting" or "stopping";
        StartButton.Visibility = running || transitional ? Visibility.Collapsed : Visibility.Visible;
        StopButton.Visibility = running ? Visibility.Visible : Visibility.Collapsed;
        RestartButton.Visibility = running ? Visibility.Visible : Visibility.Collapsed;
        StartButton.IsEnabled = !busy && !transitional;
        StopButton.IsEnabled = !busy;
        RestartButton.IsEnabled = !busy;

        StateText.Text = _status switch
        {
            "running" => "RUNNING",
            "starting" => "STARTING",
            "stopping" => "STOPPING",
            "error" => "CHECK LOG",
            _ => "STOPPED",
        };
        var brushKey = _status switch
        {
            "running" => "TelemetryGoodBrush",
            "error" => "TelemetryErrorBrush",
            "starting" or "stopping" => "TelemetryWarningBrush",
            _ => "ConceptMutedBrush",
        };
        StateText.Foreground = (Brush)Application.Current.Resources[brushKey];
        TitleText.Text = _serviceName;
        UptimeText.Text = FormatUptime(_controller?.GetUptime(_serviceKey) ?? TimeSpan.Zero);
    }
}
