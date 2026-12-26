using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Diagnostics tool (native port of the PySide6 diagnostics page): privacy-scoped
/// local checks over configured paths, app-owned folders, matching service
/// processes, loopback HTTP probes and active-log error scans, plus
/// non-destructive repairs and a redacted report export.
/// </summary>
public sealed partial class DiagnosticsPage : UserControl
{
    private sealed record DiagResult(
        string Status, string Title, string Detail,
        string? Action = null, string? ActionLabel = null, string? Payload = null);

    private static readonly Regex ErrorLine = new(
        "error|exception|traceback|fatal|failed",
        RegexOptions.IgnoreCase | RegexOptions.Compiled);

    private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(2) };

    private SettingsStore? _store;
    private AppSettings? _settings;
    private ServiceController? _controller;
    private Action? _openSettings;
    private readonly List<DiagResult> _results = new();

    public DiagnosticsPage()
    {
        InitializeComponent();
    }

    public void Initialize(SettingsStore store, AppSettings settings, ServiceController controller, Action openSettings)
    {
        _store = store;
        _settings = settings;
        _controller = controller;
        _openSettings = openSettings;
    }

    private async void RunButton_Click(object sender, RoutedEventArgs e)
    {
        RunButton.IsEnabled = false;
        ExportButton.IsEnabled = false;
        ResultsPanel.Children.Clear();
        _results.Clear();
        SummaryText.Text = "Running checks…";
        try
        {
            await RunChecksAsync();
        }
        catch (Exception ex)
        {
            SummaryText.Text = $"Checks failed: {ex.Message}";
            ActivityLog.Write($"Diagnostics failed: {ex.Message}");
        }
        finally
        {
            RunButton.IsEnabled = true;
            ExportButton.IsEnabled = _results.Count > 0;
        }
    }

    private async Task RunChecksAsync()
    {
        if (_store == null || _settings == null || _controller == null)
        {
            return;
        }

        // Python dependencies (needed by the Image Extractor bridge).
        var (depsOk, depsDetail) = await CheckPythonDependenciesAsync();
        Add(depsOk ? "pass" : "fail", "Python dependencies", depsDetail);

        // App-owned folders.
        var folders = AppFolders();
        var missing = folders.Where(f => !Directory.Exists(f.Path)).Select(f => f.Label).ToList();
        if (missing.Count > 0)
        {
            Add("fail", "App-owned folders", "Missing: " + string.Join(", ", missing) + ".",
                "ensure_folders", "Create Folders");
        }
        else
        {
            var unwritable = folders.Where(f => !IsWritable(f.Path)).Select(f => f.Label).ToList();
            Add(unwritable.Count > 0 ? "fail" : "pass", "App-owned folders",
                unwritable.Count > 0
                    ? "Not writable: " + string.Join(", ", unwritable) + ". Check the folder permissions manually."
                    : "Config, log and output folders exist and are writable.");
        }

        foreach (var spec in ServiceController.Specs)
        {
            // Configured batch file.
            var raw = GetConfiguredPath(spec.Key);
            if (!string.IsNullOrWhiteSpace(raw) && File.Exists(raw))
            {
                Add("pass", $"{spec.Label} batch file", $"Configured file exists: {raw}");
            }
            else
            {
                Add("fail", $"{spec.Label} batch file",
                    string.IsNullOrWhiteSpace(raw) ? "No batch file is configured." : $"Configured file is missing: {raw}",
                    "open_settings", "Open Settings…");
            }

            // Processes + loopback HTTP.
            List<int> pids;
            var probeError = "";
            try
            {
                pids = await ServiceController.FindPidsForSpecAsync(spec.Key);
            }
            catch (Exception ex)
            {
                pids = new List<int>();
                probeError = ex.Message;
            }

            var portUp = false;
            foreach (var url in spec.Urls.Where(IsLoopbackUrl))
            {
                try
                {
                    using var response = await Http.GetAsync(url);
                    portUp = true;
                    break;
                }
                catch
                {
                    // try next URL
                }
            }

            var pidText = string.Join(", ", pids);
            if (pids.Count > 1)
            {
                Add("warn", $"{spec.Label} processes",
                    $"Multiple matching processes detected (PIDs {pidText}). HTTP responding: {(portUp ? "yes" : "no")}.",
                    "restart_service", "Restart…", spec.Key);
            }
            else if (pids.Count == 1 && portUp)
            {
                Add("pass", $"{spec.Label} processes",
                    $"Running with HTTP response (PID {pidText}). Instances started before the app are included.");
            }
            else if (pids.Count == 1)
            {
                var detail = $"Process detected (PID {pidText}), but HTTP is not responding yet.";
                if (probeError.Length > 0) detail += $" Process query warning: {probeError}";
                Add("warn", $"{spec.Label} processes", detail, "restart_service", "Restart…", spec.Key);
            }
            else if (portUp)
            {
                Add("warn", $"{spec.Label} processes",
                    "A configured loopback URL responds, but no matching process was found. Another local application may be using the port.");
            }
            else
            {
                var detail = "No matching process or loopback HTTP response detected.";
                if (probeError.Length > 0) detail += $" Process query warning: {probeError}";
                Add("info", $"{spec.Label} processes", detail);
            }

            // Active log error scan.
            var logPath = Path.Combine(_store.ActiveLogsDirectory, spec.LogFile);
            if (!File.Exists(logPath))
            {
                Add("info", $"{spec.Label} active log", "No active log file yet.");
                continue;
            }

            string[] allLines;
            try
            {
                allLines = File.ReadAllLines(logPath);
            }
            catch (Exception ex)
            {
                Add("warn", $"{spec.Label} active log", $"Could not read the app-owned log: {ex.Message}");
                continue;
            }

            var lines = allLines.Skip(Math.Max(0, allLines.Length - 200)).ToArray();

            var errorCount = lines.Count(line => ErrorLine.IsMatch(line));
            if (errorCount > 0)
            {
                Add("warn", $"{spec.Label} active log",
                    $"{errorCount} potential error line(s) in the last {lines.Length} lines of {spec.LogFile}.",
                    "open_logs", "Open Logs");
            }
            else
            {
                Add("pass", $"{spec.Label} active log",
                    $"No common error patterns in the last {lines.Length} lines.");
            }
        }

        RenderResults();
        var fails = _results.Count(r => r.Status == "fail");
        var warns = _results.Count(r => r.Status == "warn");
        SummaryText.Text = $"{_results.Count} checks — {fails} failed, {warns} warnings.";
        ActivityLog.Write($"Diagnostics: {_results.Count} checks — {fails} failed, {warns} warnings.");
        var kind = fails > 0 ? NoticeKind.Error : warns > 0 ? NoticeKind.Info : NoticeKind.Success;
        NoticeHub.Show(kind, $"Diagnostics: {_results.Count} checks — {fails} failed, {warns} warnings.", force: true);
    }

    private string? GetConfiguredPath(string key)
    {
        return _settings!.GetEffectiveServicePath(key + "_bat");
    }

    private List<(string Label, string Path)> AppFolders()
    {
        var root = _store!.RootDirectory;
        return new List<(string, string)>
        {
            ("Config", Path.Combine(root, "Config")),
            ("Active logs", _store.ActiveLogsDirectory),
            ("Backup logs", Path.Combine(_store.LogsDirectory, "Backup_logs")),
            ("Crash logs", Path.Combine(_store.LogsDirectory, "Crash_logs")),
            ("Image outputs", Path.Combine(root, "IMG_outputs")),
        };
    }

    private static bool IsWritable(string path)
    {
        try
        {
            var probe = Path.Combine(path, ".writeprobe");
            File.WriteAllText(probe, "");
            File.Delete(probe);
            return true;
        }
        catch
        {
            return false;
        }
    }

    private static bool IsLoopbackUrl(string url)
    {
        return url.Contains("127.0.0.1") || url.Contains("localhost") || url.Contains("::1");
    }

    private static async Task<(bool Ok, string Detail)> CheckPythonDependenciesAsync()
    {
        try
        {
            var psi = new ProcessStartInfo
            {
                FileName = "py",
                Arguments = "-c \"import OpenEXR, numpy; print('ok')\"",
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                UseShellExecute = false,
                CreateNoWindow = true
            };
            using var process = Process.Start(psi);
            if (process == null) return (false, "Could not start the Python launcher.");
            var output = await process.StandardOutput.ReadToEndAsync();
            await process.WaitForExitAsync();
            return process.ExitCode == 0 && output.Contains("ok")
                ? (true, "OpenEXR and numpy are available (used by the Image Extractor).")
                : (false, "OpenEXR or numpy is missing. Install the project requirements manually; diagnostics does not install software.");
        }
        catch (Exception ex)
        {
            return (false, $"Python check failed: {ex.Message}");
        }
    }

    private void Add(string status, string title, string detail, string? action = null, string? actionLabel = null, string? payload = null)
    {
        _results.Add(new DiagResult(status, title, detail, action, actionLabel, payload));
    }

    private void RenderResults()
    {
        ResultsPanel.Children.Clear();
        foreach (var result in _results)
        {
            var (brush, glyph) = result.Status switch
            {
                "pass" => ((Brush)Application.Current.Resources["TelemetryGoodBrush"], "\uE73E"),
                "warn" => ((Brush)Application.Current.Resources["TelemetryWarningBrush"], "\uE7BA"),
                "fail" => ((Brush)Application.Current.Resources["TelemetryErrorBrush"], "\uE711"),
                _ => ((Brush)Application.Current.Resources["ConceptMutedBrush"], "\uE946"),
            };

            var row = new Grid { ColumnSpacing = 10 };
            row.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(20) });
            row.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(190) });
            row.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            row.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });

            var icon = new FontIcon { Glyph = glyph, FontSize = 14, Foreground = brush, VerticalAlignment = VerticalAlignment.Top, Margin = new Thickness(0, 3, 0, 0) };
            Grid.SetColumn(icon, 0);
            row.Children.Add(icon);

            var title = new TextBlock
            {
                Text = result.Title,
                Foreground = (Brush)Application.Current.Resources["ConceptTextBrush"],
                FontWeight = Microsoft.UI.Text.FontWeights.SemiBold,
                TextWrapping = TextWrapping.Wrap,
                VerticalAlignment = VerticalAlignment.Top
            };
            Grid.SetColumn(title, 1);
            row.Children.Add(title);

            var detail = new TextBlock
            {
                Text = result.Detail,
                Style = (Style)Application.Current.Resources["MutedTextStyle"],
                FontSize = 12,
                TextWrapping = TextWrapping.Wrap,
                VerticalAlignment = VerticalAlignment.Top
            };
            Grid.SetColumn(detail, 2);
            row.Children.Add(detail);

            if (result.Action != null)
            {
                var button = new Button
                {
                    Content = result.ActionLabel ?? result.Action,
                    Style = (Style)Application.Current.Resources["PillButtonStyle"],
                    VerticalAlignment = VerticalAlignment.Top,
                    Tag = result
                };
                button.Click += ActionButton_Click;
                Grid.SetColumn(button, 3);
                row.Children.Add(button);
            }

            row.Margin = new Thickness(10, 0, 0, 0);
            ResultsPanel.Children.Add(row);
        }
    }

    private async void ActionButton_Click(object sender, RoutedEventArgs e)
    {
        if (sender is not Button { Tag: DiagResult result }) return;
        switch (result.Action)
        {
            case "ensure_folders":
                foreach (var folder in AppFolders())
                {
                    Directory.CreateDirectory(folder.Path);
                }
                SummaryText.Text = "App folders created.";
                ActivityLog.Write("Diagnostics: created app-owned folders.");
                break;
            case "open_logs":
                if (_store != null)
                {
                    Directory.CreateDirectory(_store.LogsDirectory);
                    Process.Start(new ProcessStartInfo { FileName = _store.LogsDirectory, UseShellExecute = true });
                }
                break;
            case "open_settings":
                _openSettings?.Invoke();
                break;
            case "restart_service":
                if (_controller != null && result.Payload != null)
                {
                    await _controller.RestartServiceAsync(result.Payload);
                }
                break;
        }
    }

    private void ExportButton_Click(object sender, RoutedEventArgs e)
    {
        if (_store == null || _results.Count == 0) return;
        try
        {
            Directory.CreateDirectory(_store.LogsDirectory);
            var path = Path.Combine(_store.LogsDirectory, $"diagnostics-{DateTime.Now:yyyyMMdd-HHmmss}.txt");
            var lines = new List<string>
            {
                $"AI Workflow Center {AppVersion.Version} — diagnostics report",
                $"Generated: {DateTime.Now:yyyy-MM-dd HH:mm:ss}",
                ""
            };
            foreach (var result in _results)
            {
                lines.Add($"[{result.Status.ToUpperInvariant()}] {result.Title}");
                lines.Add($"  {result.Detail}");
            }
            File.WriteAllLines(path, lines);
            Process.Start(new ProcessStartInfo { FileName = path, UseShellExecute = true });
            SummaryText.Text = $"Report exported: {Path.GetFileName(path)}";
            ActivityLog.Write($"Diagnostics: exported report {Path.GetFileName(path)}.");
        }
        catch (Exception ex)
        {
            SummaryText.Text = $"Export failed: {ex.Message}";
        }
    }
}
