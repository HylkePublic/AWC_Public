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
        Glass("medieval_glass", "Medieval Glass", false, 0x1A120B, 0xF0E2CC, 0xA98F6F, 0xD08A3E, 0x4A3520, 0x54331A),
        Glass("voilet_respawn_glass", "Violet Respawn Glass", false, 0x0E0918, 0xEAE3FA, 0x9C8CC4, 0xA06BFF, 0x382763, 0x33205E),
        Solid("dark", "Dark - solid", false, 0x14161B, 0x1C2027, 0xF2F4F8, 0x96A0B4, 0x8FA0C0, 0x2E3542, 0x2A303C)
    };

    public static ThemePreset Get(string? name)
    {
        var normalized = name switch
        {
            "medieval" => "medieval_glass",
            "voilet_respawn" or "violet_respawn" => "voilet_respawn_glass",
            _ => name
        };
        return Presets.FirstOrDefault(preset => preset.Name == normalized) ?? Presets[0];
    }

    private static ThemePreset Glass(
        string name,
        string label,
        bool isLight,
        uint background,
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
            // Cards are a translucent white lift over the page — the same
            // construction as Dark Glass — so they always read LIGHTER than
            // the app background regardless of wallpaper brightness behind
            // the acrylic (a dark panel color at 56% made cards darker than
            // the page in Medieval Glass and Violet Respawn).
            WithAlpha(0xFFFFFF, 0x0C),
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
        // ToggleSwitch on-state colors: the framework defaults these to the
        // system accent (always blue); override them app-wide so toggles
        // follow the theme accent. Keys must exist as SolidColorBrush
        // instances in App.xaml for SetBrush to mutate them.
        SetBrush(resources, "ToggleSwitchFillOn", preset.Accent);
        SetBrush(resources, "ToggleSwitchFillOnPointerOver", MixChannel(preset.Accent, 0.15));
        SetBrush(resources, "ToggleSwitchFillOnPressed", MixChannel(preset.Accent, -0.15));
        SetBrush(resources, "ToggleSwitchStrokeOn", preset.Accent);
        SetBrush(resources, "ToggleSwitchStrokeOnPointerOver", MixChannel(preset.Accent, 0.15));
        SetBrush(resources, "ToggleSwitchStrokeOnPressed", MixChannel(preset.Accent, -0.15));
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
    /// the theme's shell color mixed 20% toward white at ~90% opacity (0xE6).
    /// Keeps the glass-card tone while making the popups ~90% less transparent
    /// than the cards, so page content behind them barely shows through.
    /// </summary>
    private static uint DeriveOverlayColor(uint shell)
    {
        var c = ToColor(shell);
        byte Mix(byte v) => (byte)(v + (255 - v) * 0.20);
        return ((uint)0xE6 << 24) | ((uint)Mix(c.R) << 16) | ((uint)Mix(c.G) << 8) | Mix(c.B);
    }

    /// <summary>Mixes a color toward white (positive amount) or black (negative).</summary>
    private static uint MixChannel(uint color, double amount)
    {
        var c = ToColor(color);
        byte Mix(byte v) => amount >= 0
            ? (byte)(v + (255 - v) * amount)
            : (byte)(v * (1 + amount));
        return ((uint)c.A << 24) | ((uint)Mix(c.R) << 16) | ((uint)Mix(c.G) << 8) | Mix(c.B);
    }
}
