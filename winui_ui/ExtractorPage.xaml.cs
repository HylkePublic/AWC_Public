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
/// and shows progress, the output log and a preview grid of the results.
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
            OutputText.Text = "No folder selected.";
            return;
        }

        if (!File.Exists(ScriptPath))
        {
            OutputText.Text = $"Extraction script not found: {ScriptPath}";
            NoticeHub.Show(NoticeKind.Error, "Extraction script not found.", force: true);
            return;
        }

        _running = true;
        ExtractButton.IsEnabled = false;
        OutputText.Text = "Extracting…";
        GridLabel.Visibility = Visibility.Collapsed;
        GridBorder.Visibility = Visibility.Collapsed;
        PreviewGrid.Children.Clear();
        _previewPaths.Clear();
        _batchDir = null;

        try
        {
            await Task.Run(() => RunExtraction(_folder, OutputRoot));
        }
        catch (Exception ex)
        {
            AppendLine($"ERROR: {ex.Message}");
        }
        finally
        {
            _running = false;
            DispatcherQueue.TryEnqueue(() =>
            {
                ExtractButton.IsEnabled = true;
                ExtractButton.Content = "Extract";
            });
        }
    }

    private void RunExtraction(string inputFolder, string outputRoot)
    {
        var psi = new ProcessStartInfo
        {
            FileName = "py",
            Arguments = $"\"{ScriptPath}\" \"{inputFolder}\" \"{outputRoot}\"",
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true
        };

        using var process = Process.Start(psi);
        if (process == null)
        {
            AppendLine("ERROR: could not start the Python launcher (py).");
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
            AppendLine($"STDERR: {error.Trim()}");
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
            DispatcherQueue.TryEnqueue(() => ExtractButton.Content = $"Extracting {rest}…");
        }
        else if (line.StartsWith("OK "))
        {
            AppendLine($"[OK] {line.Substring(3)}");
        }
        else if (line.StartsWith("FAILED "))
        {
            AppendLine($"[FAILED] {line.Substring(7)}");
        }
        else if (line == "NOFILES")
        {
            AppendLine("No .exr files found in the selected folder.");
            NoticeHub.Show(NoticeKind.Info, "No .exr files found in the selected folder.", force: true);
        }
        else if (line == "DONE")
        {
            AppendLine("Done.");
            DispatcherQueue.TryEnqueue(() =>
            {
                ExtractButton.Content = "Extract";
                LoadPreviewGrid();
            });
        }
        else
        {
            AppendLine(line);
        }
    }

    private void AppendLine(string text)
    {
        DispatcherQueue.TryEnqueue(() =>
        {
            OutputText.Text += (OutputText.Text.Length > 0 ? "\n" : "") + text;
        });
    }

    private void LoadPreviewGrid()
    {
        if (_batchDir == null || !Directory.Exists(_batchDir))
        {
            return;
        }

        var paths = Directory.GetFiles(_batchDir, "*.png")
            .OrderBy(p => p, StringComparer.OrdinalIgnoreCase)
            .ToList();
        _previewPaths.Clear();
        _previewPaths.AddRange(paths);
        PreviewGrid.Children.Clear();

        foreach (var path in paths)
        {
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
        }

        GridLabel.Visibility = paths.Count > 0 ? Visibility.Visible : Visibility.Collapsed;
        GridBorder.Visibility = paths.Count > 0 ? Visibility.Visible : Visibility.Collapsed;
        ActivityLog.Write($"Image Extractor: extracted {paths.Count} PNG(s) to {_batchDir}.");
        if (paths.Count > 0)
        {
            NoticeHub.Show(NoticeKind.Success, $"Extracted {paths.Count} image(s).", force: true);
        }
        else
        {
            NoticeHub.Show(NoticeKind.Info, "Extraction finished with no images.", force: true);
        }
    }
}
