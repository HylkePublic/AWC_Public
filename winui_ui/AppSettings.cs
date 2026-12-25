using System;
using System.Collections.Generic;
using System.IO;

namespace AIWorkflowCenter.WinUI;

public sealed class AppSettings
{
    public string Theme { get; set; } = "dark_glass";
    public string TileMode { get; set; } = "text";
    public string LlamaBat { get; set; } = string.Empty;
    public string OpenWebUiBat { get; set; } = string.Empty;
    public string ComfyBat { get; set; } = string.Empty;
}

public sealed class SettingsStore
{
    private readonly string _rootDirectory;

    public SettingsStore()
    {
        _rootDirectory = FindRootDirectory();
    }

    public string ConfigPath => Path.Combine(_rootDirectory, "Config", "User_config.txt");
    public string LogsDirectory => Path.Combine(_rootDirectory, "Logs");

    public AppSettings Load()
    {
        var values = ReadValues();
        var settings = new AppSettings
        {
            Theme = ThemeCatalog.Get(GetValue(values, "theme", "dark_glass")).Name,
            TileMode = GetValue(values, "tile_mode", "text") == "icons" ? "icons" : "text",
            LlamaBat = GetValue(values, "llama_bat", string.Empty),
            OpenWebUiBat = GetValue(values, "openwebui_bat", string.Empty),
            ComfyBat = GetValue(values, "comfy_bat", string.Empty)
        };
        return settings;
    }

    public void Save(AppSettings settings)
    {
        var lines = File.Exists(ConfigPath)
            ? new List<string>(File.ReadAllLines(ConfigPath))
            : new List<string>();
        Upsert(lines, "theme", ThemeCatalog.Get(settings.Theme).Name);
        Upsert(lines, "tile_mode", settings.TileMode == "icons" ? "icons" : "text");
        Upsert(lines, "llama_bat", settings.LlamaBat);
        Upsert(lines, "openwebui_bat", settings.OpenWebUiBat);
        Upsert(lines, "comfy_bat", settings.ComfyBat);
        Directory.CreateDirectory(Path.GetDirectoryName(ConfigPath)!);
        File.WriteAllLines(ConfigPath, lines);
    }

    private Dictionary<string, string> ReadValues()
    {
        var values = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        try
        {
            if (!File.Exists(ConfigPath))
            {
                return values;
            }

            foreach (var line in File.ReadLines(ConfigPath))
            {
                var trimmed = line.Trim();
                if (trimmed.Length == 0 || trimmed.StartsWith("#") || !trimmed.Contains('='))
                {
                    continue;
                }

                var separator = trimmed.IndexOf('=');
                var key = trimmed[..separator].Trim();
                var value = trimmed[(separator + 1)..].Trim();
                values[key] = value;
            }
        }
        catch (IOException)
        {
        }
        catch (UnauthorizedAccessException)
        {
        }

        return values;
    }

    private static string GetValue(Dictionary<string, string> values, string key, string fallback)
    {
        return values.TryGetValue(key, out var value) ? value : fallback;
    }

    private static void Upsert(List<string> lines, string key, string value)
    {
        for (var i = 0; i < lines.Count; i++)
        {
            var trimmed = lines[i].Trim();
            if (trimmed.StartsWith("#") || !trimmed.Contains('='))
            {
                continue;
            }

            var separator = trimmed.IndexOf('=');
            if (string.Equals(trimmed[..separator].Trim(), key, StringComparison.OrdinalIgnoreCase))
            {
                lines[i] = $"{key} = {value}";
                return;
            }
        }

        lines.Add($"{key} = {value}");
    }

    private static string FindRootDirectory()
    {
        DirectoryInfo? directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory != null)
        {
            if (File.Exists(Path.Combine(directory.FullName, "AI_Launcher.py")) &&
                Directory.Exists(Path.Combine(directory.FullName, "Config")))
            {
                return directory.FullName;
            }

            directory = directory.Parent;
        }

        return Environment.CurrentDirectory;
    }
}
