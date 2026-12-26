using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.UI;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Media;
using Windows.UI;

namespace AIWorkflowCenter.WinUI;

public sealed record ThemePreset(
    string Name,
    string Label,
    bool IsGlass,
    bool IsLight,
    uint Shell,
    uint Solid,
    uint Panel,
    uint Text,
    uint Muted,
    uint Accent,
    uint Border,
    uint PillHover,
    uint GradientStart,
    uint GradientMiddle,
    uint GradientEnd,
    uint? PillBorder = null);

public static class ThemeCatalog
{
    public static IReadOnlyList<ThemePreset> Presets { get; } = new[]
    {
        new ThemePreset(
            "dark_glass", "Dark Glass", true, false,
            0xBA040407, 0xFF040407, 0x0CFFFFFF, 0xFFF3F6FB, 0xFFB0BAC8,
            0xFF1598E6, 0x11FFFFFF, 0x32FFFFFF, 0x26FFFFFF, 0x0FFFFFFF, 0x07FFFFFF,
            0x21FFFFFF),
        Glass("light_glass", "Light Glass", true, 0xB7D2EF, 0xCFE1F8, 0x12233A, 0x4A6486, 0x2F66D0, 0x8AB1DC, 0x9FBFEA),
        Glass("medieval_glass", "Medieval Glass", false, 0x1A120B, 0x2A1D12, 0xF0E2CC, 0xA98F6F, 0xD08A3E, 0x4A3520, 0x54331A),
        Glass("bloodmoon_glass", "Bloodmoon Glass", false, 0x120409, 0x1C070F, 0xF8D8DC, 0xB07880, 0xF0304E, 0x3A0E18, 0x430F1D),
        Glass("voilet_respawn_glass", "Violet Respawn Glass", false, 0x0E0918, 0x191029, 0xEAE3FA, 0x9C8CC4, 0xA06BFF, 0x382763, 0x33205E),
        Glass("matrix_glass", "Matrix Glass", false, 0x000000, 0x031007, 0x7CFF9E, 0x3E9E58, 0x22FF66, 0x0F5522, 0x0A3D16),
        Glass("glass", "Glass", false, 0x031030, 0x031030, 0xFFFFFF, 0x9EFAF7, 0x0D4EF2, 0x3D71F5, 0x6E95F7),
        Solid("dark", "Dark - solid", false, 0x14161B, 0x1C2027, 0xF2F4F8, 0x96A0B4, 0x8FA0C0, 0x2E3542, 0x2A303C),
        Solid("light", "Light-Solid", true, 0xB7D2EF, 0xCFE1F8, 0x12233A, 0x4A6486, 0x2F66D0, 0x8AB1DC, 0x9FBFEA)
    };

    public static ThemePreset Get(string? name)
    {
        var normalized = name switch
        {
            "medieval" => "medieval_glass",
            "bloodmoon" => "bloodmoon_glass",
            "voilet_respawn" or "violet_respawn" => "voilet_respawn_glass",
            "matrix" => "matrix_glass",
            _ => name
        };
        return Presets.FirstOrDefault(preset => preset.Name == normalized) ?? Presets[0];
    }

    private static ThemePreset Glass(
        string name,
        string label,
        bool isLight,
        uint background,
        uint panel,
        uint text,
        uint muted,
        uint accent,
        uint border,
        uint pillHover)
    {
        return new ThemePreset(
            name,
            label,
            true,
            isLight,
            WithAlpha(background, 0x98),
            WithAlpha(background, 0xFF),
            WithAlpha(panel, 0x90),
            WithAlpha(text, 0xFF),
            WithAlpha(muted, 0xFF),
            WithAlpha(accent, 0xFF),
            WithAlpha(border, 0x90),
            WithAlpha(pillHover, 0xB0),
            WithAlpha(accent, 0x60),
            WithAlpha(accent, 0x24),
            WithAlpha(accent, 0x10));
    }

    private static ThemePreset Solid(
        string name,
        string label,
        bool isLight,
        uint background,
        uint panel,
        uint text,
        uint muted,
        uint accent,
        uint border,
        uint pillHover)
    {
        return new ThemePreset(
            name,
            label,
            false,
            isLight,
            WithAlpha(background, 0xFF),
            WithAlpha(background, 0xFF),
            WithAlpha(panel, 0xFF),
            WithAlpha(text, 0xFF),
            WithAlpha(muted, 0xFF),
            WithAlpha(accent, 0xFF),
            WithAlpha(border, 0xFF),
            WithAlpha(pillHover, 0xFF),
            WithAlpha(border, 0xFF),
            WithAlpha(border, 0xCC),
            WithAlpha(border, 0x99));
    }

    private static uint WithAlpha(uint color, byte alpha)
    {
        return ((uint)alpha << 24) | (color & 0x00FFFFFF);
    }
}

public static class ThemeManager
{
    /// <summary>Raised after a theme preset has been applied to the resources.</summary>
    public static event Action? Applied;

    public static void Apply(ThemePreset preset)
    {
        var resources = Application.Current.Resources;
        SetBrush(resources, "ConceptShellBrush", preset.Shell);
        SetBrush(resources, "ConceptSolidBrush", preset.Solid);
        SetBrush(resources, "ConceptPanelBrush", preset.Panel);
        SetBrush(resources, "ConceptOverlayBrush", DeriveOverlayColor(preset.Shell));
        SetBrush(resources, "ConceptDiagnosticBrush", preset.Panel);
        SetBrush(resources, "ConceptTextBrush", preset.Text);
        SetBrush(resources, "ConceptMutedBrush", preset.Muted);
        SetBrush(resources, "ConceptAccentBrush", preset.Accent);
        SetBrush(resources, "ConceptBorderBrush", preset.Border);
        SetBrush(resources, "ConceptPillBorderBrush", preset.PillBorder ?? preset.GradientStart);
        SetBrush(resources, "ConceptPillHoverBrush", preset.PillHover);

        if (resources["ConceptGlassBorderBrush"] is LinearGradientBrush gradient)
        {
            gradient.GradientStops[0].Color = ToColor(preset.GradientStart);
            gradient.GradientStops[1].Color = ToColor(preset.GradientMiddle);
            gradient.GradientStops[2].Color = ToColor(preset.GradientEnd);
        }

        Applied?.Invoke();
    }

    private static void SetBrush(ResourceDictionary resources, string key, uint color)
    {
        if (resources[key] is SolidColorBrush brush)
        {
            brush.Color = ToColor(color);
        }
    }

    private static Color ToColor(uint value)
    {
        return Microsoft.UI.ColorHelper.FromArgb(
            (byte)(value >> 24),
            (byte)(value >> 16),
            (byte)(value >> 8),
            (byte)value);
    }

    /// <summary>
    /// Fill for the in-window overlays (notification center + tools dropdown):
    /// the theme's shell color mixed 15% toward white at ~90% opacity (0xE6).
    /// Keeps the glass-card tone while making the popups ~90% less transparent
    /// than the cards, so page content behind them barely shows through.
    /// </summary>
    private static uint DeriveOverlayColor(uint shell)
    {
        var c = ToColor(shell);
        byte Mix(byte v) => (byte)(v + (255 - v) * 0.15);
        return ((uint)0xE6 << 24) | ((uint)Mix(c.R) << 16) | ((uint)Mix(c.G) << 8) | Mix(c.B);
    }
}
