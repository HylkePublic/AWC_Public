"""tools_backend.py — backend for the Tools panel: a media metadata reader
(ported from the user's png_meta_extractor.py: PNG/JPEG/WebP/GIF/MP4/MOV
parsers + ComfyUI graph and Automatic1111 parameter extraction) and the
EXR -> PNG extraction helpers (OpenEXR + numpy conversion with a built-in
16-bit PNG writer, into IMG_outputs/<n>). Pure logic, no Tk."""

import base64
import json
import math
import os
import re
import struct
import zlib
import queue
import random
import faulthandler
import subprocess
import sys
import threading
import traceback
import time
import shutil
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import messagebox
except Exception:
    tk = None
    messagebox = None

from launcher_config import *  # constants, crash logger, shared helpers

# ----- Tools backend: media metadata reader (ported from the user's
# png_meta_extractor.py: PNG/JPEG/WebP/GIF/MP4/MOV metadata parsers plus the
# ComfyUI graph and Automatic1111 parameter extractors) -----

LORA_TAG = re.compile(r"<(?:lora|lyco):([^:>]+):([^>]+)>", re.IGNORECASE)

EXIF_TYPE_SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 13: 4}

JPEG_SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}

MP4_CONTAINERS = {b"moov", b"udta", b"trak", b"mdia", b"minf", b"stbl", b"edts", b"dinf", b"mvex", b"moof", b"traf", b"mfra"}



def decode_text(value):
    value = value.rstrip(b"\x00")
    if not value:
        return ""
    encodings = []
    if value.startswith((b"\xff\xfe", b"\xfe\xff")):
        encodings.append("utf-16")
    else:
        even_nulls = value[0::2].count(0)
        odd_nulls = value[1::2].count(0)
        if len(value) >= 4 and odd_nulls > len(value) // 4:
            encodings.append("utf-16-le")
        elif len(value) >= 4 and even_nulls > len(value) // 4:
            encodings.append("utf-16-be")
        encodings.append("utf-8-sig")
    encodings.append("latin-1")
    for encoding in encodings:
        try:
            return value.decode(encoding).rstrip("\x00")
        except UnicodeError:
            pass
    return value.decode("utf-8", errors="replace").rstrip("\x00")



def graph_from_text(text):
    if not text.lstrip().startswith("{"):
        return None
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None
    if isinstance(data, dict):
        nested = data.get("prompt")
        if isinstance(nested, str):
            try:
                data = json.loads(nested)
            except json.JSONDecodeError:
                pass
        elif isinstance(nested, dict):
            data = nested
    if isinstance(data, dict) and any(
        isinstance(node, dict) and ("class_type" in node or "inputs" in node)
        for node in data.values()
    ):
        return data
    return None



def looks_like_a1111(text):
    return bool(
        re.search(r"^\s*Steps:\s*", text, re.IGNORECASE | re.MULTILINE)
        or re.search(r"^\s*Negative prompt:", text, re.IGNORECASE | re.MULTILINE)
        or re.search(r"(?:^|,\s*)CFG scale:", text, re.IGNORECASE)
    )



def add_text_metadata(metadata, text):
    if not isinstance(text, str):
        return
    text = text.replace("\x00", "").strip()
    if not text:
        return
    graph = graph_from_text(text)
    if graph is not None:
        metadata["prompt"] = json.dumps(graph)
        return
    if text.lstrip().startswith("{"):
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict):
            for key in ("parameters", "description", "comment", "prompt"):
                value = data.get(key)
                if isinstance(value, str) and value != text:
                    add_text_metadata(metadata, value)
                    return
    if looks_like_a1111(text):
        metadata["parameters"] = text
    else:
        metadata.setdefault("comment", text)



def parse_xmp(metadata, data):
    text = decode_text(data)
    match = re.search(r"<x:xmpmeta\b.*?</x:xmpmeta>", text, re.DOTALL)
    if match is None:
        match = re.search(r"<rdf:RDF\b.*?</rdf:RDF>", text, re.DOTALL)
    if match is not None:
        text = match.group(0)
    else:
        start = text.find("<")
        if start < 0:
            return
        text = text[start:]
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return
    for element in root.iter():
        if element.text:
            add_text_metadata(metadata, element.text)
        for value in element.attrib.values():
            add_text_metadata(metadata, value)



def split_chunk(data):
    parts = data.split(b"\x00", 1)
    if len(parts) != 2:
        raise ValueError("Invalid metadata text chunk.")
    return parts[0], parts[1]



def read_ifd(tiff, offset, order):
    if offset < 0 or offset + 2 > len(tiff):
        return {}
    count = int.from_bytes(tiff[offset:offset + 2], order)
    if offset + 2 + count * 12 > len(tiff):
        return {}
    entries = {}
    for index in range(count):
        position = offset + 2 + index * 12
        tag = int.from_bytes(tiff[position:position + 2], order)
        kind = int.from_bytes(tiff[position + 2:position + 4], order)
        value_count = int.from_bytes(tiff[position + 4:position + 8], order)
        value_field = tiff[position + 8:position + 12]
        size = EXIF_TYPE_SIZES.get(kind, 1) * value_count
        if size <= 4:
            raw = value_field[:size]
        else:
            value_offset = int.from_bytes(value_field, order)
            if value_offset + size > len(tiff):
                raw = b""
            else:
                raw = tiff[value_offset:value_offset + size]
        entries[tag] = (kind, value_count, raw)
    return entries



def tiff_integer(entry, order):
    if entry is None:
        return None
    kind, _, raw = entry
    if kind not in (3, 4):
        return None
    size = EXIF_TYPE_SIZES[kind]
    if len(raw) < size:
        return None
    return int.from_bytes(raw[:size], order)



def decode_exif_comment(raw):
    for prefix in (b"ASCII\x00\x00\x00", b"UNICODE\x00", b"JIS\x00\x00\x00\x00\x00", b"\x00" * 8):
        if raw.startswith(prefix):
            raw = raw[len(prefix):]
            break
    return decode_text(raw)



def parse_tiff_metadata(data, metadata):
    if data.startswith(b"Exif\x00\x00"):
        data = data[6:]
    if len(data) < 8:
        return None
    if data[:2] == b"II":
        order = "little"
    elif data[:2] == b"MM":
        order = "big"
    else:
        return None
    if int.from_bytes(data[2:4], order) != 42:
        return None
    ifd0_offset = int.from_bytes(data[4:8], order)
    ifd0 = read_ifd(data, ifd0_offset, order)
    exif_ifd = {}
    exif_offset = tiff_integer(ifd0.get(0x8769), order)
    if exif_offset is not None:
        exif_ifd = read_ifd(data, exif_offset, order)
    for entries in (ifd0, exif_ifd):
        for tag in (0x010E, 0x9286, 0x9C9C):
            entry = entries.get(tag)
            if entry is None:
                continue
            raw = entry[2]
            if tag == 0x9C9C:
                text = raw.decode("utf-16le", errors="ignore")
            elif tag == 0x9286:
                text = decode_exif_comment(raw)
            else:
                text = decode_text(raw)
            add_text_metadata(metadata, text)
        xmp_entry = entries.get(0x02BC)
        if xmp_entry is not None:
            parse_xmp(metadata, xmp_entry[2])
    width = tiff_integer(exif_ifd.get(0xA002), order) or tiff_integer(ifd0.get(0x0100), order)
    height = tiff_integer(exif_ifd.get(0xA003), order) or tiff_integer(ifd0.get(0x0101), order)
    if width and height:
        return f"{width} x {height}"
    return None



def parse_png(data, metadata):
    dimensions = None
    offset = 8
    while offset + 12 <= len(data):
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        chunk_type = data[offset + 4:offset + 8]
        chunk_end = offset + length + 12
        if chunk_end > len(data):
            raise ValueError("PNG chunk extends beyond the end of the file.")
        chunk = data[offset + 8:offset + 8 + length]
        if chunk_type == b"IHDR" and length >= 8:
            width, height = struct.unpack(">II", chunk[:8])
            dimensions = f"{width} x {height}"
        elif chunk_type == b"tEXt":
            keyword, value = split_chunk(chunk)
            key = keyword.decode("latin-1")
            if "xmp" in key.lower():
                parse_xmp(metadata, value)
            else:
                metadata[key] = decode_text(value)
        elif chunk_type == b"zTXt":
            keyword, value = split_chunk(chunk)
            if value and value[0] == 0:
                key = keyword.decode("latin-1")
                text = zlib.decompress(value[1:])
                if "xmp" in key.lower():
                    parse_xmp(metadata, text)
                else:
                    metadata[key] = decode_text(text)
        elif chunk_type == b"iTXt":
            keyword, value = split_chunk(chunk)
            if len(value) >= 2:
                compressed = value[0] == 1
                value = value[2:]
                _, value = split_chunk(value)
                _, text = split_chunk(value)
                if compressed:
                    text = zlib.decompress(text)
                key = keyword.decode("latin-1")
                if "xmp" in key.lower():
                    parse_xmp(metadata, text)
                else:
                    metadata[key] = decode_text(text)
        elif chunk_type == b"eXIf":
            exif_dimensions = parse_tiff_metadata(chunk, metadata)
            if dimensions is None:
                dimensions = exif_dimensions
        offset = chunk_end
        if chunk_type == b"IEND":
            break
    return dimensions



def parse_jpeg(data, metadata):
    dimensions = None
    offset = 2
    while offset + 1 < len(data):
        if data[offset] != 0xFF:
            offset += 1
            continue
        while offset < len(data) and data[offset] == 0xFF:
            offset += 1
        if offset >= len(data):
            break
        marker = data[offset]
        offset += 1
        if marker == 0xD9 or marker == 0xDA:
            break
        if marker == 0x01 or 0xD0 <= marker <= 0xD8:
            continue
        if offset + 2 > len(data):
            break
        length = int.from_bytes(data[offset:offset + 2], "big")
        if length < 2 or offset + length > len(data):
            break
        payload = data[offset + 2:offset + length]
        offset += length
        if marker == 0xE1:
            if payload.startswith(b"Exif\x00\x00"):
                exif_dimensions = parse_tiff_metadata(payload, metadata)
                if dimensions is None:
                    dimensions = exif_dimensions
            elif payload.startswith(b"http://ns.adobe.com/xap/1.0/\x00"):
                parse_xmp(metadata, payload.split(b"\x00", 1)[1])
            elif b"<x:xmpmeta" in payload or b"<rdf:RDF" in payload:
                parse_xmp(metadata, payload)
        elif marker == 0xFE:
            add_text_metadata(metadata, decode_text(payload))
        elif marker in JPEG_SOF_MARKERS and len(payload) >= 5:
            height = int.from_bytes(payload[1:3], "big")
            width = int.from_bytes(payload[3:5], "big")
            dimensions = f"{width} x {height}"
    return dimensions



def parse_webp(data, metadata):
    dimensions = None
    offset = 12
    while offset + 8 <= len(data):
        chunk_type = data[offset:offset + 4]
        size = int.from_bytes(data[offset + 4:offset + 8], "little")
        chunk_end = offset + 8 + size
        if chunk_end > len(data):
            break
        payload = data[offset + 8:chunk_end]
        offset = chunk_end + (size & 1)
        if chunk_type == b"VP8X" and len(payload) >= 10:
            width = 1 + int.from_bytes(payload[4:7], "little")
            height = 1 + int.from_bytes(payload[7:10], "little")
            dimensions = f"{width} x {height}"
        elif chunk_type == b"VP8 " and len(payload) >= 10 and payload[3:6] == b"\x9d\x01\x2a":
            width = int.from_bytes(payload[6:8], "little") & 0x3FFF
            height = int.from_bytes(payload[8:10], "little") & 0x3FFF
            dimensions = f"{width} x {height}"
        elif chunk_type == b"VP8L" and len(payload) >= 5 and payload[0] == 0x2F:
            bits = int.from_bytes(payload[1:5], "little")
            width = (bits & 0x3FFF) + 1
            height = ((bits >> 14) & 0x3FFF) + 1
            dimensions = f"{width} x {height}"
        elif chunk_type == b"EXIF":
            exif_dimensions = parse_tiff_metadata(payload, metadata)
            if dimensions is None:
                dimensions = exif_dimensions
        elif chunk_type == b"XMP ":
            parse_xmp(metadata, payload)
        elif chunk_type in (b"tEXt", b"COMT"):
            add_text_metadata(metadata, decode_text(payload))
    return dimensions



def read_gif_subblocks(data, offset):
    blocks = []
    while offset < len(data):
        size = data[offset]
        offset += 1
        if size == 0:
            break
        end = offset + size
        if end > len(data):
            offset = end
            break
        blocks.append(data[offset:end])
        offset = end
    return blocks, offset



def parse_gif(data, metadata):
    if len(data) < 13:
        return None
    width = int.from_bytes(data[6:8], "little")
    height = int.from_bytes(data[8:10], "little")
    dimensions = f"{width} x {height}"
    packed = data[10]
    offset = 13
    if packed & 0x80:
        offset += 3 * (1 << ((packed & 7) + 1))
    while offset < len(data):
        marker = data[offset]
        if marker == 0x3B:
            break
        if marker == 0x2C:
            if offset + 10 > len(data):
                break
            packed = data[offset + 9]
            offset += 10
            if packed & 0x80:
                offset += 3 * (1 << ((packed & 7) + 1))
            offset += 1
            _, offset = read_gif_subblocks(data, offset)
            continue
        if marker == 0x21:
            if offset + 2 > len(data):
                break
            label = data[offset + 1]
            blocks, offset = read_gif_subblocks(data, offset + 2)
            if label == 0xFE:
                add_text_metadata(metadata, decode_text(b"".join(blocks)))
            elif label == 0xFF and blocks:
                identifier = blocks[0][:11]
                content = b"".join(blocks[1:]) if len(blocks) > 1 else blocks[0][11:]
                if b"XMP" in identifier.upper() or b"<x:xmpmeta" in content or b"<?xpacket" in content:
                    parse_xmp(metadata, content)
                else:
                    text = decode_text(content)
                    if graph_from_text(text) is not None or looks_like_a1111(text):
                        add_text_metadata(metadata, text)
            continue
        offset += 1
    return dimensions



def iter_mp4_boxes(data, start, end):
    offset = start
    while offset + 8 <= end:
        size = int.from_bytes(data[offset:offset + 4], "big")
        box_type = data[offset + 4:offset + 8]
        header_size = 8
        if size == 1:
            if offset + 16 > end:
                break
            size = int.from_bytes(data[offset + 8:offset + 16], "big")
            header_size = 16
        elif size == 0:
            size = end - offset
        if size < header_size or offset + size > end:
            break
        yield box_type, offset + header_size, offset + size
        offset += size



def parse_mp4_ilst(data, start, end, metadata):
    for _, item_start, item_end in iter_mp4_boxes(data, start, end):
        for child_type, child_start, child_end in iter_mp4_boxes(data, item_start, item_end):
            if child_type != b"data":
                continue
            payload = data[child_start:child_end]
            if len(payload) >= 8:
                add_text_metadata(metadata, decode_text(payload[8:]))



def parse_tkhd(payload):
    if not payload:
        return None
    offset = 76 if payload[0] == 0 else 88
    if len(payload) < offset + 8:
        return None
    width = int.from_bytes(payload[offset:offset + 4], "big") / 65536
    height = int.from_bytes(payload[offset + 4:offset + 8], "big") / 65536
    if width <= 0 or height <= 0:
        return None
    return f"{round(width)} x {round(height)}"



def parse_mp4(data, metadata):
    dimensions = None

    def walk(start, end):
        nonlocal dimensions
        for box_type, payload_start, payload_end in iter_mp4_boxes(data, start, end):
            if box_type in MP4_CONTAINERS:
                walk(payload_start, payload_end)
            elif box_type == b"meta":
                walk(payload_start + 4, payload_end)
            elif box_type == b"ilst":
                parse_mp4_ilst(data, payload_start, payload_end, metadata)
            elif box_type == b"tkhd" and dimensions is None:
                dimensions = parse_tkhd(data[payload_start:payload_end])
            elif box_type == b"uuid":
                parse_xmp(metadata, data[payload_start + 16:payload_end])

    walk(0, len(data))
    for marker in (b"<x:xmpmeta", b"<?xpacket", b"<rdf:RDF"):
        position = data.find(marker)
        if position >= 0:
            parse_xmp(metadata, data[position:])
            break
    return dimensions



def read_media_metadata(path):
    data = path.read_bytes()
    metadata = {}
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        media_type = "PNG"
        dimensions = parse_png(data, metadata)
    elif data.startswith(b"\xff\xd8"):
        media_type = "JPEG"
        dimensions = parse_jpeg(data, metadata)
    elif len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        media_type = "WebP"
        dimensions = parse_webp(data, metadata)
    elif data.startswith((b"GIF87a", b"GIF89a")):
        media_type = "GIF"
        dimensions = parse_gif(data, metadata)
    elif len(data) >= 12 and data[4:8] in (b"ftyp", b"moov", b"wide", b"mdat"):
        media_type = "MP4/MOV"
        dimensions = parse_mp4(data, metadata)
    else:
        raise ValueError("Unsupported file format; use PNG, JPEG, WebP, GIF, MP4 or MOV.")
    return metadata, dimensions, media_type



def is_link(value):
    return (
        isinstance(value, list)
        and len(value) >= 2
        and isinstance(value[0], (str, int))
        and isinstance(value[1], int)
    )



def literal(inputs, key):
    value = inputs.get(key)
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        return value
    return None



def first_literal(inputs, keys):
    for key in keys:
        value = literal(inputs, key)
        if value is not None:
            return value
    return None



def walk_graph(graph, value, visited=None):
    if visited is None:
        visited = set()
    if not is_link(value):
        return
    node_id = str(value[0])
    if node_id in visited:
        return
    visited.add(node_id)
    node = graph.get(node_id)
    if not isinstance(node, dict):
        return
    yield node
    inputs = node.get("inputs", {})
    if isinstance(inputs, dict):
        for child in inputs.values():
            yield from walk_graph(graph, child, visited)



def collect_text(graph, value):
    if isinstance(value, str):
        return value
    texts = []
    for node in walk_graph(graph, value):
        inputs = node.get("inputs", {})
        if isinstance(inputs, dict):
            text = literal(inputs, "text")
            if isinstance(text, str) and text:
                texts.append(text)
    return "\n".join(dict.fromkeys(texts))



def extract_model(graph, value):
    models = []
    loras = []
    seen_loras = set()
    for node in walk_graph(graph, value):
        inputs = node.get("inputs", {})
        if not isinstance(inputs, dict):
            continue
        class_type = str(node.get("class_type", ""))
        for key in ("ckpt_name", "unet_name"):
            name = literal(inputs, key)
            if name:
                models.append(str(name))
        if "loader" in class_type.lower():
            name = literal(inputs, "model_name")
            if name:
                models.append(str(name))
        lora_name = literal(inputs, "lora_name")
        if lora_name:
            lora = {"name": str(lora_name)}
            model_strength = literal(inputs, "strength_model")
            clip_strength = literal(inputs, "strength_clip")
            if model_strength is not None:
                lora["model"] = model_strength
            if clip_strength is not None:
                lora["clip"] = clip_strength
            marker = json.dumps(lora, sort_keys=True)
            if marker not in seen_loras:
                seen_loras.add(marker)
                loras.append(lora)
    return list(dict.fromkeys(models)), loras



def format_number(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)



def extract_dimensions(graph, value):
    for node in walk_graph(graph, value):
        inputs = node.get("inputs", {})
        if not isinstance(inputs, dict):
            continue
        width = literal(inputs, "width")
        height = literal(inputs, "height")
        if width is not None and height is not None:
            return f"{format_number(width)} x {format_number(height)}"
    return None



def find_sampler(graph):
    nodes = [node for node in graph.values() if isinstance(node, dict)]
    for node in nodes:
        if node.get("class_type") in ("KSampler", "KSamplerAdvanced"):
            return node
    for node in nodes:
        inputs = node.get("inputs", {})
        if not isinstance(inputs, dict):
            continue
        if "positive" in inputs and "negative" in inputs and any(
            key in inputs for key in ("steps", "cfg", "seed", "noise_seed")
        ):
            return node
    return None



def extract_comfyui(graph, image_dimensions):
    sampler = find_sampler(graph)
    if sampler is None:
        raise ValueError("No compatible ComfyUI sampler node found.")
    inputs = sampler.get("inputs", {})
    if not isinstance(inputs, dict):
        raise ValueError("ComfyUI sampler has no valid inputs.")
    models, loras = extract_model(graph, inputs.get("model"))
    dimensions = extract_dimensions(graph, inputs.get("latent_image"))
    if dimensions is None:
        dimensions = image_dimensions
    return {
        "source": "ComfyUI prompt graph",
        "positive": collect_text(graph, inputs.get("positive")),
        "negative": collect_text(graph, inputs.get("negative")),
        "steps": literal(inputs, "steps"),
        "seed": first_literal(inputs, ("seed", "noise_seed")),
        "model": ", ".join(models) if models else None,
        "loras": loras,
        "cfg": first_literal(inputs, ("cfg", "cfg_scale")),
        "dimensions": dimensions,
    }



def find_setting(text, label):
    match = re.search(
        rf"(?:^|,\s*){re.escape(label)}:\s*([^,\n]+)",
        text,
        re.IGNORECASE,
    )
    if not match:
        return None
    return match.group(1).strip().strip('"')



def extract_lora_tags(text):
    loras = []
    for match in LORA_TAG.finditer(text):
        strengths = match.group(2).split(":")
        lora = {"name": match.group(1).strip()}
        if strengths and strengths[0].strip():
            lora["model"] = strengths[0].strip()
        if len(strengths) > 1 and strengths[1].strip():
            lora["clip"] = strengths[1].strip()
        loras.append(lora)
    return loras



def clean_prompt(text):
    cleaned = LORA_TAG.sub("", text)
    cleaned = re.sub(r"[ \t]+([,.;:!?])", r"\1", cleaned)
    return "\n".join(line.strip() for line in cleaned.splitlines()).strip()



def extract_a1111(text, image_dimensions):
    negative_match = re.search(r"^\s*Negative prompt:\s*", text, re.IGNORECASE | re.MULTILINE)
    steps_match = re.search(r"^\s*Steps:\s*", text, re.IGNORECASE | re.MULTILINE)
    settings_start = steps_match.start() if steps_match else len(text)
    if negative_match:
        positive_raw = text[:negative_match.start()]
        negative_end = settings_start if settings_start > negative_match.end() else len(text)
        negative_raw = text[negative_match.end():negative_end]
    else:
        positive_raw = text[:settings_start]
        negative_raw = ""
    settings = text[steps_match.start():] if steps_match else ""
    dimensions = find_setting(settings, "Size")
    if dimensions:
        dimensions = re.sub(r"\s*x\s*", " x ", dimensions, flags=re.IGNORECASE)
    else:
        dimensions = image_dimensions
    return {
        "source": "Automatic1111 parameters",
        "positive": clean_prompt(positive_raw),
        "negative": clean_prompt(negative_raw),
        "steps": find_setting(settings, "Steps"),
        "seed": find_setting(settings, "Seed"),
        "model": find_setting(settings, "Model"),
        "loras": extract_lora_tags(positive_raw + "\n" + negative_raw),
        "cfg": find_setting(settings, "CFG scale"),
        "dimensions": dimensions,
    }



def extract_metadata(metadata, image_dimensions, media_type):
    errors = []
    for value in metadata.values():
        if not isinstance(value, str) or not value.strip():
            continue
        text = value.strip()
        graph = graph_from_text(text)
        if graph is not None:
            try:
                return extract_comfyui(graph, image_dimensions)
            except ValueError as exc:
                errors.append(str(exc))
        if looks_like_a1111(text):
            return extract_a1111(text, image_dimensions)
    if media_type == "MP4/MOV":
        message = "No embedded prompt metadata found. MP4/MOV has no standard ComfyUI/A1111 field; the export node must write prompts to comment, description or XMP metadata."
    elif media_type == "GIF":
        message = "No supported prompt metadata found. GIF has no standard generation-metadata field; only embedded comment or XMP metadata can be read."
    else:
        message = "No supported ComfyUI or Automatic1111 metadata found in this file."
    if errors:
        message += f" Last parser error: {errors[-1]}"
    raise ValueError(message)



# ----- EXR -> PNG extraction helpers (Image Extractor tool) -----

def list_exr_files(folder):
    """All .exr files (any letter case) directly inside folder, sorted by name."""
    folder = Path(folder)
    try:
        return sorted(
            (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".exr"),
            key=lambda p: p.name.lower(),
        )
    except Exception:
        return []



def next_batch_dir(root):
    """IMG_outputs\\# — # is one higher than the highest existing batch number
    (1 when the user has never extracted before). Creates and returns the dir."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    highest = 0
    for child in root.iterdir():
        if child.is_dir() and child.name.isdigit():
            highest = max(highest, int(child.name))
    batch = root / str(highest + 1)
    batch.mkdir(parents=True, exist_ok=True)
    return batch



def _log_exr_error(src, message, exc_info=False):
    """Write EXR extraction errors to the crash log for debugging."""
    try:
        CRASH_LOG_DIR.mkdir(parents=True, exist_ok=True)
        with (CRASH_LOG_DIR / "crash.log").open("a", encoding="utf-8") as f:
            f.write(f"--- EXR extraction error: {src} ---\n")
            f.write(f"{message}\n")
            if exc_info:
                import traceback
                f.write(traceback.format_exc())
            f.write("\n")
    except Exception:
        pass



def _build_srgb_lut():
    """Precompute a 4096-entry linear->sRGB lookup table (float32).
    Built once at module load; used by extract_exr_file instead of the slow
    per-pixel np.power call."""
    import numpy as np
    x = np.linspace(0.0, 1.0, 4096, dtype=np.float32)
    return np.where(
        x <= 0.0031308,
        x * 12.92,
        1.055 * np.power(x, 1.0 / 2.4) - 0.055,
    ).astype(np.float32)


_SRGB_LUT = _build_srgb_lut()


def _write_png_16bit(path, pixels):
    """Write a 16-bit RGB or RGBA PNG manually using struct + zlib.
    Pillow/imageio don't support 16-bit RGBA, so we write the PNG directly.
    pixels: numpy uint16 array of shape (height, width, 3) or (height, width, 4).
    PNG stores 16-bit samples in big-endian byte order."""
    import struct
    import zlib

    h, w, channels = pixels.shape
    color_type = 6 if channels == 4 else 2  # 6=RGBA, 2=RGB

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return c

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, color_type, 0, 0, 0))

    # Raw scanlines: filter byte 0 + big-endian uint16 pixel data per row.
    # Fully vectorized with numpy — no Python-level row loop (which held the
    # GIL for seconds on large images and starved the UI thread).
    import numpy as np
    be = pixels.astype(">u2")  # one big-endian conversion for the whole array
    row_bytes = w * channels * 2
    buf = np.zeros((h, 1 + row_bytes), dtype=np.uint8)  # filter byte = 0
    buf[:, 1:] = np.frombuffer(be.tobytes(), dtype=np.uint8).reshape(h, row_bytes)
    raw = buf.tobytes()

    idat = chunk(b"IDAT", zlib.compress(raw, 6))
    iend = chunk(b"IEND", b"")

    with open(path, "wb") as f:
        f.write(sig + ihdr + idat + iend)



def extract_exr_file(src, dst):
    """Convert one .exr to a 16-bit sRGB PNG using OpenEXR + numpy.
    Handles RGB and RGBA (straight alpha) channel layouts — CorridorKey
    exports Straight FG with an alpha channel. Applies linear->sRGB transform
    to color channels only; alpha is scaled linearly. PNG is written manually
    (16-bit RGBA not supported by Pillow). Returns (True, "") on success,
    (False, error_message) on failure. Errors and channel diagnostics are
    logged to Logs/Crash_logs/crash.log.
    Requires: pip install OpenEXR numpy"""
    try:
        import numpy as np
        import OpenEXR

        with OpenEXR.File(str(src)) as exr:
            channels = exr.channels()
            channel_names = list(channels.keys())
            _log_exr_error(src, f"DEBUG: available channels: {channel_names}")

            color = None
            alpha = None

            # Try grouped channels first: "RGBA" or "RGB"
            if "RGBA" in channels:
                rgba = channels["RGBA"].pixels
                color = rgba[..., :3]
                alpha = rgba[..., 3:4]
            elif "RGB" in channels:
                color = channels["RGB"].pixels
                if "A" in channels:
                    alpha = channels["A"].pixels
                    if alpha.ndim == 2:
                        alpha = alpha[..., np.newaxis]
            # Fall back to separate R, G, B (+ A) channels
            elif all(c in channels for c in ("R", "G", "B")):
                color = np.stack(
                    [channels[c].pixels for c in ("R", "G", "B")], axis=-1
                )
                if "A" in channels:
                    alpha = channels["A"].pixels
                    if alpha.ndim == 2:
                        alpha = alpha[..., np.newaxis]
            else:
                msg = f"No RGB channels found. Available channels: {channel_names}"
                _log_exr_error(src, msg)
                return False, msg

        if color is None:
            msg = f"Could not extract color channels. Available: {channel_names}"
            _log_exr_error(src, msg)
            return False, msg

        if color.ndim == 2:
            color = np.stack([color] * 3, axis=-1)

        # Apply linear -> sRGB via a precomputed lookup table.
        # np.power on every pixel of a large image is very slow and holds the
        # GIL; a 4096-entry LUT with linear interpolation is ~50x faster and
        # perceptually identical. float32 halves memory bandwidth vs float64.
        color = np.clip(color.astype(np.float32), 0.0, 1.0)
        lut_idx = (color * 4095.0).astype(np.int32)
        color = _SRGB_LUT[lut_idx]
        color_16 = (color * 65535.0).astype(np.uint16)

        if alpha is not None:
            # Alpha: straight (unpremultiplied), no sRGB transform needed
            alpha = np.clip(alpha.astype(np.float32), 0.0, 1.0)
            alpha_16 = (alpha * 65535.0).astype(np.uint16)
            output = np.concatenate([color_16, alpha_16], axis=-1)
        else:
            output = color_16

        _write_png_16bit(str(dst), output)
        if not Path(dst).exists():
            msg = "PNG writer produced no output file"
            _log_exr_error(src, msg)
            return False, msg
        return True, ""
    except ImportError as exc:
        msg = f"Missing dependency: {exc}. Install with: pip install OpenEXR numpy"
        _log_exr_error(src, msg)
        return False, msg
    except Exception as exc:
        msg = f"{type(exc).__name__}: {exc}"
        _log_exr_error(src, msg, exc_info=True)
        return False, msg



def format_lora(lora):
    strengths = []
    if lora.get("model") is not None:
        strengths.append(f"model {format_number(lora['model'])}")
    if lora.get("clip") is not None:
        strengths.append(f"clip {format_number(lora['clip'])}")
    suffix = f" ({', '.join(strengths)})" if strengths else ""
    return f"{lora['name']}{suffix}"



def summarize_media_lines(path):
    """Read a media file and format its embedded AI generation metadata as
    display lines for the Data Viewer (prompts, seed, model, LoRAs, CFG…)."""
    path = Path(path)
    metadata, dimensions, media_type = read_media_metadata(path)
    lines = [f"FILE:   {path.name}", f"FORMAT: {media_type}"]
    if dimensions:
        if isinstance(dimensions, tuple):
            lines.append(f"SIZE:   {dimensions[0]} x {dimensions[1]}")
        else:
            lines.append(f"SIZE:   {dimensions}")
    try:
        result = extract_metadata(metadata, dimensions, media_type)
    except ValueError as exc:
        lines.append("")
        lines.append(f"No AI generation metadata found: {exc}")
        keys = sorted(k for k, v in metadata.items() if isinstance(v, str) and v.strip())
        if keys:
            lines.append(f"Raw metadata fields present: {', '.join(keys)}")
        return lines
    lines.append(f"SOURCE: {result.get('source', '?')}")
    lines.append("")
    lines.append("GENERATION SETTINGS")
    for label, key in (("Model", "model"), ("Steps", "steps"), ("Seed", "seed"),
                       ("CFG", "cfg"), ("Size", "dimensions")):
        value = result.get(key)
        lines.append(f"  {label:<8}: {format_number(value) if value is not None else 'Not found'}")
    loras = result.get("loras") or []
    lines.append("")
    lines.append("LORAS USED")
    if loras:
        for lora in loras:
            lines.append(f"  - {format_lora(lora)}")
    else:
        lines.append("  None found")
    lines.append("")
    for label, key in (("POSITIVE PROMPT", "positive"), ("NEGATIVE PROMPT", "negative")):
        text = result.get(key) or ""
        lines.append(label)
        if text:
            for line in text.splitlines():
                lines.append(f"  {line}")
        else:
            lines.append("  Not found")
        lines.append("")
    return lines



