using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Path = Microsoft.UI.Xaml.Shapes.Path;

namespace AIWorkflowCenter.WinUI;

public sealed class GlassCard : ContentControl
{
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

        GlassShadow.Update(_shadowPath, _shadowPath.ActualWidth, _shadowPath.ActualHeight, CornerRadius.TopLeft);
    }
}
