using Microsoft.UI.Xaml;

namespace AIWorkflowCenter.WinUI;

public partial class App : Application
{
    private Window? _window;

    public App()
    {
        InitializeComponent();
        System.AppDomain.CurrentDomain.UnhandledException += (_, e) =>
            ActivityLog.Write($"Unhandled error: {(e.ExceptionObject as System.Exception)?.Message ?? e.ExceptionObject}");
    }

    protected override void OnLaunched(LaunchActivatedEventArgs args)
    {
        _window = new MainWindow();
        _window.Activate();
    }
}
