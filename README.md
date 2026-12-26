# AI Workflow Center

A local Windows control center for a self-hosted AI stack: one app to launch, stop, restart and monitor your AI services, plus built-in tools for working with AI-generated media. Everything runs on your own machine — services are only ever contacted on localhost.

Built with WinUI 3 (Windows App SDK) and .NET 10. Currently in beta (v0.10.x).

## Managed services

The app controls four services through their own start scripts (.bat files):

| Service | Purpose |
| --- | --- |
| llama.cpp server | Local LLM inference (OpenAI-compatible API) |
| OpenWebUI | Chat frontend for the LLM |
| ComfyUI | Image generation |
| Chatterbox | Text-to-speech and voice cloning server |

Per service: start/stop/restart from the Dashboard or Services page, live status with boot-readiness detection, CPU/RAM/GPU telemetry gauges and graphs, live log tails with color-coded messages (neutral/error/warning/success), an in-app command bar, and error notifications that only fire after boot completes.

## Built-in tools

- **Data Viewer** — read AI generation metadata (prompts, seeds, checkpoint, LoRAs, full ComfyUI workflow chains) from PNG/JPEG images, with a recent-images history and an in-window zoom overlay.
- **Image Extractor** — batch-convert EXR renders to 16-bit PNGs, with live progress and thumbnails appearing as each file finishes.
- **Diagnostics** — local system and setup checks with a redacted report export.
- **Voice Cloning** — clone a voice from a reference clip through the Chatterbox server, with mood (exaggeration) and style (cfg weight) sliders, optional test line with playback.
- **Voice Isolator** — clean noisy voice recordings with an ffmpeg filter chain (high-pass, denoise, compression).

## Other features

- Dashboard with an app activity feed, notification center and sliding notice banners (error / info / success).
- GPU clock lock: pin an NVIDIA GPU to its maximum graphics/memory clocks while any service runs, reverting when the last one stops (one-time admin scheduled task; the app itself never runs elevated).
- Llama memory mode: keep MoE expert weights in system RAM via llama.cpp's official `LLAMA_ARG_CPU_MOE` environment variable to free VRAM for image generation.
- Four glass themes, persistent window position, and a first-time setup wizard that auto-detects service install paths (skippable — paths can be set later in Settings).

## Project layout

```
winui_ui/            The WinUI 3 app (source, XAML, handoff notes)
tools/               Helper scripts (EXR extraction, GPU clock lock task)
Config/              Default configuration (user config lives here at runtime)
Launch AI Workflow Center.bat   Build-and-launch helper for development
```

## Running

**Prebuilt:** use a self-contained publish (Windows 10/11 x64, no .NET install needed) — extract and run `AIWorkflowCenter.WinUI.exe`. On first launch the setup wizard asks for your service .bat paths; press Continue to skip and fill them in later under Settings.

**From source:** install the .NET 10 SDK, then:

```bash
dotnet build winui_ui/AIWorkflowCenter.WinUI.csproj -p:Configuration=Debug -p:Platform=x64
winapp run ./winui_ui/AIWorkflowCenter.WinUI.csproj --arch x64 --devtools off
```

**Self-contained publish:**

```bash
dotnet publish winui_ui/AIWorkflowCenter.WinUI.csproj -c Release -r win-x64 --self-contained true -p:WindowsAppSDKSelfContained=true -o out
```

Known packaging quirk: `dotnet publish` does not copy the app's own `AIWorkflowCenter.WinUI.pri` resource file — copy it from `winui_ui/bin/x64/Release/<tfm>/win-x64/` into the publish output, otherwise the exe crashes at startup.

## Versioning

`v<release>.<largeFeature>.<smallerChanges><bugfixLetter>` — release `0` means beta; the trailing letter increments with each bug-fix build. The full changelog ships inside the app (Settings → Changelog) and in `winui_ui/AppVersion.cs`.
