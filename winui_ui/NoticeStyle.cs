using Microsoft.UI.Xaml.Media;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Single source of truth for notice severity colors and glyphs.
/// Used by NoticeBanner, the bell notification list, and DiagnosticsPage.
/// </summary>
public static class NoticeStyle
{
    /// <summary>Returns (background, border, foreground, glyph) for a notice kind.</summary>
    public static (uint Background, uint Border, uint Foreground, string Glyph) For(NoticeKind kind)
    {
        return kind switch
        {
            NoticeKind.Error => (0x33FF6B6Bu, 0x80FF6B6Bu, 0xFFFF6B6Bu, "\uE7BA"),
            NoticeKind.Warning => (0x33E5B567u, 0x80E5B567u, 0xFFE5B567u, "\uE7BA"),
            NoticeKind.Info => (0x331598E6u, 0x801598E6u, 0xFF8CC8FFu, "\uE82F"),
            _ => (0x3342D392u, 0x8042D392u, 0xFF42D392u, "\uE73E"),
        };
    }

    /// <summary>Returns (foregroundColor, glyph) for the bell list (solid colors only).</summary>
    public static (uint Foreground, string Glyph) ForBell(NoticeKind kind)
    {
        var (_, _, foreground, glyph) = For(kind);
        return (foreground, glyph);
    }

    /// <summary>Returns (brushResourceKey, glyph) for a diagnostics result status.</summary>
    public static (string BrushKey, string Glyph) ForDiagnostic(string status)
    {
        return status switch
        {
            "pass" => ("TelemetryGoodBrush", "\uE73E"),
            "warn" => ("TelemetryWarningBrush", "\uE7BA"),
            "fail" => ("TelemetryErrorBrush", "\uE7BA"),
            _ => ("ConceptMutedBrush", "\uE946"),
        };
    }
}
