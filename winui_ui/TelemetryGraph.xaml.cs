using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Windows.Foundation;
using Path = Microsoft.UI.Xaml.Shapes.Path;

namespace AIWorkflowCenter.WinUI;

public sealed partial class TelemetryGraph : UserControl
{
    private const int DefaultVisibleSampleCount = 150;
    private const int MaxPaintPoints = 600;
    private const double SampleIntervalSeconds = 2;
    private const double PlotLeft = 48;
    private const double PlotRight = 16;
    private const double PlotTop = 10;
    private const double PlotBottom = 30;
    private static readonly string[] ServiceOrder = { "llama", "openwebui", "comfy" };
    private static readonly double[] CpuDash = { 1, 3 };
    private static readonly double[] GpuDash = { 6, 3 };
    private readonly Dictionary<string, List<TelemetrySample>> _samples = new();
    private readonly DispatcherTimer _sampleTimer;
    private readonly DateTime _startedAt = DateTime.Now;
    private string _selectedService = "all";
    private int _nextSampleIndex;
    private int _visibleSampleCount = DefaultVisibleSampleCount;
    private bool _showTotalUptime;
    private int _panOffset;
    private bool _isDragging;
    private double _dragStartX;
    private int _dragStartPan;

    public TelemetryGraph()
    {
        InitializeComponent();
        GraphSurface.PointerPressed += GraphSurface_PointerPressed;
        GraphSurface.PointerMoved += GraphSurface_PointerMoved;
        GraphSurface.PointerReleased += GraphSurface_PointerReleased;
        GraphSurface.PointerCanceled += GraphSurface_PointerCanceled;
        GraphSurface.DoubleTapped += GraphSurface_DoubleTapped;
        _samples["llama"] = new List<TelemetrySample>();
        _samples["openwebui"] = new List<TelemetrySample>();
        _samples["comfy"] = new List<TelemetrySample>();
        _sampleTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(SampleIntervalSeconds) };
        _sampleTimer.Tick += SampleTimer_Tick;
        AppendSamples();
        ServiceSelector.SelectedIndex = 0;
        RangeSelector.SelectedIndex = 0;
        BuildLegends();
        UpdateGraph();
    }

    private sealed record TelemetrySample(DateTime Timestamp, double Cpu, double Ram, double? Gpu);

    private void TelemetryGraph_Loaded(object sender, RoutedEventArgs e)
    {
        AppendSamples();
        if (!_sampleTimer.IsEnabled)
        {
            _sampleTimer.Start();
        }

        BuildLegends();
        UpdateGraph();
    }

    private void TelemetryGraph_Unloaded(object sender, RoutedEventArgs e)
    {
        _sampleTimer.Stop();
    }

    private void SampleTimer_Tick(object? sender, object e)
    {
        AppendSamples();
        UpdateGraph();
    }

    private void ServiceSelector_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (ServiceSelector.SelectedItem is ComboBoxItem item && item.Tag?.ToString() is { } service)
        {
            _selectedService = service;
        }

        _panOffset = 0;
        BuildLegends();
        UpdateGraph();
    }

    private void RangeSelector_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (RangeSelector.SelectedItem is ComboBoxItem item)
        {
            var tag = item.Tag?.ToString();
            _showTotalUptime = tag == "total";
            if (!_showTotalUptime && int.TryParse(tag, out var samples))
            {
                _visibleSampleCount = Math.Max(2, samples);
            }
        }

        _panOffset = 0;
        UpdateGraph();
    }

    private void GraphSurface_SizeChanged(object sender, SizeChangedEventArgs e)
    {
        UpdateGraph();
    }

    private void GraphSurface_PointerPressed(object sender, PointerRoutedEventArgs e)
    {
        var point = e.GetCurrentPoint(GraphSurface);
        _isDragging = true;
        _dragStartX = point.Position.X;
        _dragStartPan = _panOffset;
        GraphSurface.CapturePointer(e.Pointer);
        e.Handled = true;
    }

    private void GraphSurface_PointerMoved(object sender, PointerRoutedEventArgs e)
    {
        if (!_isDragging)
        {
            return;
        }

        var x = e.GetCurrentPoint(GraphSurface).Position.X;
        var plotWidth = Math.Max(1, GraphSurface.ActualWidth - PlotLeft - PlotRight);
        var delta = (x - _dragStartX) * GetViewportSampleCount() / plotWidth;
        _panOffset = ClampPan(_dragStartPan + (int)Math.Round(delta));
        UpdateGraph();
        e.Handled = true;
    }

    private void GraphSurface_PointerReleased(object sender, PointerRoutedEventArgs e)
    {
        StopDragging(e);
    }

    private void GraphSurface_PointerCanceled(object sender, PointerRoutedEventArgs e)
    {
        StopDragging(e);
    }

    private void GraphSurface_DoubleTapped(object sender, DoubleTappedRoutedEventArgs e)
    {
        _panOffset = 0;
        UpdateGraph();
        e.Handled = true;
    }

    private void StopDragging(PointerRoutedEventArgs e)
    {
        if (!_isDragging)
        {
            return;
        }

        _isDragging = false;
        GraphSurface.ReleasePointerCapture(e.Pointer);
        e.Handled = true;
    }

    private IEnumerable<string> VisibleServices()
    {
        return _selectedService == "all"
            ? ServiceOrder
            : ServiceOrder.Where(service => service == _selectedService);
    }

    private void AppendSamples()
    {
        var elapsed = Math.Max(0, (DateTime.Now - _startedAt).TotalSeconds);
        var targetIndex = (int)(elapsed / SampleIntervalSeconds);
        while (_nextSampleIndex <= targetIndex)
        {
            AddSample(_nextSampleIndex);
            _nextSampleIndex++;
        }
    }

    private void AddSample(int index)
    {
        var timestamp = _startedAt.AddSeconds(index * SampleIntervalSeconds);
        _samples["llama"].Add(new TelemetrySample(
            timestamp,
            Clamp(44 + 15 * Math.Sin(index / 11.0) + 5 * Math.Sin(index / 3.7)),
            Clamp(62 + 5 * Math.Sin(index / 17.0)),
            null));
        _samples["openwebui"].Add(new TelemetrySample(
            timestamp,
            Clamp(22 + 8 * Math.Sin(index / 13.0 + 1)),
            Clamp(31 + 4 * Math.Cos(index / 19.0)),
            null));
        _samples["comfy"].Add(new TelemetrySample(
            timestamp,
            Clamp(68 + 13 * Math.Sin(index / 9.0 + 2)),
            Clamp(56 + 7 * Math.Cos(index / 15.0)),
            Clamp(78 + 14 * Math.Sin(index / 7.0 + 0.5))));
    }

    private int GetLongestHistoryCount()
    {
        return VisibleServices()
            .Select(service => _samples[service].Count)
            .DefaultIfEmpty(0)
            .Max();
    }

    private int GetViewportSampleCount()
    {
        var count = _showTotalUptime ? GetLongestHistoryCount() : _visibleSampleCount;
        return Math.Max(2, count);
    }

    private int GetMaxPan()
    {
        return Math.Max(0, GetLongestHistoryCount() - GetViewportSampleCount());
    }

    private int ClampPan(int value)
    {
        return Math.Clamp(value, 0, GetMaxPan());
    }

    private List<TelemetrySample> GetVisibleSamples(string service)
    {
        var history = _samples[service];
        var end = Math.Max(0, history.Count - _panOffset);
        var start = Math.Max(0, end - GetViewportSampleCount());
        return history.GetRange(start, end - start);
    }

    private void BuildLegends()
    {
        if (ServiceLegend == null || MetricLegend == null)
        {
            return;
        }

        ServiceLegend.Children.Clear();
        foreach (var service in VisibleServices())
        {
            AddLegendItem(ServiceLegend, ServiceName(service), ServiceBrush(service), null);
        }

        MetricLegend.Children.Clear();
        var muted = ResourceBrush("ConceptMutedBrush");
        AddLegendItem(MetricLegend, "RAM % - solid", muted, null);
        AddLegendItem(MetricLegend, "CPU % - dotted", muted, CpuDash);
        AddLegendItem(MetricLegend, "GPU % - dashed", muted, GpuDash);
    }

    private static string FormatRuntime(TimeSpan uptime)
    {
        var totalSeconds = Math.Max(0, (int)uptime.TotalSeconds);
        var hours = totalSeconds / 3600;
        var minutes = totalSeconds / 60 % 60;
        var seconds = totalSeconds % 60;
        return $"{hours:00}:{minutes:00}:{seconds:00}";
    }

    private void UpdateStatusText()
    {
        var uptime = DateTime.Now - _startedAt;
        if (uptime < TimeSpan.Zero)
        {
            uptime = TimeSpan.Zero;
        }

        if (SampleCountText != null)
        {
            SampleCountText.Text = $"Samples: {GetLongestHistoryCount()} | Uptime: {FormatRuntime(uptime)}";
        }

        if (GraphHintText != null)
        {
            GraphHintText.Text = _panOffset > 0
                ? "Viewing older samples - double-click to return to latest"
                : "Drag left/right to pan - double-click to return to latest";
        }
    }

    public void RefreshTheme()
    {
        BuildLegends();
        UpdateGraph();
    }

    private void UpdateGraph()
    {
        UpdateStatusText();
        if (GraphSurface == null || GraphCanvas == null || GraphSurface.ActualWidth < 120 || GraphSurface.ActualHeight < 100)
        {
            return;
        }

        var services = VisibleServices().ToArray();
        if (services.Length == 0)
        {
            return;
        }

        var width = GraphSurface.ActualWidth;
        var height = GraphSurface.ActualHeight;
        var viewportSampleCount = GetViewportSampleCount();
        GraphCanvas.Width = width;
        GraphCanvas.Height = height;
        GraphCanvas.Children.Clear();

        var plotWidth = width - PlotLeft - PlotRight;
        var plotHeight = height - PlotTop - PlotBottom;
        var border = ResourceBrush("ConceptBorderBrush");
        var muted = ResourceBrush("ConceptMutedBrush");

        for (var i = 0; i <= 4; i++)
        {
            var y = PlotTop + plotHeight * i / 4;
            AddLine(PlotLeft, y, width - PlotRight, y, border, 1, null);
            AddText($"{100 - i * 25}%", 0, y - 8, 40, muted, TextAlignment.Right);
        }

        foreach (var service in services)
        {
            var samples = GetVisibleSamples(service);
            if (samples.Count < 2)
            {
                continue;
            }

            var brush = ServiceBrush(service);
            AddMetricSeries(samples, viewportSampleCount, plotWidth, plotHeight, selector => selector.Ram, brush, null);
            AddMetricSeries(samples, viewportSampleCount, plotWidth, plotHeight, selector => selector.Cpu, brush, CpuDash);
            if (service == "comfy")
            {
                AddMetricSeries(samples, viewportSampleCount, plotWidth, plotHeight, selector => selector.Gpu ?? 0, brush, GpuDash);
            }
        }

        var reference = GetVisibleSamples(services[0]);
        if (reference.Count < 2)
        {
            return;
        }

        var lastRight = double.NegativeInfinity;
        var denominator = Math.Max(1, viewportSampleCount - 1);
        for (var i = 0; i <= 4; i++)
        {
            var sampleIndex = (int)Math.Round((reference.Count - 1) * i / 4.0);
            var position = viewportSampleCount - reference.Count + sampleIndex;
            var x = PlotLeft + plotWidth * position / denominator;
            var labelLeft = Math.Max(PlotLeft, Math.Min(x - 36, width - 72));
            if (labelLeft < lastRight + 4)
            {
                continue;
            }

            AddText(reference[sampleIndex].Timestamp.ToString("HH:mm:ss"), labelLeft, PlotTop + plotHeight + 8, 72, muted, TextAlignment.Center);
            lastRight = labelLeft + 72;
        }
    }

    private void AddMetricSeries(
        List<TelemetrySample> samples,
        int viewportSampleCount,
        double plotWidth,
        double plotHeight,
        Func<TelemetrySample, double> selector,
        Brush brush,
        double[]? dash)
    {
        var step = Math.Max(1, (int)Math.Ceiling(samples.Count / (double)MaxPaintPoints));
        var figure = new PathFigure
        {
            StartPoint = PointFor(samples[0], 0, samples.Count, viewportSampleCount, plotWidth, plotHeight, selector),
            IsFilled = false
        };

        for (var i = step; i < samples.Count; i += step)
        {
            figure.Segments.Add(new LineSegment
            {
                Point = PointFor(samples[i], i, samples.Count, viewportSampleCount, plotWidth, plotHeight, selector)
            });
        }

        if ((samples.Count - 1) % step != 0)
        {
            var lastIndex = samples.Count - 1;
            figure.Segments.Add(new LineSegment
            {
                Point = PointFor(samples[lastIndex], lastIndex, samples.Count, viewportSampleCount, plotWidth, plotHeight, selector)
            });
        }

        var geometry = new PathGeometry();
        geometry.Figures.Add(figure);
        var path = new Path
        {
            Data = geometry,
            Stroke = brush,
            StrokeThickness = 2,
            StrokeLineJoin = PenLineJoin.Round,
            StrokeStartLineCap = PenLineCap.Round,
            StrokeEndLineCap = PenLineCap.Round
        };
        SetDash(path, dash);
        GraphCanvas.Children.Add(path);
    }

    private static Point PointFor(
        TelemetrySample sample,
        int index,
        int sampleCount,
        int viewportSampleCount,
        double plotWidth,
        double plotHeight,
        Func<TelemetrySample, double> selector)
    {
        var value = Clamp(selector(sample));
        var position = viewportSampleCount - sampleCount + index;
        var denominator = Math.Max(1, viewportSampleCount - 1);
        return new Point(
            PlotLeft + plotWidth * position / denominator,
            PlotTop + plotHeight * (1 - value / 100));
    }

    private void AddLegendItem(StackPanel panel, string text, Brush brush, double[]? dash)
    {
        var item = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 7 };
        var geometry = new PathGeometry();
        var figure = new PathFigure { StartPoint = new Point(0, 3), IsFilled = false };
        figure.Segments.Add(new LineSegment { Point = new Point(26, 3) });
        geometry.Figures.Add(figure);
        var line = new Path
        {
            Data = geometry,
            Width = 26,
            Height = 6,
            Stroke = brush,
            StrokeThickness = 2,
            StrokeStartLineCap = PenLineCap.Round,
            StrokeEndLineCap = PenLineCap.Round,
            VerticalAlignment = VerticalAlignment.Center
        };
        SetDash(line, dash);
        item.Children.Add(line);
        item.Children.Add(new TextBlock
        {
            Text = text,
            Foreground = ResourceBrush("ConceptMutedBrush"),
            FontSize = 11,
            VerticalAlignment = VerticalAlignment.Center
        });
        panel.Children.Add(item);
    }

    private void AddLine(double x1, double y1, double x2, double y2, Brush brush, double thickness, double[]? dash)
    {
        var geometry = new PathGeometry();
        var figure = new PathFigure { StartPoint = new Point(x1, y1), IsFilled = false };
        figure.Segments.Add(new LineSegment { Point = new Point(x2, y2) });
        geometry.Figures.Add(figure);
        var line = new Path { Data = geometry, Stroke = brush, StrokeThickness = thickness };
        SetDash(line, dash);
        GraphCanvas.Children.Add(line);
    }

    private void AddText(string text, double x, double y, double width, Brush brush, TextAlignment alignment)
    {
        var label = new TextBlock
        {
            Text = text,
            Width = width,
            Foreground = brush,
            FontSize = 10,
            TextAlignment = alignment
        };
        Canvas.SetLeft(label, x);
        Canvas.SetTop(label, y);
        GraphCanvas.Children.Add(label);
    }

    private static void SetDash(Path path, double[]? dash)
    {
        if (dash == null)
        {
            return;
        }

        var collection = new DoubleCollection();
        foreach (var value in dash)
        {
            collection.Add(value);
        }

        path.StrokeDashArray = collection;
    }

    private static Brush ResourceBrush(string key)
    {
        return (Brush)Application.Current.Resources[key];
    }

    private static Brush ServiceBrush(string service)
    {
        return ResourceBrush(service switch
        {
            "llama" => "ServiceLlamaBrush",
            "openwebui" => "ServiceOpenWebUiBrush",
            _ => "ServiceComfyUiBrush"
        });
    }

    private static string ServiceName(string service)
    {
        return service switch
        {
            "llama" => "llama.cpp",
            "openwebui" => "OpenWebUI",
            _ => "ComfyUI"
        };
    }

    private static double Clamp(double value)
    {
        return Math.Clamp(value, 0, 100);
    }
}
