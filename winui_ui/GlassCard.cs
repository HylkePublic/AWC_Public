using System;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Path = Microsoft.UI.Xaml.Shapes.Path;
using Windows.Foundation;

namespace AIWorkflowCenter.WinUI;

public sealed class GlassCard : ContentControl
{
    private const double ShadowOffset = 2;
    private Path? _shadowPath;

    protected override void OnApplyTemplate()
    {
        base.OnApplyTemplate();

        if (_shadowPath != null)
        {
            _shadowPath.SizeChanged -= ShadowPath_SizeChanged;
        }

        _shadowPath = GetTemplateChild("ShadowPath") as Path;
        if (_shadowPath != null)
        {
            _shadowPath.SizeChanged += ShadowPath_SizeChanged;
            UpdateShadow();
        }
    }

    private void ShadowPath_SizeChanged(object sender, SizeChangedEventArgs e)
    {
        UpdateShadow();
    }

    private void UpdateShadow()
    {
        if (_shadowPath == null || _shadowPath.ActualWidth <= 0 || _shadowPath.ActualHeight <= 0)
        {
            return;
        }

        var outer = new Rect(0, 0, _shadowPath.ActualWidth, _shadowPath.ActualHeight);
        var inner = new Rect(-ShadowOffset, -ShadowOffset, outer.Width, outer.Height);
        var radius = Math.Max(0, CornerRadius.TopLeft);
        var geometry = new GeometryGroup { FillRule = FillRule.EvenOdd };
        geometry.Children.Add(CreateRoundedRectangle(outer, radius + ShadowOffset));
        geometry.Children.Add(CreateRoundedRectangle(inner, radius));
        _shadowPath.Data = geometry;
    }

    private static PathGeometry CreateRoundedRectangle(Rect rect, double radius)
    {
        radius = Math.Max(0.1, Math.Min(radius, Math.Min(rect.Width, rect.Height) / 2));
        var figure = new PathFigure
        {
            StartPoint = new Point(rect.Left + radius, rect.Top),
            IsClosed = true,
            IsFilled = true
        };
        figure.Segments.Add(new LineSegment { Point = new Point(rect.Right - radius, rect.Top) });
        figure.Segments.Add(CreateArc(new Point(rect.Right, rect.Top + radius), radius));
        figure.Segments.Add(new LineSegment { Point = new Point(rect.Right, rect.Bottom - radius) });
        figure.Segments.Add(CreateArc(new Point(rect.Right - radius, rect.Bottom), radius));
        figure.Segments.Add(new LineSegment { Point = new Point(rect.Left + radius, rect.Bottom) });
        figure.Segments.Add(CreateArc(new Point(rect.Left, rect.Bottom - radius), radius));
        figure.Segments.Add(new LineSegment { Point = new Point(rect.Left, rect.Top + radius) });
        figure.Segments.Add(CreateArc(new Point(rect.Left + radius, rect.Top), radius));

        var geometry = new PathGeometry();
        geometry.Figures.Add(figure);
        return geometry;
    }

    private static ArcSegment CreateArc(Point point, double radius)
    {
        return new ArcSegment
        {
            Point = point,
            Size = new Size(radius, radius),
            SweepDirection = SweepDirection.Clockwise
        };
    }
}
