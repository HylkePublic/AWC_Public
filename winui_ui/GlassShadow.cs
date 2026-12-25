using System;
using Microsoft.UI.Xaml.Media;
using Path = Microsoft.UI.Xaml.Shapes.Path;
using Windows.Foundation;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Shared EvenOdd ring-shadow geometry used by GlassCard and GlassTileButton.
/// </summary>
public static class GlassShadow
{
    public const double Offset = 2;

    public static void Update(Path shadowPath, double width, double height, double cornerRadius)
    {
        if (width <= 0 || height <= 0)
        {
            return;
        }

        var outer = new Rect(0, 0, width, height);
        var inner = new Rect(-Offset, -Offset, outer.Width, outer.Height);
        var radius = Math.Max(0, cornerRadius);
        var geometry = new GeometryGroup { FillRule = FillRule.EvenOdd };
        geometry.Children.Add(CreateRoundedRectangle(outer, radius + Offset));
        geometry.Children.Add(CreateRoundedRectangle(inner, radius));
        shadowPath.Data = geometry;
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
