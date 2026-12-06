"""Premiere-compatible output; retain compatible streams without quality loss."""
import json
import os
import queue
import subprocess
import threading
from pathlib import Path

from yt_dlp.postprocessor.common import PostProcessor
from yt_dlp.utils import DownloadCancelled, PostProcessingError

HIDDEN = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def probe(path, ffprobe):
    result = subprocess.run([str(ffprobe), "-v", "error", "-show_streams", "-show_format",
                             "-of", "json", str(path)], capture_output=True, timeout=60,
                            creationflags=HIDDEN, check=True)
    return json.loads(result.stdout)


def codec_args(metadata):
    video = next((s for s in metadata["streams"] if s["codec_type"] == "video"), None)
    audio = next((s for s in metadata["streams"] if s["codec_type"] == "audio"), None)
    if not video:
        raise PostProcessingError("O arquivo não contém vídeo.")
    copy_video = video.get("codec_name") == "h264" and video.get("pix_fmt") == "yuv420p"
    copy_audio = not audio or audio.get("codec_name") == "aac"
    args = ["-c:v", "copy"] if copy_video else ["-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p"]
    args += ["-c:a", "copy"] if copy_audio else ["-c:a", "aac", "-b:a", "192k"]
    return args, copy_video and copy_audio


class PremierePP(PostProcessor):
    def __init__(self, downloader, ffmpeg, ffprobe, update, cancelled):
        super().__init__(downloader)
        self.ffmpeg, self.ffprobe = ffmpeg, ffprobe
        self.update, self.cancelled = update, cancelled

    def run(self, info):
        source = Path(info["filepath"])
        self.update("Verificando codecs")
        metadata = probe(source, self.ffprobe)
        args, compatible = codec_args(metadata)
        if compatible and source.suffix.lower() == ".mp4":
            self.update("Salvando")
            return [], info
        target = source.with_suffix(".mp4")
        temporary = source.with_name(source.stem + ".luma-converting.mp4")
        duration = float(metadata.get("format", {}).get("duration") or 0)
        stage = "Salvando" if compatible else "Convertendo"
        self.update(stage)
        command = [str(self.ffmpeg), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                   "-i", str(source), "-map", "0:v:0", "-map", "0:a:0?", *args,
                   "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", str(temporary)]
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                   text=True, creationflags=HIDDEN)
        lines = queue.Queue()
        def read():
            for line in process.stdout:
                lines.put(line)
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        try:
            while process.poll() is None or not lines.empty():
                if self.cancelled():
                    raise DownloadCancelled("Cancelado pelo usuário")
                try:
                    line = lines.get(timeout=.15)
                except queue.Empty:
                    continue
                if line.startswith("out_time_us=") and duration:
                    try:
                        self.update(stage, min(99, float(line.split("=", 1)[1]) / 10000 / duration))
                    except ValueError:
                        pass
            if process.returncode:
                raise PostProcessingError("Falha na conversão FFmpeg. Verifique o espaço livre e tente novamente.")
            verified = probe(temporary, self.ffprobe)
            if not codec_args(verified)[1]:
                raise PostProcessingError("A validação dos codecs do MP4 falhou.")
            self.update("Salvando")
            temporary.replace(target)
            info["filepath"], info["ext"] = str(target), "mp4"
            return [str(source)] if source != target else [], info
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
            reader.join(timeout=2)
            process.stdout.close()
            temporary.unlink(missing_ok=True)
