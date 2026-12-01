"""Validate and optimize files before they enter the media library."""

from io import BytesIO
import json
from pathlib import Path
import re
from shutil import which
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from flask import current_app
from imageio_ffmpeg import get_ffmpeg_exe
from PIL import Image, ImageOps, ImageSequence
from werkzeug.utils import secure_filename


FORMATS = {
    ".png": ("PNG", "image/png"), ".jpg": ("JPEG", "image/jpeg"),
    ".jpeg": ("JPEG", "image/jpeg"), ".webp": ("WEBP", "image/webp"),
    ".avif": ("AVIF", "image/avif"), ".gif": ("GIF", "image/gif"),
    ".svg": ("SVG", "image/svg+xml"), ".mp4": ("MP4", "video/mp4"), ".webm": ("WEBM", "video/webm"),
}
SVG_NS = "http://www.w3.org/2000/svg"
SVG_TAGS = {"svg", "g", "path", "rect", "circle", "ellipse", "polygon", "polyline", "line", "title", "desc"}
SVG_ATTR = {
    "viewBox", "width", "height", "x", "y", "x1", "x2", "y1", "y2", "cx", "cy", "rx", "ry",
    "r", "d", "points", "fill", "fill-rule", "fill-opacity", "stroke", "stroke-width", "stroke-linecap",
    "stroke-linejoin", "stroke-opacity", "stroke-dasharray", "opacity", "transform", "vector-effect",
    "preserveAspectRatio",
}
MAX_PIXELS = 24_000_000


def original_upload(upload, limit, extensions):
    filename = secure_filename(upload.filename or "")[:160]
    suffix = Path(filename).suffix.lower()
    if suffix not in extensions or suffix not in FORMATS:
        raise ValueError("Select an approved media format.")
    data = upload.stream.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError("The file is empty or exceeds the upload limit.")
    kind, mime = FORMATS[suffix]
    return data, filename, kind, mime


def _scan_and_probe(data, filename, video):
    scanner = current_app.config.get("MEDIA_SCANNER") or which("clamscan")
    if not video and not scanner:
        return None
    with TemporaryDirectory() as folder:
        path = Path(folder) / filename
        path.write_bytes(data)
        try:
            if scanner:
                checked = subprocess.run([scanner, "--no-summary", str(path)], capture_output=True, timeout=25)
                if checked.returncode:
                    raise ValueError("The file did not pass the malware scan.")
            if not video:
                return None
            probe = current_app.config.get("MEDIA_FFPROBE") or which("ffprobe")
            if not probe:
                return _decode_video(path)
            check = subprocess.run(
                [probe, "-v", "error", "-protocol_whitelist", "file", "-show_streams", "-show_format",
                 "-of", "json", str(path)], capture_output=True, timeout=20, check=True,
            )
            return json.loads(check.stdout)
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as error:
            raise ValueError("The media validation service could not verify this file.") from error


def _decode_video(path):
    command = [get_ffmpeg_exe(), "-hide_banner", "-nostdin", "-protocol_whitelist", "file",
               "-i", str(path), "-map", "0:V:0", "-frames:v", "1", "-f", "null", "-"]
    result = subprocess.run(command, capture_output=True, timeout=20, check=True)
    output = result.stderr.decode("utf-8", errors="replace")
    container = re.search(r"Input #0, (.+), from ", output)
    stream = re.search(r"Stream #0:.*?Video: ([a-z0-9]+)[^\r\n]*?\b(\d{2,5})x(\d{2,5})\b", output)
    if not container or not stream:
        raise ValueError("The file does not contain a supported video stream.")
    codec, width, height = stream.groups()
    return {"format":{"format_name":container[1]}, "streams":[
        {"codec_type":"video","codec_name":codec,"width":int(width),"height":int(height)}]}


def _optimize_video(data, filename, kind, width, height, codec):
    with TemporaryDirectory() as scratch:
        source = Path(scratch) / ("source" + Path(filename).suffix)
        target = Path(scratch) / ("optimized.mp4" if kind == "MP4" else "optimized.webm")
        source.write_bytes(data)
        command = [get_ffmpeg_exe(), "-loglevel", "error", "-nostdin", "-protocol_whitelist", "file",
                   "-i", str(source), "-map", "0:V:0", "-an", "-map_metadata", "-1", "-map_chapters", "-1"]
        if width > 1280 or height > 720 or (kind == "MP4" and codec != "h264"):
            command += ["-vf", "scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2"]
            command += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-pix_fmt", "yuv420p"] if kind == "MP4" else [
                "-c:v", "libvpx-vp9", "-crf", "34", "-b:v", "0", "-deadline", "realtime"]
        else:
            command += ["-c:v", "copy"]
        if kind == "MP4":
            command += ["-movflags", "+faststart"]
        try:
            subprocess.run([*command,"-fs",str(64*1024*1024),str(target)], capture_output=True, timeout=60, check=True)
            if not 0 < target.stat().st_size < 64*1024*1024:
                raise ValueError("The optimized video exceeds the supported size.")
            stream = _decode_video(target)["streams"][0]
            return target.read_bytes(), stream["width"], stream["height"]
        except (OSError, subprocess.SubprocessError) as error:
            raise ValueError("The video could not be converted to a web-ready version.") from error


def _svg(data, options):
    try:
        text = data.decode("utf-8-sig")
        if len(data) > 1_000_000 or re.search(r"<!DOCTYPE|<!ENTITY", text, re.IGNORECASE):
            raise ValueError
        tree = ElementTree.fromstring(text)
        bounds = tree.get("viewBox", "").split()
        if len(bounds) != 4 or not all(re.fullmatch(r"-?\d+(?:\.\d+)?", value) for value in bounds):
            raise ValueError
        width, height = [int(float(item)) for item in bounds[2:]]
        if tree.tag not in {"svg", f"{{{SVG_NS}}}svg"} or not (0 < width <= 8192 and 0 < height <= 8192):
            raise ValueError
        for count, element in enumerate(tree.iter()):
            tag = element.tag.removeprefix(f"{{{SVG_NS}}}")
            if count > 2500 or tag not in SVG_TAGS:
                raise ValueError
            element.tag = tag
            for key, value in element.attrib.items():
                if key not in SVG_ATTR or len(value) > 300_000 or not re.fullmatch(r"[ A-Za-z0-9#,.%()+\-]*", value):
                    raise ValueError
                if key in {"fill", "stroke"}:
                    if not re.fullmatch(r"none|currentColor|transparent|[A-Za-z]+|#[0-9A-Fa-f]{3,8}", value):
                        raise ValueError
                    if options.get("color") and value != "none":
                        element.set(key, options["color"])
        if options.get("color") and not tree.get("fill"):
            tree.set("fill", options["color"])
        width = options.get("width") or width
        height = options.get("height") or height
        tree.set("width", str(width))
        tree.set("height", str(height))
        tree.set("xmlns", SVG_NS)
        return ElementTree.tostring(tree, encoding="utf-8"), "image/svg+xml", width, height
    except (ElementTree.ParseError, UnicodeError, ValueError, OverflowError) as error:
        raise ValueError("Use a simple, safe SVG with a viewBox and vector paths.") from error


def optimize(data, filename, kind, options, *, scan=False):
    if kind in {"MP4", "WEBM"}:
        probe = _scan_and_probe(data, filename, video=True)
        names = set(probe.get("format", {}).get("format_name", "").split(","))
        stream = next((s for s in probe.get("streams", []) if s.get("codec_type") == "video"
                       and not s.get("disposition", {}).get("attached_pic")), {})
        valid = (kind == "WEBM" and "webm" in names and b"\x42\x82\x84webm" in data[:4096]
                 and stream.get("codec_name") in {"vp8", "vp9", "av1"}
                 or kind == "MP4" and "mp4" in names and data[4:8] == b"ftyp"
                 and stream.get("codec_name") in {"h264", "hevc", "av1", "mpeg4"})
        width, height = stream.get("width", 0), stream.get("height", 0)
        if not valid or not 0 < width * height <= MAX_PIXELS:
            raise ValueError("The video content does not match the expected format or dimensions.")
        if scan:
            data, width, height = _optimize_video(data, filename, kind, width, height, stream["codec_name"])
        return data, "video/mp4" if kind == "MP4" else "video/webm", width, height
    if scan:
        _scan_and_probe(data, filename, video=False)
    if kind == "SVG":
        return _svg(data, options)
    try:
        with Image.open(BytesIO(data), formats=(kind,)) as image:
            count = getattr(image, "n_frames", 1)
            if image.width * image.height > MAX_PIXELS or count > 200 or image.width * image.height * count > 76_000_000:
                raise ValueError("The image exceeds the supported pixel or frame limit.")
            frames = []
            delays = []
            for frame in ImageSequence.Iterator(image):
                delays.append(max(20, round((frame.info.get("duration") or 100) / options["speed"])))
                rendered = ImageOps.exif_transpose(frame).convert("RGBA")
                crop = options.get("crop")
                if crop:
                    x, y, w, h = crop
                    rendered = rendered.crop((round(x * rendered.width), round(y * rendered.height),
                                              round((x+w) * rendered.width), round((y+h) * rendered.height)))
                if options["rotation"]:
                    rendered = rendered.rotate(-options["rotation"], expand=True)
                scale = min(1,1920 / max(rendered.size))
                width = options.get("width") or (round(rendered.width * options["height"] / rendered.height)
                                                  if options.get("height") else max(1,round(rendered.width * scale)))
                height = options.get("height") or max(1,round(rendered.height * width / rendered.width))
                if options.get("ratio"):
                    height = round(width / options["ratio"])
                if not 0 < width * height <= MAX_PIXELS or max(width, height) > 8192 or width * height * count > 76_000_000:
                    raise ValueError("The edited image dimensions exceed the supported size.")
                if options["fit"] == "cover" and (options.get("height") or options.get("ratio")):
                    rendered = ImageOps.fit(rendered, (width, height), method=Image.Resampling.LANCZOS,
                                            centering=(options["x"] / 100, options["y"] / 100))
                elif options["fit"] == "contain":
                    rendered = ImageOps.contain(rendered, (width, height), method=Image.Resampling.LANCZOS)
                else:
                    rendered = rendered.resize((width, height), Image.Resampling.LANCZOS)
                rendered.info.clear()
                frames.append(rendered)
            output = BytesIO()
            frames[0].save(output, "WEBP", quality=options["quality"], save_all=count > 1,
                           append_images=frames[1:], duration=delays, loop=0 if options["loop"] else 1)
            return output.getvalue(), "image/webp", *frames[0].size
    except (OSError, Image.DecompressionBombError, KeyError, ZeroDivisionError) as error:
        raise ValueError("The image does not match its declared format or cannot be decoded.") from error

