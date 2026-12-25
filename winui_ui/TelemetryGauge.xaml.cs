using System;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Windows.Foundation;

namespace AIWorkflowCenter.WinUI;

public sealed partial class TelemetryGauge : UserControl
{
    private const double Center = 32.5;
    private const double Radius = 28.5;
    private string _label = string.Empty;
    private string _subtitle = string.Empty;
    private double _value;

    public TelemetryGauge()
    {
        InitializeComponent();
        UpdateDisplay();
    }

    public string Label
    {
        get => _label;
        set
        {
            _label = value;
            UpdateDisplay();
        }
    }

    public string Subtitle
    {
        get => _subtitle;
        set
        {
            _subtitle = value;
            UpdateDisplay();
        }
    }

    public double Value
    {
        get => _value;
        set
        {
            _value = Math.Clamp(value, 0, 100);
            UpdateDisplay();
        }
    }

    public void RefreshTheme()
    {
        UpdateDisplay();
    }

    private void UpdateDisplay()
    {
        if (LabelText == null || ValueText == null || SubtitleText == null || ValueArc == null)
        {
            return;
        }

        LabelText.Text = _label;
        SubtitleText.Text = _subtitle;
        ToolTipService.SetToolTip(SubtitleText, _subtitle);
        ValueText.Text = $"{_value:0}%";
        ValueArc.Stroke = GetLoadBrush(_value);
        ValueArc.Data = CreateValueGeometry(_value);
    }

    private static Brush GetLoadBrush(double value)
    {
        var resourceKey = value >= 90
            ? "TelemetryErrorBrush"
            : value >= 70
                ? "TelemetryWarningBrush"
                : "TelemetryGoodBrush";
        return (Brush)Application.Current.Resources[resourceKey];
    }

    private static PathGeometry? CreateValueGeometry(double value)
    {
        if (value <= 0)
        {
            return null;
        }

        var start = new Point(Center, Center - Radius);
        var figure = new PathFigure { StartPoint = start, IsFilled = false };

        if (value >= 100)
        {
            var bottom = new Point(Center, Center + Radius);
            figure.Segments.Add(CreateArc(bottom, false));
            figure.Segments.Add(CreateArc(start, false));
        }
        else
        {
            var angle = (-90 + value * 3.6) * Math.PI / 180;
            var end = new Point(
                Center + Radius * Math.Cos(angle),
                Center + Radius * Math.Sin(angle));
            figure.Segments.Add(CreateArc(end, value > 50));
        }

        var geometry = new PathGeometry();
        geometry.Figures.Add(figure);
        return geometry;
    }

    private static ArcSegment CreateArc(Point point, bool isLargeArc)
    {
        return new ArcSegment
        {
            Point = point,
            Size = new Size(Radius, Radius),
            IsLargeArc = isLargeArc,
            SweepDirection = SweepDirection.Clockwise
        };
    }
}
