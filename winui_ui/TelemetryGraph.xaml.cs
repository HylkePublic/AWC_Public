using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Windows.Devices.Input;
using Windows.Foundation;
using Path = Microsoft.UI.Xaml.Shapes.Path;

namespace AIWorkflowCenter.WinUI;

public sealed partial class TelemetryGraph : UserControl
{
    private const int VisibleSampleCount = 150;
    private const int HistorySampleCount = 600;
    private const double PlotLeft = 48;
    private const double PlotRight = 16;
    private const double PlotTop = 10;
    private const double PlotBottom = 30;
    private static readonly string[] ServiceOrder = { "llama", "openwebui", "comfy" };
    private static readonly double[] CpuDash = { 1, 3 };
    private static readonly double[] GpuDash = { 6, 3 };
    private readonly Dictionary<string, List<TelemetrySample>> _samples = new();
    private string _selectedService = "all";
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
        BuildSampleData();
        ServiceSelector.SelectedIndex = 0;
        BuildLegends();
    }

    private sealed record TelemetrySample(DateTime Timestamp, double Cpu, double Ram, double? Gpu);

    private void TelemetryGraph_Loaded(object sender, RoutedEventArgs e)
    {
        BuildLegends();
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

    private void GraphSurface_SizeChanged(object sender, SizeChangedEventArgs e)
    {
        UpdateGraph();
    }

    private void GraphSurface_PointerPressed(object sender, PointerRoutedEventArgs e)
    {
        var point = e.GetCurrentPoint(GraphSurface);
        if (e.Pointer.PointerDeviceType == PointerDeviceType.Mouse && !point.Properties.IsLeftButtonPressed)
        {
            return;
        }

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
        var delta = (x - _dragStartX) * VisibleSampleCount / plotWidth;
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

    private void BuildSampleData()
    {
        var now = DateTime.Now;
        var llama = new List<TelemetrySample>();
        var openWebUi = new List<TelemetrySample>();
        var comfy = new List<TelemetrySample>();

        for (var i = 0; i < HistorySampleCount; i++)
        {
            var timestamp = now.AddSeconds((i - HistorySampleCount + 1) * 2);
            llama.Add(new TelemetrySample(
                timestamp,
                Clamp(44 + 15 * Math.Sin(i / 11.0) + 5 * Math.Sin(i / 3.7)),
                Clamp(62 + 5 * Math.Sin(i / 17.0)),
                null));
            openWebUi.Add(new TelemetrySample(
                timestamp,
                Clamp(22 + 8 * Math.Sin(i / 13.0 + 1)),
                Clamp(31 + 4 * Math.Cos(i / 19.0)),
                null));
            comfy.Add(new TelemetrySample(
                timestamp,
                Clamp(68 + 13 * Math.Sin(i / 9.0 + 2)),
                Clamp(56 + 7 * Math.Cos(i / 15.0)),
                Clamp(78 + 14 * Math.Sin(i / 7.0 + 0.5))));
        }

        _samples["llama"] = llama;
        _samples["openwebui"] = openWebUi;
        _samples["comfy"] = comfy;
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

    private int GetMaxPan()
    {
        var service = VisibleServices().FirstOrDefault();
        return service != null && _samples.TryGetValue(service, out var samples)
            ? Math.Max(0, samples.Count - VisibleSampleCount)
            : 0;
    }

    private int ClampPan(int value)
    {
        return Math.Clamp(value, 0, GetMaxPan());
    }

    private List<TelemetrySample> GetVisibleSamples(string service)
    {
        var history = _samples[service];
        var end = Math.Max(0, history.Count - _panOffset);
        var start = Math.Max(0, end - VisibleSampleCount);
        return history.GetRange(start, end - start);
    }

    private void UpdatePanHint()
    {
        if (GraphHintText != null)
        {
            GraphHintText.Text = _panOffset > 0
                ? "Viewing older samples - double-click to return to latest"
                : "Drag left/right to pan - double-click to return to latest";
        }
    }

    private void UpdateGraph()
    {
        UpdatePanHint();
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
            AddMetricSeries(samples, plotWidth, plotHeight, selector => selector.Ram, brush, null);
            AddMetricSeries(samples, plotWidth, plotHeight, selector => selector.Cpu, brush, CpuDash);
            if (service == "comfy")
            {
                AddMetricSeries(samples, plotWidth, plotHeight, selector => selector.Gpu ?? 0, brush, GpuDash);
            }
        }

        var reference = GetVisibleSamples(services[0]);
        if (reference.Count < 2)
        {
            return;
        }

        var lastRight = double.NegativeInfinity;
        for (var i = 0; i <= 4; i++)
        {
            var sampleIndex = (int)Math.Round((reference.Count - 1) * i / 4.0);
            var x = PlotLeft + plotWidth * i / 4.0;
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
        double plotWidth,
        double plotHeight,
        Func<TelemetrySample, double> selector,
        Brush brush,
        double[]? dash)
    {
        var figure = new PathFigure
        {
            StartPoint = PointFor(samples[0], 0, plotWidth, plotHeight, selector),
            IsFilled = false
        };

        for (var i = 1; i < samples.Count; i++)
        {
            figure.Segments.Add(new LineSegment
            {
                Point = PointFor(samples[i], i, plotWidth, plotHeight, selector)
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
        double plotWidth,
        double plotHeight,
        Func<TelemetrySample, double> selector)
    {
        var value = Clamp(selector(sample));
        return new Point(
            PlotLeft + plotWidth * index / (VisibleSampleCount - 1),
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
