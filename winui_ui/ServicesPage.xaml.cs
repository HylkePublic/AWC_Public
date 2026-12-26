using System;
using System.Collections.Generic;
using System.IO;
using Windows.System;
using Microsoft.UI;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Documents;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Services page: duplicate dashboard service cards, the telemetry graph,
/// and the service log live tail with source selector, pause/refresh and
/// the command input bar (ported from the PySide6 services page).
/// </summary>
public sealed partial class ServicesPage : UserControl
{
    private static readonly Dictionary<string, string> LogSources = new()
    {
        ["llama server"] = "llama-server.log",
        ["OpenWebUI"] = "openwebui.log",
        ["ComfyUI"] = "comfyui.log",
        ["Chatterbox"] = "chatterbox.log",
    };

    private readonly DispatcherTimer _tailTimer;
    private string? _ghostSuggestion;
    private ServiceController? _controller;
    private SettingsStore? _store;
    private LogTail? _tail;
    private bool _paused;
    private bool _initializing;
    private string _currentSource = "llama server";

    private static readonly string[] CommandSuggestions =
    {
        "status",
        "clear",
        "killall",
        "start llama",
        "start openwebui",
        "start comfy",
        "start chatterbox",
        "start all",
        "stop llama",
        "stop openwebui",
        "stop comfy",
        "stop chatterbox",
        "stop all",
        "notify error",
        "notify warning",
        "notify info",
        "notify success",
    };

    public ServicesPage()
    {
        InitializeComponent();
        _tailTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(500) };
        _tailTimer.Tick += (_, _) => PollTail();
        CommandInput.TextChanged += CommandInput_TextChanged;
        CommandInput.SelectionChanged += CommandInput_SelectionChanged;
    }

    public void Initialize(Window owner, ServiceController controller, SettingsStore store, AppSettings settings)
    {
        _controller = controller;
        _store = store;
        _initializing = true;
        LlamaCard.Initialize(controller, "llama");
        OpenWebUiCard.Initialize(controller, "openwebui");
        ComfyUiCard.Initialize(controller, "comfy");
        ChatterboxCard.Initialize(controller, "chatterbox");
        TileColumn.Initialize(controller);
        ServicesTelemetryGraph.Initialize(controller);

        LogSourceSelector.Items.Clear();
        foreach (var label in LogSources.Keys)
        {
            LogSourceSelector.Items.Add(new ComboBoxItem { Content = label, Tag = label });
        }
        LogSourceSelector.SelectedIndex = 0;
        _initializing = false;
        SelectSource(_currentSource);
        _tailTimer.Start();
    }

    public void RefreshTheme()
    {
        LlamaCard.RefreshTheme();
        OpenWebUiCard.RefreshTheme();
        ComfyUiCard.RefreshTheme();
        ServicesTelemetryGraph.RefreshTheme();
    }

    public void ApplyTileMode(string mode) => TileColumn.ApplyTileMode(mode);

    private void SelectSource(string label)
    {
        if (_store == null || !LogSources.TryGetValue(label, out var fileName))
        {
            return;
        }
        _currentSource = label;
        var path = Path.Combine(_store.ActiveLogsDirectory, fileName);
        _tail = new LogTail(path);
        _tail.ResetToTail();
        LogFeed.Clear();
        LogFeed.AppendLine($"--- Tailing {fileName} ---");
        foreach (var line in _tail.Poll())
        {
            LogFeed.AppendLine(line.Text, line.Severity);
        }
        LogFeed.ScrollToEnd();
    }

    private void PollTail()
    {
        if (_paused || _tail == null)
        {
            return;
        }
        var hasError = false;
        foreach (var line in _tail.Poll())
        {
            LogFeed.AppendLine(line.Text, line.Severity);
            if (line.Severity == LogSeverity.Error)
            {
                hasError = true;
            }
        }
        // Startup noise is expected and usually harmless: only banner errors
        // from a service that is already running. Startup failures banner
        // from ServiceController itself.
        if (hasError && _controller != null &&
            _controller.GetStatus(SourceKey(_currentSource)) == "running")
        {
            NoticeHub.Show(NoticeKind.Error, $"An error was detected in {_currentSource}");
        }
    }

    private static string SourceKey(string label) => label switch
    {
        "llama server" => "llama",
        "OpenWebUI" => "openwebui",
        "ComfyUI" => "comfy",
        "Chatterbox" => "chatterbox",
        _ => "llama",
    };

    private void LogSourceSelector_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (_initializing || LogSourceSelector.SelectedItem is not ComboBoxItem item)
        {
            return;
        }
        SelectSource(item.Tag?.ToString() ?? _currentSource);
    }

    private void PauseButton_Click(object sender, RoutedEventArgs e)
    {
        _paused = !_paused;
        PauseButton.Content = _paused ? "Resume" : "Pause";
        ActivityLog.Write(_paused ? "Service log tail paused." : "Service log tail resumed.");
    }

    private void RefreshButton_Click(object sender, RoutedEventArgs e)
    {
        SelectSource(_currentSource);
    }

    private void CommandInput_KeyDown(object sender, KeyRoutedEventArgs e)
    {
        if (e.Key == VirtualKey.Enter)
        {
            HideGhost();
            RunCommand();
        }
        else if (e.Key == VirtualKey.Escape)
        {
            HideGhost();
        }
        else if (e.Key == VirtualKey.Tab && _ghostSuggestion != null)
        {
            e.Handled = true;
            AcceptGhost();
        }
        else if (e.Key == VirtualKey.Right && _ghostSuggestion != null &&
                 CommandInput.SelectionStart == CommandInput.Text.Length)
        {
            e.Handled = true;
            AcceptGhost();
        }
    }

    private void CommandInput_TextChanged(object sender, TextChangedEventArgs e) => RefreshGhost();

    private void CommandInput_SelectionChanged(object sender, RoutedEventArgs e) => RefreshGhost();

    private void AcceptGhost()
    {
        if (_ghostSuggestion == null)
        {
            return;
        }
        CommandInput.Text = _ghostSuggestion + " ";
        CommandInput.Select(CommandInput.Text.Length, 0);
        RefreshGhost();
    }

    private void HideGhost()
    {
        _ghostSuggestion = null;
        CommandGhost.Visibility = Visibility.Collapsed;
    }

    private void RefreshGhost()
    {
        var text = CommandInput.Text;
        _ghostSuggestion = null;
        if (text.Length > 0 && CommandInput.SelectionStart == text.Length)
        {
            // Closest match: shortest suggestion starting with the typed text.
            _ghostSuggestion = CommandSuggestions
                .Where(s => s.StartsWith(text, StringComparison.OrdinalIgnoreCase) &&
                            !s.Equals(text, StringComparison.OrdinalIgnoreCase))
                .OrderBy(s => s.Length)
                .FirstOrDefault();
        }
        CommandGhost.Inlines.Clear();
        if (_ghostSuggestion == null)
        {
            CommandGhost.Visibility = Visibility.Collapsed;
            return;
        }
        // Transparent prefix run lets the TextBox's own text show through;
        // the muted remainder run renders the completion inline in the field.
        CommandGhost.Inlines.Add(new Run { Text = text, Foreground = new SolidColorBrush(Colors.Transparent) });
        CommandGhost.Inlines.Add(new Run
        {
            Text = _ghostSuggestion.Substring(text.Length),
            Foreground = (Brush)Application.Current.Resources["ConceptMutedBrush"],
        });
        CommandGhost.Visibility = Visibility.Visible;
    }

    private void SendCommandButton_Click(object sender, RoutedEventArgs e)
    {
        RunCommand();
    }

    private void RunCommand()
    {
        if (_controller == null)
        {
            return;
        }
        var raw = CommandInput.Text.Trim();
        CommandInput.Text = string.Empty;
        if (raw.Length == 0)
        {
            return;
        }

        ActivityLog.Write($"> {raw}");
        var parts = raw.TrimStart('/').ToLowerInvariant().Split(' ', StringSplitOptions.RemoveEmptyEntries);
        var verb = parts[0];
        switch (verb)
        {
            case "status":
                foreach (var spec in ServiceController.Specs)
                {
                    ActivityLog.Write($"{spec.Label}: {ServiceController.StatusText(_controller.GetStatus(spec.Key))}");
                }
                break;
            case "clear":
                LogFeed.Clear();
                break;
            case "start":
            case "stop":
                if (parts.Length < 2)
                {
                    ActivityLog.Write("Usage: start/stop <llama|openwebui|comfy|chatterbox|all>");
                    break;
                }
                RunStartStop(verb, parts[1]);
                break;
            case "killall":
            case "kill":
                _ = _controller.KillAllAsync();
                break;
            case "notify":
                RunNotify(parts);
                break;
            default:
                ActivityLog.Write("Unknown command. Try: status, start/stop <llama|openwebui|comfy|chatterbox|all>, killall, notify <error|warning|info|success>, clear");
                break;
        }
    }

    private void RunNotify(string[] parts)
    {
        if (parts.Length < 2)
        {
            ActivityLog.Write("Usage: notify <error|warning|info|success>");
            return;
        }
        switch (parts[1])
        {
            case "error":
                NoticeHub.Show(NoticeKind.Error, $"An error was detected in {_currentSource}", force: true);
                break;
            case "warning":
                NoticeHub.Show(NoticeKind.Warning, $"A warning was detected in {_currentSource}", force: true);
                break;
            case "info":
                NoticeHub.Show(NoticeKind.Info, "System notice placeholder — admin messages will appear here.", force: true);
                break;
            case "success":
                NoticeHub.Show(NoticeKind.Success, "Successfully extracted (9) images.", force: true);
                break;
            default:
                ActivityLog.Write("Unknown notice kind. Use error, warning, info or success.");
                break;
        }
    }

    private void RunStartStop(string verb, string target)
    {
        if (_controller == null)
        {
            return;
        }
        if (target == "all")
        {
            if (verb == "start")
            {
                _ = _controller.LaunchAllAsync();
            }
            else
            {
                _ = _controller.StopAllAsync();
            }
            return;
        }
        if (target is not ("llama" or "openwebui" or "comfy" or "chatterbox"))
        {
            ActivityLog.Write($"Unknown target '{target}'. Use llama, openwebui, comfy, chatterbox or all.");
            return;
        }
        if (verb == "start")
        {
            _ = _controller.StartServiceAsync(target);
        }
        else
        {
            _ = _controller.StopServiceAsync(target);
        }
    }
}
