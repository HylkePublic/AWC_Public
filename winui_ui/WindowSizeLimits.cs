using System;
using System.Runtime.InteropServices;
using Microsoft.UI.Xaml;
using WinRT.Interop;

namespace AIWorkflowCenter.WinUI;

internal sealed class WindowSizeLimits : IDisposable
{
    private const uint WmGetMinMaxInfo = 0x0024;
    private static readonly IntPtr SubclassId = new(0xA17);

    private readonly IntPtr _hwnd;
    private readonly int _minimumWidth;
    private readonly int _minimumHeight;
    private readonly SubclassProc _subclassProc;
    private bool _isInstalled;

    public WindowSizeLimits(Window window, int minimumWidth, int minimumHeight)
    {
        _hwnd = WindowNative.GetWindowHandle(window);
        _minimumWidth = minimumWidth;
        _minimumHeight = minimumHeight;
        _subclassProc = WindowSubclassProc;
        _isInstalled = SetWindowSubclass(_hwnd, _subclassProc, SubclassId, IntPtr.Zero);
        if (!_isInstalled)
        {
            throw new InvalidOperationException($"Unable to install window size limits. Win32 error {Marshal.GetLastWin32Error()}.");
        }
    }

    public void Dispose()
    {
        if (_isInstalled)
        {
            RemoveWindowSubclass(_hwnd, _subclassProc, SubclassId);
            _isInstalled = false;
        }

        GC.SuppressFinalize(this);
    }

    private IntPtr WindowSubclassProc(
        IntPtr hwnd,
        uint message,
        IntPtr wParam,
        IntPtr lParam,
        IntPtr subclassId,
        IntPtr referenceData)
    {
        var result = DefSubclassProc(hwnd, message, wParam, lParam);
        if (message != WmGetMinMaxInfo)
        {
            return result;
        }

        var info = Marshal.PtrToStructure<MINMAXINFO>(lParam);
        var dpi = GetDpiForWindow(hwnd);
        if (dpi == 0)
        {
            dpi = 96;
        }

        info.ptMinTrackSize.X = ScaleForDpi(_minimumWidth, dpi);
        info.ptMinTrackSize.Y = ScaleForDpi(_minimumHeight, dpi);
        Marshal.StructureToPtr(info, lParam, false);
        return result;
    }

    private static int ScaleForDpi(int value, uint dpi)
    {
        return (int)Math.Ceiling(value * dpi / 96.0);
    }

    private delegate IntPtr SubclassProc(
        IntPtr hwnd,
        uint message,
        IntPtr wParam,
        IntPtr lParam,
        IntPtr subclassId,
        IntPtr referenceData);

    [StructLayout(LayoutKind.Sequential)]
    private struct POINT
    {
        public int X;
        public int Y;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct MINMAXINFO
    {
        public POINT ptReserved;
        public POINT ptMaxSize;
        public POINT ptMaxPosition;
        public POINT ptMinTrackSize;
        public POINT ptMaxTrackSize;
    }

    [DllImport("comctl32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool SetWindowSubclass(
        IntPtr hwnd,
        SubclassProc subclassProc,
        IntPtr subclassId,
        IntPtr referenceData);

    [DllImport("comctl32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool RemoveWindowSubclass(
        IntPtr hwnd,
        SubclassProc subclassProc,
        IntPtr subclassId);

    [DllImport("comctl32.dll")]
    private static extern IntPtr DefSubclassProc(
        IntPtr hwnd,
        uint message,
        IntPtr wParam,
        IntPtr lParam);

    [DllImport("user32.dll")]
    private static extern uint GetDpiForWindow(IntPtr hwnd);
}
