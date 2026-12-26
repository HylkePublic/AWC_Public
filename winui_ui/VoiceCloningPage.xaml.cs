using System;
using System.Diagnostics;
using System.IO;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Windows.ApplicationModel.DataTransfer;
using Windows.Media.Core;
using Windows.Storage;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Voice Cloning tool for the Chatterbox TTS server: drop a reference clip,
/// name the voice, and save it as a 24 kHz mono WAV in Voice_outputs (ffmpeg
/// converts any input format). Optionally generates a test line through the
/// running server (POST /v1/audio/speech) with exaggeration/cfg_weight
/// sliders and plays the resulting sample.
/// </summary>
public sealed partial class VoiceCloningPage : UserControl
{
    private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromMinutes(3) };
    private const string ServerUrl = "http://127.0.0.1:8880/v1/audio/speech";

    private SettingsStore? _store;
    private Window? _owner;
    private string? _clipPath;
    private bool _busy;

    public VoiceCloningPage()
    {
        InitializeComponent();
    }

    public void Initialize(Window owner, SettingsStore store)
    {
        _owner = owner;
        _store = store;
    }

    private string VoicesDir => Path.Combine(_store!.RootDirectory, "Voice_outputs");

    private void Slider_ValueChanged(object sender, Microsoft.UI.Xaml.Controls.Primitives.RangeBaseValueChangedEventArgs e)
    {
        // ValueChanged fires while InitializeComponent is still parsing, before
        // the label fields exist — guard against null.
        if (MoodValueText != null)
        {
            MoodValueText.Text = MoodSlider.Value.ToString("0.00");
        }
        if (CfgValueText != null)
        {
            CfgValueText.Text = CfgSlider.Value.ToString("0.00");
        }
    }

    private void Root_DragOver(object sender, DragEventArgs e)
    {
        if (e.DataView.Contains(StandardDataFormats.StorageItems))
        {
            e.AcceptedOperation = DataPackageOperation.Copy;
            e.Handled = true;
        }
    }

    private void DropZone_DragEnter(object sender, DragEventArgs e)
    {
        DropZoneRect.Stroke = (Brush)Application.Current.Resources["ConceptAccentBrush"];
    }

    private void DropZone_DragLeave(object sender, DragEventArgs e)
    {
        DropZoneRect.Stroke = (Brush)Application.Current.Resources["ConceptMutedBrush"];
    }

    private async void Root_Drop(object sender, DragEventArgs e)
    {
        if (!e.DataView.Contains(StandardDataFormats.StorageItems)) return;
        e.Handled = true;
        DropZoneRect.Stroke = (Brush)Application.Current.Resources["ConceptMutedBrush"];
        var items = await e.DataView.GetStorageItemsAsync();
        foreach (var item in items)
        {
            if (item is StorageFile file)
            {
                _clipPath = file.Path;
                ClipLabel.Text = Path.GetFileName(file.Path);
                NoticeHub.Show(NoticeKind.Info, $"Reference clip: {Path.GetFileName(file.Path)}");
                break;
            }
        }
    }

    private async void CloneButton_Click(object sender, RoutedEventArgs e)
    {
        if (_busy || _store == null)
        {
            return;
        }
        var name = (VoiceNameBox.Text ?? string.Empty).Trim();
        if (!IsValidName(name))
        {
            NoticeHub.Show(NoticeKind.Error, "Voice name may only contain letters, numbers, spaces, - and _.", force: true);
            return;
        }

        var voicePath = Path.Combine(VoicesDir, name + ".wav");
        if (_clipPath == null && !File.Exists(voicePath))
        {
            NoticeHub.Show(NoticeKind.Error, "Drop a reference clip first, or reuse the name of an existing voice.", force: true);
            return;
        }

        _busy = true;
        CloneButton.IsEnabled = false;
        OutputText.Text = string.Empty;
        try
        {
            Directory.CreateDirectory(VoicesDir);

            if (_clipPath != null)
            {
                AppendLine($"Converting clip -> {voicePath}");
                var converted = await Task.Run(() => ConvertToVoiceWav(_clipPath, voicePath));
                if (!converted)
                {
                    AppendLine("ERROR: ffmpeg conversion failed.");
                    NoticeHub.Show(NoticeKind.Error, "Could not convert the clip (ffmpeg failed).", force: true);
                    return;
                }
                ActivityLog.Write($"Voice Cloning: saved voice '{name}'.");
                NoticeHub.Show(NoticeKind.Success, $"Voice '{name}' saved to Voice_outputs.", force: true);
            }

            var testLine = (TestLineBox.Text ?? string.Empty).Trim();
            if (testLine.Length > 0)
            {
                AppendLine("Generating test line via Chatterbox server...");
                var samplesDir = Path.Combine(VoicesDir, "Samples");
                Directory.CreateDirectory(samplesDir);
                var samplePath = Path.Combine(samplesDir, name + "_sample.wav");
                try
                {
                    await GenerateSampleAsync(testLine, name, samplePath);
                    AppendLine($"Sample saved: {samplePath}");
                    SamplePlayer.Source = MediaSource.CreateFromUri(new Uri(samplePath));
                    SamplePlayer.Visibility = Visibility.Visible;
                    ActivityLog.Write($"Voice Cloning: generated test sample for '{name}'.");
                    NoticeHub.Show(NoticeKind.Success, $"Test line generated: Samples/{name}_sample.wav", force: true);
                }
                catch (Exception ex)
                {
                    AppendLine($"ERROR: {ex.Message}");
                    NoticeHub.Show(NoticeKind.Error, "Test generation failed — is the Chatterbox service running?", force: true);
                }
            }
        }
        finally
        {
            _busy = false;
            CloneButton.IsEnabled = true;
        }
    }

    private static bool IsValidName(string name)
    {
        if (name.Length == 0 || name.Length > 64)
        {
            return false;
        }
        foreach (var c in name)
        {
            if (!char.IsLetterOrDigit(c) && c != '-' && c != '_' && c != ' ')
            {
                return false;
            }
        }
        return true;
    }

    private static bool ConvertToVoiceWav(string input, string output)
    {
        var psi = new ProcessStartInfo
        {
            FileName = "ffmpeg",
            Arguments = $"-y -i \"{input}\" -ar 24000 -ac 1 \"{output}\"",
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        using var process = Process.Start(psi);
        if (process == null)
        {
            return false;
        }
        var errorTask = process.StandardError.ReadToEndAsync();
        process.WaitForExit();
        var error = errorTask.Result;
        if (process.ExitCode != 0 || !File.Exists(output))
        {
            Debug.WriteLine(error);
            return false;
        }
        return true;
    }

    private async Task GenerateSampleAsync(string text, string voice, string samplePath)
    {
        var payload = JsonSerializer.Serialize(new
        {
            model = "chatterbox",
            input = text,
            voice,
            response_format = "wav",
            exaggeration = Math.Round(MoodSlider.Value, 2),
            cfg_weight = Math.Round(CfgSlider.Value, 2)
        });
        using var content = new StringContent(payload, Encoding.UTF8, "application/json");
        using var response = await Http.PostAsync(ServerUrl, content);
        response.EnsureSuccessStatusCode();
        var bytes = await response.Content.ReadAsByteArrayAsync();
        await File.WriteAllBytesAsync(samplePath, bytes);
    }

    private void AppendLine(string text)
    {
        OutputText.Text += (OutputText.Text.Length > 0 ? "\n" : string.Empty) + text;
    }
}
