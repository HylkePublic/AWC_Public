using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Path = Microsoft.UI.Xaml.Shapes.Path;

namespace AIWorkflowCenter.WinUI;

public sealed class GlassCard : ContentControl
{
    private Path? _shadowPath;
    private LinearGradientBrush? _borderBrush;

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

        EnsureBorderBrush();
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
            ThemeManager.Applied += OnThemeApplied;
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

        GlassShadow.Update(_shadowPath, _shadowPath.ActualWidth, _shadowPath.ActualHeight, CornerRadius.TopLeft);
    }
}
