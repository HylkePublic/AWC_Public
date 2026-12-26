using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Windows.ApplicationModel.DataTransfer;
using Windows.Media.Core;
using Windows.Storage;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Voice Isolator tool: drop an audio clip and clean it with an ffmpeg
/// filter chain (high-pass rumble removal, afftdn denoise, compression,
/// optional loudness normalization). Cleaned clips save as WAV in
/// Voice_outputs\Cleaned. Noise removal only — no source separation.
/// </summary>
public sealed partial class VoiceIsolatorPage : UserControl
{
    private SettingsStore? _store;
    private Window? _owner;
    private string? _inputPath;
    private string? _lastOutputPath;
    private bool _busy;

    public VoiceIsolatorPage()
    {
        InitializeComponent();
    }

    public void Initialize(Window owner, SettingsStore store)
    {
        _owner = owner;
        _store = store;
    }

    private string OutputDir => Path.Combine(_store!.RootDirectory, "Voice_outputs", "Cleaned");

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
                _inputPath = file.Path;
                InputLabel.Text = Path.GetFileName(file.Path);
                if (string.IsNullOrWhiteSpace(OutputNameBox.Text))
                {
                    OutputNameBox.Text = Path.GetFileNameWithoutExtension(file.Path) + "_clean";
                }
                NoticeHub.Show(NoticeKind.Info, $"Clip: {Path.GetFileName(file.Path)}");
                break;
            }
        }
    }

    private async void CleanButton_Click(object sender, RoutedEventArgs e)
    {
        if (_busy || _store == null)
        {
            return;
        }
        if (_inputPath == null)
        {
            NoticeHub.Show(NoticeKind.Error, "Drop an audio clip first.", force: true);
            return;
        }
        var name = (OutputNameBox.Text ?? string.Empty).Trim();
        if (!IsValidName(name))
        {
            NoticeHub.Show(NoticeKind.Error, "Output name may only contain letters, numbers, spaces, - and _.", force: true);
            return;
        }

        _busy = true;
        CleanButton.IsEnabled = false;
        OutputText.Text = string.Empty;
        try
        {
            Directory.CreateDirectory(OutputDir);
            var outputPath = Path.Combine(OutputDir, name + ".wav");
            var chain = BuildFilterChain();
            AppendLine($"Cleaning {Path.GetFileName(_inputPath)}");
            AppendLine($"Filters: {chain}");

            var result = await Task.Run(() => RunFfmpeg(_inputPath, outputPath, chain));
            if (!result.Success)
            {
                AppendLine("ERROR: ffmpeg failed:");
                AppendLine(result.Error);
                NoticeHub.Show(NoticeKind.Error, "Cleaning failed — see the log for the ffmpeg error.", force: true);
                return;
            }

            _lastOutputPath = outputPath;
            AppendLine($"Saved: {outputPath}");
            ActivityLog.Write($"Voice Isolator: cleaned {Path.GetFileName(_inputPath)} -> {name}.wav.");
            NoticeHub.Show(NoticeKind.Success, $"Cleaned clip saved: Cleaned/{name}.wav", force: true);
            Play(outputPath);
        }
        finally
        {
            _busy = false;
            CleanButton.IsEnabled = true;
        }
    }

    private string BuildFilterChain()
    {
        var parts = new List<string>();
        if (RumbleCheckBox.IsChecked == true)
        {
            parts.Add("highpass=f=80");
        }
        var (nr, nf) = StrengthCombo.SelectedIndex switch
        {
            0 => (6, -40),
            2 => (18, -60),
            _ => (12, -50),
        };
        parts.Add($"afftdn=nr={nr}:nf={nf}");
        parts.Add("acompressor=threshold=-20dB:ratio=3:attack=5:release=80:makeup=2");
        if (NormalizeCheckBox.IsChecked == true)
        {
            parts.Add("loudnorm=I=-16:TP=-1.5:LRA=11");
        }
        return string.Join(",", parts);
    }

    private static (bool Success, string Error) RunFfmpeg(string input, string output, string chain)
    {
        var psi = new ProcessStartInfo
        {
            FileName = "ffmpeg",
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        psi.ArgumentList.Add("-y");
        psi.ArgumentList.Add("-i");
        psi.ArgumentList.Add(input);
        psi.ArgumentList.Add("-af");
        psi.ArgumentList.Add(chain);
        // loudnorm upsamples to 192 kHz internally — pin the output back down.
        psi.ArgumentList.Add("-ar");
        psi.ArgumentList.Add("48000");
        psi.ArgumentList.Add(output);

        using var process = Process.Start(psi);
        if (process == null)
        {
            return (false, "could not start ffmpeg");
        }
        var errorTask = process.StandardError.ReadToEndAsync();
        process.WaitForExit();
        var error = errorTask.Result;
        if (process.ExitCode != 0 || !File.Exists(output))
        {
            var tail = error.Length > 800 ? error.Substring(error.Length - 800) : error;
            return (false, tail);
        }
        return (true, string.Empty);
    }

    private void PlayOriginalButton_Click(object sender, RoutedEventArgs e)
    {
        if (_inputPath != null)
        {
            Play(_inputPath);
        }
    }

    private void PlayCleanedButton_Click(object sender, RoutedEventArgs e)
    {
        if (_lastOutputPath != null)
        {
            Play(_lastOutputPath);
        }
    }

    private void Play(string path)
    {
        SamplePlayer.Source = MediaSource.CreateFromUri(new Uri(path));
        SamplePlayer.Visibility = Visibility.Visible;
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

    private void AppendLine(string text)
    {
        OutputText.Text += (OutputText.Text.Length > 0 ? "\n" : string.Empty) + text;
    }
}
