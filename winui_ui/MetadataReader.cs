using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Text.Json;

namespace AIWorkflowCenter.WinUI;

/// <summary>
/// Native port of the PySide6 Data Viewer metadata reader. Parses PNG text
/// chunks (tEXt/zTXt/iTXt) and summarizes embedded AI generation metadata —
/// Automatic1111 "parameters" text and ComfyUI prompt/workflow JSON — into
/// display lines. Other formats report file info only for now.
/// </summary>
public static class MetadataReader
{
    public static List<string> Summarize(string path)
    {
        var lines = new List<string>();
        var ext = Path.GetExtension(path).ToLowerInvariant();
        lines.Add($"FILE:   {Path.GetFileName(path)}");
        lines.Add($"FORMAT: {ext.TrimStart('.').ToUpperInvariant()}");

        try
        {
            if (ext == ".png")
            {
                var (metadata, dimensions) = ParsePng(path);
                if (dimensions != null)
                {
                    lines.Add($"SIZE:   {dimensions}");
                }

                lines.AddRange(SummarizeMetadata(metadata, dimensions));
            }
            else
            {
                var info = new FileInfo(path);
                lines.Add($"SIZE:   {info.Length} bytes");
                lines.Add("");
                lines.Add("Metadata parsing for this format is not ported to the WinUI build yet.");
                lines.Add("PNG images with embedded generation metadata are fully supported.");
            }
        }
        catch (Exception ex)
        {
            lines.Add("");
            lines.Add($"Could not read metadata: {ex.Message}");
        }

        return lines;
    }

    private static (Dictionary<string, string> Metadata, string? Dimensions) ParsePng(string path)
    {
        var metadata = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        string? dimensions = null;
        var data = File.ReadAllBytes(path);
        var offset = 8; // skip PNG signature

        while (offset + 12 <= data.Length)
        {
            var length = ReadBigEndianInt32(data, offset);
            var chunkType = Encoding.ASCII.GetString(data, offset + 4, 4);
            var chunkEnd = offset + length + 12;
            if (chunkEnd > data.Length)
            {
                throw new InvalidDataException("PNG chunk extends beyond the end of the file.");
            }

            var chunk = new byte[length];
            Array.Copy(data, offset + 8, chunk, 0, length);

            switch (chunkType)
            {
                case "IHDR" when length >= 8:
                    var width = ReadBigEndianInt32(chunk, 0);
                    var height = ReadBigEndianInt32(chunk, 4);
                    dimensions = $"{width} x {height}";
                    break;
                case "tEXt":
                {
                    var (keyword, value) = SplitChunk(chunk);
                    var key = Encoding.Latin1.GetString(keyword);
                    metadata[key] = Encoding.Latin1.GetString(value);
                    break;
                }
                case "zTXt":
                {
                    var (keyword, value) = SplitChunk(chunk);
                    if (value.Length > 0 && value[0] == 0)
                    {
                        var key = Encoding.Latin1.GetString(keyword);
                        metadata[key] = Encoding.UTF8.GetString(Decompress(value.Skip(1).ToArray()));
                    }
                    break;
                }
                case "iTXt":
                {
                    var (keyword, value) = SplitChunk(chunk);
                    if (value.Length >= 2)
                    {
                        var compressed = value[0] == 1;
                        var rest = value.Skip(2).ToArray();
                        var (_, afterLang) = SplitChunk(rest); // language tag
                        var (_, text) = SplitChunk(afterLang); // translated keyword
                        var (_, actualText) = SplitChunk(text);
                        var bytes = compressed ? Decompress(actualText) : actualText;
                        var key = Encoding.Latin1.GetString(keyword);
                        metadata[key] = Encoding.UTF8.GetString(bytes);
                    }
                    break;
                }
            }

            offset = chunkEnd;
            if (chunkType == "IEND")
            {
                break;
            }
        }

        return (metadata, dimensions);
    }

    private static (byte[] Keyword, byte[] Value) SplitChunk(byte[] chunk)
    {
        var index = Array.IndexOf(chunk, (byte)0);
        if (index < 0)
        {
            return (chunk, Array.Empty<byte>());
        }

        var keyword = chunk.Take(index).ToArray();
        var value = chunk.Skip(index + 1).ToArray();
        return (keyword, value);
    }

    private static byte[] Decompress(byte[] data)
    {
        using var input = new MemoryStream(data);
        using var deflate = new DeflateStream(input, CompressionMode.Decompress);
        using var output = new MemoryStream();
        deflate.CopyTo(output);
        return output.ToArray();
    }

    private static int ReadBigEndianInt32(byte[] data, int offset)
    {
        return (data[offset] << 24) | (data[offset + 1] << 16) | (data[offset + 2] << 8) | data[offset + 3];
    }

    private static List<string> SummarizeMetadata(Dictionary<string, string> metadata, string? dimensions)
    {
        var lines = new List<string>();

        // Automatic1111 / Forge style: a single "parameters" text field.
        if (metadata.TryGetValue("parameters", out var parameters) && !string.IsNullOrWhiteSpace(parameters))
        {
            lines.Add("SOURCE: Automatic1111");
            lines.AddRange(SummarizeA1111(parameters, dimensions));
            return lines;
        }

        // ComfyUI style: "prompt" (API JSON) and/or "workflow" JSON text fields.
        if (metadata.TryGetValue("prompt", out var promptJson) && !string.IsNullOrWhiteSpace(promptJson))
        {
            lines.Add("SOURCE: ComfyUI");
            lines.AddRange(SummarizeComfyUi(promptJson, dimensions));
            return lines;
        }

        lines.Add("");
        lines.Add("No AI generation metadata found.");
        var keys = metadata.Keys.Where(k => !string.IsNullOrWhiteSpace(metadata[k])).OrderBy(k => k).ToList();
        if (keys.Count > 0)
        {
            lines.Add($"Raw metadata fields present: {string.Join(", ", keys)}");
        }

        return lines;
    }

    private static List<string> SummarizeA1111(string parameters, string? dimensions)
    {
        var lines = new List<string> { "", "GENERATION SETTINGS" };
        var settingsLine = parameters.Split('\n').LastOrDefault(l => l.Contains("Steps:")) ?? "";
        string? positive = null;
        string? negative = null;

        var negativeIndex = parameters.IndexOf("Negative prompt:", StringComparison.Ordinal);
        var stepsIndex = parameters.IndexOf("Steps:", StringComparison.Ordinal);
        if (stepsIndex > 0)
        {
            positive = parameters.Substring(0, negativeIndex > 0 ? negativeIndex : stepsIndex).Trim();
            if (negativeIndex > 0)
            {
                negative = parameters.Substring(negativeIndex + "Negative prompt:".Length, stepsIndex - negativeIndex - "Negative prompt:".Length).Trim();
            }
        }

        string? GetField(string name)
        {
            var match = System.Text.RegularExpressions.Regex.Match(settingsLine, $@"{name}:\s*([^,]+)");
            return match.Success ? match.Groups[1].Value.Trim() : null;
        }

        lines.Add($"  {"Model",-8}: {GetField("Model") ?? "Not found"}");
        lines.Add($"  {"Steps",-8}: {GetField("Steps") ?? "Not found"}");
        lines.Add($"  {"Seed",-8}: {GetField("Seed") ?? "Not found"}");
        lines.Add($"  {"CFG",-8}: {GetField("CFG scale") ?? "Not found"}");
        lines.Add($"  {"Size",-8}: {GetField("Size") ?? dimensions ?? "Not found"}");
        lines.Add($"  {"Sampler",-8}: {GetField("Sampler") ?? "Not found"}");
        lines.Add("");
        lines.Add("POSITIVE PROMPT");
        lines.AddRange(WrapPrompt(positive));
        lines.Add("");
        lines.Add("NEGATIVE PROMPT");
        lines.AddRange(WrapPrompt(negative));
        lines.Add("");
        return lines;
    }

    private static List<string> SummarizeComfyUi(string promptJson, string? dimensions)
    {
        var lines = new List<string>();
        using var doc = JsonDocument.Parse(promptJson);
        var root = doc.RootElement;

        string? model = null, sampler = null, seed = null, steps = null, cfg = null, size = null;
        string? positive = null, negative = null;
        var loras = new List<string>();
        var classCounts = new Dictionary<string, int>();

        foreach (var node in root.EnumerateObject())
        {
            var classType = node.Value.TryGetProperty("class_type", out var ct) ? ct.GetString() ?? "" : "";
            classCounts[classType] = classCounts.GetValueOrDefault(classType) + 1;
            if (!node.Value.TryGetProperty("inputs", out var inputs))
            {
                continue;
            }

            switch (classType)
            {
                case "CheckpointLoaderSimple":
                    model = GetString(inputs, "ckpt_name");
                    break;
                case "KSampler":
                case "KSamplerAdvanced":
                    seed = GetString(inputs, "seed") ?? GetString(inputs, "noise_seed");
                    steps = GetString(inputs, "steps");
                    cfg = GetString(inputs, "cfg");
                    sampler = GetString(inputs, "sampler_name");
                    positive = ResolveTextLink(root, inputs, "positive") ?? positive;
                    negative = ResolveTextLink(root, inputs, "negative") ?? negative;
                    break;
                case "EmptyLatentImage":
                    var w = GetString(inputs, "width");
                    var h = GetString(inputs, "height");
                    if (w != null && h != null) size = $"{w} x {h}";
                    break;
                case "LoraLoader":
                    var name = GetString(inputs, "lora_name");
                    if (name != null)
                    {
                        var sm = GetString(inputs, "strength_model");
                        var sc = GetString(inputs, "strength_clip");
                        loras.Add($"{name} (model {sm ?? "?"}, clip {sc ?? "?"})");
                    }
                    break;
            }
        }

        lines.Add("");
        lines.Add("GENERATION SETTINGS");
        lines.Add($"  {"Model",-8}: {model ?? "Not found"}");
        lines.Add($"  {"Steps",-8}: {steps ?? "Not found"}");
        lines.Add($"  {"Seed",-8}: {seed ?? "Not found"}");
        lines.Add($"  {"CFG",-8}: {cfg ?? "Not found"}");
        lines.Add($"  {"Size",-8}: {size ?? dimensions ?? "Not found"}");
        lines.Add($"  {"Sampler",-8}: {sampler ?? "Not found"}");
        lines.Add("");
        lines.Add("LORAS USED");
        if (loras.Count > 0)
        {
            foreach (var lora in loras)
            {
                lines.Add($"  - {lora}");
            }
        }
        else
        {
            lines.Add("  None found");
        }

        lines.Add("");
        lines.Add("POSITIVE PROMPT");
        lines.AddRange(WrapPrompt(positive));
        lines.Add("");
        lines.Add("NEGATIVE PROMPT");
        lines.AddRange(WrapPrompt(negative));
        lines.Add("");

        var topClasses = classCounts.OrderByDescending(kv => kv.Value).Take(5)
            .Select(kv => $"{kv.Key} ×{kv.Value}");
        lines.Add($"WORKFLOW: {classCounts.Values.Sum()} nodes ({string.Join(", ", topClasses)})");
        return lines;
    }

    /// <summary>Follows a [nodeId, outputIndex] link to a CLIPTextEncode text input.</summary>
    private static string? ResolveTextLink(JsonElement root, JsonElement inputs, string inputName)
    {
        if (!inputs.TryGetProperty(inputName, out var link) || link.GetArrayLength() < 1)
        {
            return null;
        }

        var nodeId = link[0].ToString();
        if (!root.TryGetProperty(nodeId, out var node) ||
            !node.TryGetProperty("inputs", out var nodeInputs) ||
            !nodeInputs.TryGetProperty("text", out var text))
        {
            return null;
        }

        return text.GetString();
    }

    private static string? GetString(JsonElement inputs, string name)
    {
        if (!inputs.TryGetProperty(name, out var value))
        {
            return null;
        }

        return value.ValueKind switch
        {
            JsonValueKind.String => value.GetString(),
            JsonValueKind.Number => value.GetRawText(),
            _ => null
        };
    }

    private static IEnumerable<string> WrapPrompt(string? text)
    {
        if (string.IsNullOrWhiteSpace(text))
        {
            return new[] { "  Not found" };
        }

        return text.Split('\n').Select(line => "  " + line);
    }
}
