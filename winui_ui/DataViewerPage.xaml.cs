using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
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
/// Data Viewer tool (native port of the PySide6 page): drag &amp; drop or browse
/// media files, cycle through them with the combo, read embedded AI generation
/// metadata (native PNG parser) and preview the image with a click-to-zoom overlay.
/// </summary>
public sealed partial class DataViewerPage : UserControl
{
    private static readonly string[] ImageExtensions = { ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp" };

    private const int MaxRecent = 10;

    private Window? _owner;
    private readonly List<string> _mediaPaths = new();
    private readonly List<string> _recentPaths = new();
    private bool _updatingCombo;

    private string RecentFilePath => Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
        "AIWorkflowCenter", "data_viewer_recent.txt");

    public DataViewerPage()
    {
        InitializeComponent();
    }

    public void Initialize(Window owner)
    {
        _owner = owner;
        LoadRecent();
    }

    private async void BrowseButton_Click(object sender, RoutedEventArgs e)
    {
        if (_owner == null) return;
        var picker = new FileOpenPicker();
        foreach (var ext in ImageExtensions)
        {
            picker.FileTypeFilter.Add(ext);
        }
        var hwnd = WindowNative.GetWindowHandle(_owner);
        InitializeWithWindow.Initialize(picker, hwnd);
        var file = await picker.PickSingleFileAsync();
        if (file != null)
        {
            AddMedia(file.Path);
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
            if (item is StorageFile file && IsSupported(file.Path))
            {
                AddMedia(file.Path);
            }
        }
    }

    private static bool IsSupported(string path)
    {
        return ImageExtensions.Contains(Path.GetExtension(path).ToLowerInvariant());
    }

    private void AddMedia(string path)
    {
        if (_mediaPaths.Contains(path)) return;
        _mediaPaths.Add(path);
        _updatingCombo = true;
        MediaCombo.Items.Add(new ComboBoxItem { Content = Path.GetFileName(path), Tag = path });
        MediaCombo.SelectedIndex = MediaCombo.Items.Count - 1;
        _updatingCombo = false;
        ShowMedia(path);
        NoticeHub.Show(NoticeKind.Success, $"Loaded {Path.GetFileName(path)}.");
    }

    private void MediaCombo_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (_updatingCombo) return;
        if (MediaCombo.SelectedItem is ComboBoxItem { Tag: string path })
        {
            ShowMedia(path);
        }
    }

    private void ShowMedia(string path)
    {
        FileLabel.Text = path;
        OutputText.Text = string.Join("\n", MetadataReader.Summarize(path));

        if (IsSupported(path))
        {
            var bitmap = new BitmapImage();
            bitmap.UriSource = new Uri(path);
            bitmap.DecodePixelWidth = 900;
            PreviewImage.Source = bitmap;
            PreviewBorder.Visibility = Visibility.Visible;
        }
        else
        {
            PreviewImage.Source = null;
            PreviewBorder.Visibility = Visibility.Collapsed;
        }

        ActivityLog.Write($"Data Viewer: loaded {Path.GetFileName(path)}.");
        AddRecent(path);
    }

    private void AddRecent(string path)
    {
        _recentPaths.Remove(path);
        _recentPaths.Insert(0, path);
        if (_recentPaths.Count > MaxRecent)
        {
            _recentPaths.RemoveRange(MaxRecent, _recentPaths.Count - MaxRecent);
        }
        SaveRecent();
        RefreshRecentUI();
    }

    private void LoadRecent()
    {
        try
        {
            if (File.Exists(RecentFilePath))
            {
                foreach (var line in File.ReadAllLines(RecentFilePath))
                {
                    var path = line.Trim();
                    if (path.Length > 0 && IsSupported(path) && File.Exists(path) && !_recentPaths.Contains(path))
                    {
                        _recentPaths.Add(path);
                    }
                    if (_recentPaths.Count >= MaxRecent)
                    {
                        break;
                    }
                }
            }
        }
        catch (IOException)
        {
        }
        RefreshRecentUI();
    }

    private void SaveRecent()
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(RecentFilePath)!);
            File.WriteAllLines(RecentFilePath, _recentPaths);
        }
        catch (IOException)
        {
        }
    }

    private void RefreshRecentUI()
    {
        RecentPanel.Children.Clear();
        foreach (var path in _recentPaths)
        {
            var image = new Image
            {
                Width = 96,
                Height = 96,
                Stretch = Stretch.UniformToFill,
                Tag = path
            };
            var bitmap = new BitmapImage();
            bitmap.UriSource = new Uri(path);
            bitmap.DecodePixelWidth = 200;
            image.Source = bitmap;
            image.Tapped += (_, _) =>
            {
                if (File.Exists(path))
                {
                    ShowMedia(path);
                }
                else
                {
                    _recentPaths.Remove(path);
                    SaveRecent();
                    RefreshRecentUI();
                }
            };
            RecentPanel.Children.Add(image);
        }
        RecentEmptyText.Visibility = _recentPaths.Count == 0 ? Visibility.Visible : Visibility.Collapsed;
    }

    private void PreviewBorder_Tapped(object sender, Microsoft.UI.Xaml.Input.TappedRoutedEventArgs e)
    {
        if (PreviewImage.Source == null)
        {
            return;
        }
        var paths = _recentPaths.Where(File.Exists).ToList();
        if (paths.Count == 0)
        {
            return;
        }
        var index = paths.IndexOf(FileLabel.Text);
        ZoomOverlay.Instance?.Show(paths, index >= 0 ? index : 0);
    }
}
