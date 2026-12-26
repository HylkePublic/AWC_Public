using System;
using System.Collections.Generic;
using System.IO;

namespace AIWorkflowCenter.WinUI;

public sealed record DetectedServicePaths(
    string LlamaBat,
    string OpenWebUiBat,
    string ComfyBat,
    string ChatterboxBat);

public static class ServicePathDetector
{
    public static DetectedServicePaths DetectAll()
    {
        var userProfile = Environment.GetEnvironmentVariable("USERPROFILE");
        if (string.IsNullOrWhiteSpace(userProfile))
        {
            userProfile = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        }

        return DetectAll(userProfile, GetDriveRoots());
    }

    internal static DetectedServicePaths DetectAll(string userProfile, IEnumerable<string> driveRoots)
    {
        var roots = new List<string>(driveRoots);
        return new DetectedServicePaths(
            FirstExisting(LlamaCandidates(userProfile, roots)),
            FirstExisting(OpenWebUiCandidates(userProfile, roots)),
            FirstExisting(ComfyCandidates(userProfile, roots)),
            FirstExisting(ChatterboxCandidates(userProfile, roots)));
    }

    public static string ResolvePath(string configuredPath, string detectedPath)
    {
        return string.IsNullOrWhiteSpace(configuredPath) ? detectedPath : configuredPath;
    }

    public static bool IsValidBatchPath(string? path)
    {
        if (string.IsNullOrWhiteSpace(path))
        {
            return false;
        }

        try
        {
            return string.Equals(Path.GetExtension(path), ".bat", StringComparison.OrdinalIgnoreCase) &&
                File.Exists(path);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException or
            NotSupportedException or System.Security.SecurityException)
        {
            return false;
        }
    }

    private static List<string> ChatterboxCandidates(string userProfile, List<string> roots)
    {
        var candidates = new List<string>
        {
            Path.Combine(userProfile, "AI_Generation", "Chatterbox server.bat"),
            Path.Combine(userProfile, "GameDev", "AI_Generation", "Chatterbox server.bat")
        };
        foreach (var root in roots)
        {
            candidates.Add(Path.Combine(root, "AI_Generation", "Chatterbox server.bat"));
            candidates.Add(Path.Combine(root, "GameDev", "AI_Generation", "Chatterbox server.bat"));
        }
        return candidates;
    }

    private static List<string> GetDriveRoots()
    {
        var roots = new List<string>();
        foreach (var candidate in new[] { "C:\\", "D:\\", "E:\\" })
        {
            try
            {
                if (Directory.Exists(candidate))
                {
                    roots.Add(candidate);
                }
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or
                ArgumentException or NotSupportedException or System.Security.SecurityException)
            {
            }
        }

        return roots;
    }

    private static string FirstExisting(IEnumerable<string> candidates)
    {
        foreach (var candidate in candidates)
        {
            if (IsValidBatchPath(candidate))
            {
                return candidate;
            }
        }

        return string.Empty;
    }

    private static List<string> LlamaCandidates(string userProfile, List<string> roots)
    {
        var candidates = new List<string>
        {
            Path.Combine(userProfile, "llama.cpp", "llama Server.bat"),
            Path.Combine(userProfile, "llama.cpp", "llama-server.bat"),
            Path.Combine(userProfile, "llama", "llama Server.bat"),
            Path.Combine(userProfile, "Documents", "llama.cpp", "llama Server.bat")
        };
        foreach (var root in roots)
        {
            candidates.Add(Path.Combine(root, "llama.cpp", "llama Server.bat"));
        }

        foreach (var root in roots)
        {
            candidates.Add(Path.Combine(root, "llama.cpp", "llama-server.bat"));
        }

        foreach (var root in roots)
        {
            candidates.Add(Path.Combine(root, "llama", "llama Server.bat"));
        }

        return candidates;
    }

    private static List<string> OpenWebUiCandidates(string userProfile, List<string> roots)
    {
        var candidates = new List<string>
        {
            Path.Combine(userProfile, "OpenWebUI", "start-openwebui.bat"),
            Path.Combine(userProfile, "OpenWebUI", "start_openwebui.bat"),
            Path.Combine(userProfile, "openwebui", "start-openwebui.bat"),
            Path.Combine(userProfile, "Documents", "OpenWebUI", "start-openwebui.bat")
        };
        foreach (var root in roots)
        {
            candidates.Add(Path.Combine(root, "OpenWebUI", "start-openwebui.bat"));
        }

        foreach (var root in roots)
        {
            candidates.Add(Path.Combine(root, "openwebui", "start-openwebui.bat"));
        }

        return candidates;
    }

    private static List<string> ComfyCandidates(string userProfile, List<string> roots)
    {
        var candidates = new List<string>
        {
            Path.Combine(userProfile, "ComfyUI", "ComfyUI_windows_portable", "run_nvidia_gpu.bat"),
            Path.Combine(userProfile, "ComfyUI", "run_nvidia_gpu.bat"),
            Path.Combine(userProfile, "ComfyUI_windows_portable", "run_nvidia_gpu.bat"),
            Path.Combine(userProfile, "Documents", "ComfyUI", "ComfyUI_windows_portable", "run_nvidia_gpu.bat")
        };
        foreach (var root in roots)
        {
            candidates.Add(Path.Combine(root, "ComfyUI", "ComfyUI_windows_portable", "run_nvidia_gpu.bat"));
        }

        foreach (var root in roots)
        {
            candidates.Add(Path.Combine(root, "ComfyUI", "run_nvidia_gpu.bat"));
        }

        foreach (var root in roots)
        {
            candidates.Add(Path.Combine(root, "ComfyUI_windows_portable", "run_nvidia_gpu.bat"));
        }

        return candidates;
    }
}
