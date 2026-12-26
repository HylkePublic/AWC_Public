using Microsoft.UI;
using Microsoft.UI.Xaml.Media;

namespace AIWorkflowCenter.WinUI;

/// <summary>Shared color/brush conversion helpers.</summary>
public static class ColorHelper
{
    public static Windows.UI.Color ToColor(uint argb)
    {
        return Microsoft.UI.ColorHelper.FromArgb(
            (byte)(argb >> 24),
            (byte)(argb >> 16),
            (byte)(argb >> 8),
            (byte)argb);
    }

    public static SolidColorBrush ToBrush(uint argb)
    {
        return new SolidColorBrush(ToColor(argb));
    }
}
