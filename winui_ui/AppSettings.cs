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
    public string ChatterboxBat { get; set; } = string.Empty;
    public string DetectedLlamaBat { get; set; } = string.Empty;
    public string DetectedOpenWebUiBat { get; set; } = string.Empty;
    public string DetectedComfyBat { get; set; } = string.Empty;
    public string DetectedChatterboxBat { get; set; } = string.Empty;
    public bool GpuLockGraphics { get; set; }
    public bool GpuLockMemory { get; set; }
    public bool LlamaCpuMoe { get; set; } = true;
    public int WindowX { get; set; } = int.MinValue;
    public int WindowY { get; set; } = int.MinValue;

    public bool HasWindowPosition => WindowX != int.MinValue && WindowY != int.MinValue;

    public bool RequiresSetup =>
        !ServicePathDetector.IsValidBatchPath(GetEffectiveServicePath("llama_bat")) ||
        !ServicePathDetector.IsValidBatchPath(GetEffectiveServicePath("openwebui_bat")) ||
        !ServicePathDetector.IsValidBatchPath(GetEffectiveServicePath("comfy_bat")) ||
        !ServicePathDetector.IsValidBatchPath(GetEffectiveServicePath("chatterbox_bat"));

    public string GetEffectiveServicePath(string key)
    {
        return key switch
        {
            "llama_bat" => ServicePathDetector.ResolvePath(LlamaBat, DetectedLlamaBat),
            "openwebui_bat" => ServicePathDetector.ResolvePath(OpenWebUiBat, DetectedOpenWebUiBat),
            "comfy_bat" => ServicePathDetector.ResolvePath(ComfyBat, DetectedComfyBat),
            "chatterbox_bat" => ServicePathDetector.ResolvePath(ChatterboxBat, DetectedChatterboxBat),
            _ => throw new ArgumentOutOfRangeException(nameof(key))
        };
    }

    public void SetServicePath(string key, string path)
    {
        switch (key)
        {
            case "llama_bat":
                LlamaBat = path;
                break;
            case "openwebui_bat":
                OpenWebUiBat = path;
                break;
            case "comfy_bat":
                ComfyBat = path;
                break;
            case "chatterbox_bat":
                ChatterboxBat = path;
                break;
            default:
                throw new ArgumentOutOfRangeException(nameof(key));
        }
    }
}

public sealed class SettingsStore
{
    private readonly string _rootDirectory;

    public SettingsStore() : this(FindRootDirectory())
    {
    }

    internal SettingsStore(string rootDirectory)
    {
        _rootDirectory = rootDirectory;
    }

    public string ConfigPath => Path.Combine(_rootDirectory, "Config", "User_config.txt");
    public string SystemConfigPath => Path.Combine(_rootDirectory, "Config", "System_config.txt");
    public string RootDirectory => _rootDirectory;
    public string LogsDirectory => Path.Combine(_rootDirectory, "Logs");
    public string ActiveLogsDirectory => Path.Combine(LogsDirectory, "Active_logs");
    public string BackupLogsDirectory => Path.Combine(LogsDirectory, "Backup_logs");

    public AppSettings Load()
    {
        var values = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            ["theme"] = "dark_glass",
            ["tile_mode"] = "text",
            ["llama_bat"] = string.Empty,
            ["openwebui_bat"] = string.Empty,
            ["comfy_bat"] = string.Empty,
            ["chatterbox_bat"] = string.Empty,
            ["gpu_lock_graphics"] = "false",
            ["gpu_lock_memory"] = "false"
        };
        Merge(values, ReadValues(SystemConfigPath));
        Merge(values, ReadValues(ConfigPath));
        var detected = ServicePathDetector.DetectAll();

        return new AppSettings
        {
            Theme = ThemeCatalog.Get(GetValue(values, "theme", "dark_glass")).Name,
            TileMode = GetValue(values, "tile_mode", "text") == "icons" ? "icons" : "text",
            LlamaBat = GetValue(values, "llama_bat", string.Empty),
            OpenWebUiBat = GetValue(values, "openwebui_bat", string.Empty),
            ComfyBat = GetValue(values, "comfy_bat", string.Empty),
            ChatterboxBat = GetValue(values, "chatterbox_bat", string.Empty),
            DetectedLlamaBat = detected.LlamaBat,
            DetectedOpenWebUiBat = detected.OpenWebUiBat,
            DetectedComfyBat = detected.ComfyBat,
            DetectedChatterboxBat = detected.ChatterboxBat,
            GpuLockGraphics = GetValue(values, "gpu_lock_graphics", "false") == "true",
            GpuLockMemory = GetValue(values, "gpu_lock_memory", "false") == "true",
            LlamaCpuMoe = GetValue(values, "llama_cpu_moe", "true") == "true",
            WindowX = int.TryParse(GetValue(values, "window_x", string.Empty), out var windowX) ? windowX : int.MinValue,
            WindowY = int.TryParse(GetValue(values, "window_y", string.Empty), out var windowY) ? windowY : int.MinValue
        };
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
        Upsert(lines, "chatterbox_bat", settings.ChatterboxBat);
        Upsert(lines, "gpu_lock_graphics", settings.GpuLockGraphics ? "true" : "false");
        Upsert(lines, "gpu_lock_memory", settings.GpuLockMemory ? "true" : "false");
        Upsert(lines, "llama_cpu_moe", settings.LlamaCpuMoe ? "true" : "false");
        if (settings.HasWindowPosition)
        {
            Upsert(lines, "window_x", settings.WindowX.ToString());
            Upsert(lines, "window_y", settings.WindowY.ToString());
        }
        Directory.CreateDirectory(Path.GetDirectoryName(ConfigPath)!);
        File.WriteAllLines(ConfigPath, lines);
    }

    private static Dictionary<string, string> ReadValues(string path)
    {
        var values = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        try
        {
            if (!File.Exists(path))
            {
                return values;
            }

            foreach (var line in File.ReadLines(path))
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

    private static void Merge(Dictionary<string, string> target, Dictionary<string, string> source)
    {
        foreach (var pair in source)
        {
            target[pair.Key] = pair.Value;
        }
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
