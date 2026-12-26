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

    private Window? _owner;
    private readonly List<string> _mediaPaths = new();
    private bool _updatingCombo;

    public DataViewerPage()
    {
        InitializeComponent();
    }

    public void Initialize(Window owner)
    {
        _owner = owner;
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
    }

    private void PreviewBorder_Tapped(object sender, Microsoft.UI.Xaml.Input.TappedRoutedEventArgs e)
    {
        if (_mediaPaths.Count > 0 && PreviewImage.Source != null)
        {
            var index = MediaCombo.SelectedIndex >= 0 ? MediaCombo.SelectedIndex : 0;
            ZoomOverlay.Instance?.Show(_mediaPaths, index);
        }
    }
}
