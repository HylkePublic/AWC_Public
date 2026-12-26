using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Media.Imaging;
using Windows.ApplicationModel.DataTransfer;
using Windows.Storage;
using Windows.Storage.Pickers;
using WinRT.Interop;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Image Extractor tool: EXR folder → 16-bit sRGB PNGs. The extraction engine
/// runs through the local Python CLI (tools/extract_exr.py, OpenEXR + numpy —
/// the same engine the PySide6 app uses); this page drives it via subprocess
/// and shows progress in the main card, a live feed of the run and a preview
/// grid that fills with images one by one as they are extracted.
/// </summary>
public sealed partial class ExtractorPage : UserControl
{
    private SettingsStore? _store;
    private Window? _owner;
    private string? _folder;
    private string? _batchDir;
    private bool _running;
    private readonly List<string> _previewPaths = new();

    public ExtractorPage()
    {
        InitializeComponent();
    }

    public void Initialize(Window owner, SettingsStore store)
    {
        _owner = owner;
        _store = store;
    }

    private string ScriptPath => Path.Combine(_store!.RootDirectory, "winui_ui", "tools", "extract_exr.py");
    private string OutputRoot => Path.Combine(_store!.RootDirectory, "IMG_outputs");

    private async void BrowseButton_Click(object sender, RoutedEventArgs e)
    {
        if (_owner == null) return;
        var picker = new FolderPicker();
        picker.FileTypeFilter.Add("*");
        var hwnd = WindowNative.GetWindowHandle(_owner);
        InitializeWithWindow.Initialize(picker, hwnd);
        var folder = await picker.PickSingleFolderAsync();
        if (folder != null)
        {
            SetFolder(folder.Path);
        }
    }

    private void SetFolder(string path)
    {
        _folder = path;
        FolderLabel.Text = path;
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
            if (item is StorageFolder folder)
            {
                SetFolder(folder.Path);
                NoticeHub.Show(NoticeKind.Info, $"Folder: {Path.GetFileName(folder.Path)}");
                break;
            }
            if (item is StorageFile file)
            {
                SetFolder(Path.GetDirectoryName(file.Path) ?? file.Path);
                NoticeHub.Show(NoticeKind.Info, $"Folder: {Path.GetFileName(Path.GetDirectoryName(file.Path))}");
                break;
            }
        }
    }

    private async void ExtractButton_Click(object sender, RoutedEventArgs e)
    {
        if (_running) return;
        if (string.IsNullOrEmpty(_folder))
        {
            FeedView.Clear();
            FeedView.AppendLine("No folder selected.", LogSeverity.Warning);
            return;
        }

        if (!File.Exists(ScriptPath))
        {
            FeedView.Clear();
            FeedView.AppendLine($"Extraction script not found: {ScriptPath}", LogSeverity.Error);
            NoticeHub.Show(NoticeKind.Error, "Extraction script not found.", force: true);
            return;
        }

        _running = true;
        ExtractButton.IsEnabled = false;
        FeedView.Clear();
        FeedView.AppendLine("Extracting…");
        GridLabel.Visibility = Visibility.Collapsed;
        GridBorder.Visibility = Visibility.Collapsed;
        GridEmptyText.Visibility = Visibility.Visible;
        PreviewGrid.Children.Clear();
        _previewPaths.Clear();
        _batchDir = null;
        ProgressPanel.Visibility = Visibility.Visible;
        ExtractProgress.Value = 0;
        ProgressText.Text = "Preparing…";

        try
        {
            await Task.Run(() => RunExtraction(_folder, OutputRoot));
        }
        catch (Exception ex)
        {
            AppendLine($"ERROR: {ex.Message}", LogSeverity.Error);
        }
        finally
        {
            _running = false;
            DispatcherQueue.TryEnqueue(() => ExtractButton.IsEnabled = true);
        }
    }

    private void RunExtraction(string inputFolder, string outputRoot)
    {
        var psi = new ProcessStartInfo
        {
            FileName = "py",
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        psi.ArgumentList.Add(ScriptPath);
        psi.ArgumentList.Add(inputFolder);
        psi.ArgumentList.Add(outputRoot);

        using var process = Process.Start(psi);
        if (process == null)
        {
            AppendLine("ERROR: could not start the Python launcher (py).", LogSeverity.Error);
            NoticeHub.Show(NoticeKind.Error, "Could not start the Python launcher (py).", force: true);
            return;
        }

        string? line;
        while ((line = process.StandardOutput.ReadLine()) != null)
        {
            HandleLine(line);
        }

        var error = process.StandardError.ReadToEnd();
        process.WaitForExit();
        if (!string.IsNullOrWhiteSpace(error))
        {
            AppendLine($"STDERR: {error.Trim()}", LogSeverity.Warning);
        }
    }

    private void HandleLine(string line)
    {
        if (line.StartsWith("OUTPUT "))
        {
            _batchDir = line.Substring("OUTPUT ".Length);
            AppendLine($"Output: {_batchDir}");
        }
        else if (line.StartsWith("PROGRESS "))
        {
            var rest = line.Substring("PROGRESS ".Length);
            var slash = rest.IndexOf('/');
            var space = rest.IndexOf(' ');
            if (slash > 0
                && space > slash
                && int.TryParse(rest.Substring(0, slash), out var done)
                && int.TryParse(rest.Substring(slash + 1, space - slash - 1), out var total)
                && total > 0)
            {
                var name = rest.Substring(space + 1);
                DispatcherQueue.TryEnqueue(() =>
                {
                    ExtractProgress.Value = done * 100.0 / total;
                    ProgressText.Text = $"Extracting {done}/{total} — {name}";
                });
            }
        }
        else if (line.StartsWith("OK "))
        {
            var name = line.Substring(3);
            AppendLine($"[OK] {name}", LogSeverity.Success);
            if (_batchDir != null)
            {
                // The script reports the source .exr name but writes <stem>.png.
                var pngName = Path.GetFileNameWithoutExtension(name) + ".png";
                var path = Path.Combine(_batchDir, pngName);
                DispatcherQueue.TryEnqueue(() => AddPreviewImage(path));
            }
        }
        else if (line.StartsWith("FAILED "))
        {
            AppendLine($"[FAILED] {line.Substring(7)}", LogSeverity.Error);
        }
        else if (line == "NOFILES")
        {
            AppendLine("No .exr files found in the selected folder.", LogSeverity.Warning);
            DispatcherQueue.TryEnqueue(() =>
            {
                ProgressText.Text = "Done — no images";
                NoticeHub.Show(NoticeKind.Info, "No .exr files found in the selected folder.", force: true);
            });
        }
        else if (line == "DONE")
        {
            AppendLine("Done.", LogSeverity.Success);
            DispatcherQueue.TryEnqueue(FinalizeExtraction);
        }
        else
        {
            AppendLine(line);
        }
    }

    private void AppendLine(string text, LogSeverity severity = LogSeverity.Neutral)
    {
        DispatcherQueue.TryEnqueue(() => FeedView.AppendLine(text, severity));
    }

    /// <summary>Adds one extracted image to the grid as soon as its OK line arrives.</summary>
    private void AddPreviewImage(string path)
    {
        if (_previewPaths.Contains(path) || !File.Exists(path))
        {
            return;
        }
        _previewPaths.Add(path);
        var image = new Image
        {
            Width = 150,
            Height = 150,
            Margin = new Thickness(4),
            Stretch = Stretch.UniformToFill,
            Tag = path
        };
        var bitmap = new BitmapImage();
        bitmap.UriSource = new Uri(path);
        bitmap.DecodePixelWidth = 300;
        image.Source = bitmap;
        image.Tapped += (_, _) => ZoomOverlay.Instance?.Show(_previewPaths, _previewPaths.IndexOf(path));
        PreviewGrid.Children.Add(image);
        GridLabel.Visibility = Visibility.Visible;
        GridBorder.Visibility = Visibility.Visible;
        GridEmptyText.Visibility = Visibility.Collapsed;
        DispatcherQueue.TryEnqueue(() => GridScroll.ChangeView(null, GridScroll.ScrollableHeight, null));
    }

    /// <summary>Runs on the UI thread when the DONE line arrives.</summary>
    private void FinalizeExtraction()
    {
        if (_previewPaths.Count == 0)
        {
            LoadPreviewGrid();
        }
        var count = _previewPaths.Count;
        ExtractProgress.Value = 100;
        ProgressText.Text = count > 0 ? $"Done — {count} image(s)" : "Done — no images";
        GridEmptyText.Visibility = count > 0 ? Visibility.Collapsed : Visibility.Visible;
        if (_batchDir != null)
        {
            ActivityLog.Write($"Image Extractor: extracted {count} PNG(s) to {_batchDir}.");
        }
        NoticeHub.Show(
            count > 0 ? NoticeKind.Success : NoticeKind.Info,
            count > 0 ? $"Extracted {count} image(s)." : "Extraction finished with no images.",
            force: true);
    }

    /// <summary>Fallback population path: scans the batch directory for PNGs.</summary>
    private void LoadPreviewGrid()
    {
        if (_batchDir == null || !Directory.Exists(_batchDir))
        {
            return;
        }

        var paths = Directory.GetFiles(_batchDir, "*.png")
            .OrderBy(p => p, StringComparer.OrdinalIgnoreCase)
            .ToList();
        foreach (var path in paths)
        {
            AddPreviewImage(path);
        }
    }
}
