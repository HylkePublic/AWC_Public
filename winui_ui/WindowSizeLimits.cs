using System;
using System.Runtime.InteropServices;
using Microsoft.UI.Xaml;
using WinRT.Interop;

namespace AIWorkflowCenter.WinUI;

internal sealed class WindowSizeLimits : IDisposable
{
    private const uint WmGetMinMaxInfo = 0x0024;
    private const uint WmWindowPosChanging = 0x0046;
    private const uint WmSizing = 0x0214;
    private const uint SwpNoSize = 0x0001;
    private const int WmszLeft = 1;
    private const int WmszTop = 3;
    private const int WmszTopLeft = 4;
    private const int WmszTopRight = 5;
    private const int WmszBottomLeft = 7;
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
        if (message == WmGetMinMaxInfo)
        {
            var result = DefSubclassProc(hwnd, message, wParam, lParam);
            var info = Marshal.PtrToStructure<MINMAXINFO>(lParam);
            var dpi = GetDpi(hwnd);
            info.ptMinTrackSize.X = ScaleForDpi(_minimumWidth, dpi);
            info.ptMinTrackSize.Y = ScaleForDpi(_minimumHeight, dpi);
            Marshal.StructureToPtr(info, lParam, false);
            return result;
        }

        if (message == WmWindowPosChanging)
        {
            var position = Marshal.PtrToStructure<WINDOWPOS>(lParam);
            if (!IsIconic(hwnd) && (position.Flags & SwpNoSize) == 0)
            {
                var dpi = GetDpi(hwnd);
                position.Cx = Math.Max(position.Cx, ScaleForDpi(_minimumWidth, dpi));
                position.Cy = Math.Max(position.Cy, ScaleForDpi(_minimumHeight, dpi));
                Marshal.StructureToPtr(position, lParam, false);
            }
        }
        else if (message == WmSizing)
        {
            var rect = Marshal.PtrToStructure<RECT>(lParam);
            var dpi = GetDpi(hwnd);
            ClampSizingRect(
                ref rect,
                wParam.ToInt32(),
                ScaleForDpi(_minimumWidth, dpi),
                ScaleForDpi(_minimumHeight, dpi));
            Marshal.StructureToPtr(rect, lParam, false);
        }

        return DefSubclassProc(hwnd, message, wParam, lParam);
    }

    private static void ClampSizingRect(ref RECT rect, int edge, int minimumWidth, int minimumHeight)
    {
        if (rect.Right - rect.Left < minimumWidth)
        {
            if (edge == WmszLeft || edge == WmszTopLeft || edge == WmszBottomLeft)
            {
                rect.Left = rect.Right - minimumWidth;
            }
            else
            {
                rect.Right = rect.Left + minimumWidth;
            }
        }

        if (rect.Bottom - rect.Top < minimumHeight)
        {
            if (edge == WmszTop || edge == WmszTopLeft || edge == WmszTopRight)
            {
                rect.Top = rect.Bottom - minimumHeight;
            }
            else
            {
                rect.Bottom = rect.Top + minimumHeight;
            }
        }
    }

    private static uint GetDpi(IntPtr hwnd)
    {
        var dpi = GetDpiForWindow(hwnd);
        return dpi == 0 ? 96u : dpi;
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

    [StructLayout(LayoutKind.Sequential)]
    private struct RECT
    {
        public int Left;
        public int Top;
        public int Right;
        public int Bottom;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct WINDOWPOS
    {
        public IntPtr Hwnd;
        public int X;
        public int Y;
        public int Cx;
        public int Cy;
        public uint Flags;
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

    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool IsIconic(IntPtr hwnd);
}
