using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Path = Microsoft.UI.Xaml.Shapes.Path;

namespace AIWorkflowCenter.WinUI;

public sealed class GlassCard : ContentControl
{
    private const double MinShadowSize = 8;
    private Path? _shadowPath;
    private LinearGradientBrush? _borderBrush;
    private double _builtWidth = -1;
    private double _builtHeight = -1;

    /// <summary>
    /// Optional brush shown as the border while the pointer is over the card.
    /// Null (default) disables hover styling. Used by the Tools overview cards.
    /// </summary>
    public static readonly DependencyProperty HoverBorderBrushProperty = DependencyProperty.Register(
        nameof(HoverBorderBrush), typeof(Brush), typeof(GlassCard), new PropertyMetadata(null));

    public Brush? HoverBorderBrush
    {
        get => (Brush?)GetValue(HoverBorderBrushProperty);
        set => SetValue(HoverBorderBrushProperty, value);
    }

    public GlassCard()
    {
        PointerEntered += OnPointerEntered;
        PointerExited += OnPointerExited;
        Unloaded += OnUnloaded;
    }

    private void OnUnloaded(object sender, RoutedEventArgs e)
    {
        ThemeManager.Applied -= OnThemeApplied;
        LayoutUpdated -= OnLayoutUpdated;
    }

    private void OnPointerEntered(object sender, Microsoft.UI.Xaml.Input.PointerRoutedEventArgs e)
    {
        if (HoverBorderBrush != null)
        {
            BorderBrush = HoverBorderBrush;
        }
    }

    private void OnPointerExited(object sender, Microsoft.UI.Xaml.Input.PointerRoutedEventArgs e)
    {
        if (HoverBorderBrush != null)
        {
            EnsureBorderBrush();
        }
    }

    protected override void OnApplyTemplate()
    {
        base.OnApplyTemplate();

        _shadowPath = GetTemplateChild("ShadowPath") as Path;
        LayoutUpdated -= OnLayoutUpdated;
        LayoutUpdated += OnLayoutUpdated;
        ThemeManager.Applied -= OnThemeApplied;
        ThemeManager.Applied += OnThemeApplied;
        EnsureBorderBrush();
        RebuildShadowIfNeeded();
    }

    /// <summary>
    /// Each card owns its gradient brush with absolute mapping, so the border
    /// pattern is identical on every card and never re-maps when the card is
    /// resized or a page switch re-arranges layout (which caused border
    /// flicker with the shared relative-mapped brush).
    /// </summary>
    private void EnsureBorderBrush()
    {
        if (_borderBrush == null)
        {
            _borderBrush = new LinearGradientBrush
            {
                MappingMode = BrushMappingMode.Absolute,
                StartPoint = new Windows.Foundation.Point(0, 0),
                EndPoint = new Windows.Foundation.Point(300, 300)
            };
            _borderBrush.GradientStops.Add(new GradientStop { Offset = 0 });
            _borderBrush.GradientStops.Add(new GradientStop { Offset = 0.45 });
            _borderBrush.GradientStops.Add(new GradientStop { Offset = 1 });
        }

        SyncBorderColors();
        BorderBrush = _borderBrush;
    }

    private void OnThemeApplied()
    {
        SyncBorderColors();
    }

    private void SyncBorderColors()
    {
        if (_borderBrush == null)
        {
            return;
        }

        if (Application.Current.Resources["ConceptGlassBorderBrush"] is LinearGradientBrush source)
        {
            for (var i = 0; i < _borderBrush.GradientStops.Count && i < source.GradientStops.Count; i++)
            {
                _borderBrush.GradientStops[i].Color = source.GradientStops[i].Color;
            }
        }
    }

    /// <summary>
    /// Rebuilds the ring shadow whenever the card's arranged size differs from
    /// the last built geometry. LayoutUpdated fires after every layout pass, so
    /// the shadow always converges to the final arranged size — SizeChanged on
    /// the shadow path alone missed settles after transient layout passes
    /// (during resizes and page switches the path can be arranged at intermediate
    /// or degenerate sizes), which left stale geometry sticking out past the
    /// card's rounded corner.
    /// </summary>
    private void OnLayoutUpdated(object? sender, object? e)
    {
        RebuildShadowIfNeeded();
    }

    private void RebuildShadowIfNeeded()
    {
        if (_shadowPath == null)
        {
            return;
        }

        // Read the size from the card itself: the shadow path can lag behind
        // on shrinks because its desired size follows the last built geometry.
        var width = ActualWidth;
        var height = ActualHeight;
        if (width < MinShadowSize || height < MinShadowSize)
        {
            return;
        }

        if (System.Math.Abs(width - _builtWidth) < 0.5 && System.Math.Abs(height - _builtHeight) < 0.5)
        {
            return;
        }

        _builtWidth = width;
        _builtHeight = height;

        // Pin the path to the card size so its arrange never lags behind.
        _shadowPath.Width = width;
        _shadowPath.Height = height;
        GlassShadow.Update(_shadowPath, width, height, CornerRadius.TopLeft);
    }
}
