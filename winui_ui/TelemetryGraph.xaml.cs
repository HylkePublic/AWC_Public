using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Windows.Foundation;
using Path = Microsoft.UI.Xaml.Shapes.Path;

namespace AIWorkflowCenter.WinUI;

public sealed partial class TelemetryGraph : UserControl
{
    private const int SampleCount = 150;
    private static readonly string[] ServiceOrder = { "llama", "openwebui", "comfy" };
    private static readonly double[] CpuDash = { 1, 3 };
    private static readonly double[] GpuDash = { 6, 3 };
    private readonly Dictionary<string, List<TelemetrySample>> _samples = new();
    private string _selectedService = "all";

    public TelemetryGraph()
    {
        InitializeComponent();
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

        BuildLegends();
        UpdateGraph();
    }

    private void GraphSurface_SizeChanged(object sender, SizeChangedEventArgs e)
    {
        UpdateGraph();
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

        for (var i = 0; i < SampleCount; i++)
        {
            var timestamp = now.AddSeconds((i - SampleCount + 1) * 2);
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

    private void UpdateGraph()
    {
        if (GraphSurface == null || GraphCanvas == null || GraphSurface.ActualWidth < 120 || GraphSurface.ActualHeight < 100)
        {
            return;
        }

        var width = GraphSurface.ActualWidth;
        var height = GraphSurface.ActualHeight;
        GraphCanvas.Width = width;
        GraphCanvas.Height = height;
        GraphCanvas.Children.Clear();

        const double left = 48;
        const double right = 16;
        const double top = 10;
        const double bottom = 30;
        var plotWidth = width - left - right;
        var plotHeight = height - top - bottom;
        var border = ResourceBrush("ConceptBorderBrush");
        var muted = ResourceBrush("ConceptMutedBrush");

        for (var i = 0; i <= 4; i++)
        {
            var y = top + plotHeight * i / 4;
            AddLine(left, y, width - right, y, border, 1, null);
            AddText($"{100 - i * 25}%", 0, y - 8, 40, muted, TextAlignment.Right);
        }

        foreach (var service in VisibleServices())
        {
            var samples = _samples[service];
            var brush = ServiceBrush(service);
            AddMetricSeries(samples, left, top, plotWidth, plotHeight, selector => selector.Ram, brush, null);
            AddMetricSeries(samples, left, top, plotWidth, plotHeight, selector => selector.Cpu, brush, CpuDash);
            if (service == "comfy")
            {
                AddMetricSeries(samples, left, top, plotWidth, plotHeight, selector => selector.Gpu ?? 0, brush, GpuDash);
            }
        }

        var reference = _samples[VisibleServices().First()];
        var lastRight = double.NegativeInfinity;
        for (var i = 0; i <= 4; i++)
        {
            var sampleIndex = (int)Math.Round((SampleCount - 1) * i / 4.0);
            var x = left + plotWidth * i / 4.0;
            var labelLeft = Math.Max(left, Math.Min(x - 36, width - 72));
            if (labelLeft < lastRight + 4)
            {
                continue;
            }

            AddText(reference[sampleIndex].Timestamp.ToString("HH:mm:ss"), labelLeft, top + plotHeight + 8, 72, muted, TextAlignment.Center);
            lastRight = labelLeft + 72;
        }
    }

    private void AddMetricSeries(
        List<TelemetrySample> samples,
        double left,
        double top,
        double plotWidth,
        double plotHeight,
        Func<TelemetrySample, double> selector,
        Brush brush,
        double[]? dash)
    {
        var figure = new PathFigure
        {
            StartPoint = PointFor(samples[0], 0, left, top, plotWidth, plotHeight, selector),
            IsFilled = false
        };

        for (var i = 1; i < samples.Count; i++)
        {
            figure.Segments.Add(new LineSegment
            {
                Point = PointFor(samples[i], i, left, top, plotWidth, plotHeight, selector)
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
        double left,
        double top,
        double plotWidth,
        double plotHeight,
        Func<TelemetrySample, double> selector)
    {
        var value = Clamp(selector(sample));
        return new Point(
            left + plotWidth * index / (SampleCount - 1),
            top + plotHeight * (1 - value / 100));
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
