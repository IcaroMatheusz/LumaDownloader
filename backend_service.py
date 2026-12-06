from __future__ import annotations

import json
import os
import sys
import threading
import time
import uuid
import webbrowser
import tempfile
import shutil
from pathlib import Path

import yt_dlp
from yt_dlp.utils import DownloadCancelled
from media_pipeline import PremierePP

APP_NAME = "Luma Downloader"
DEFAULT_FOLDER = Path.home() / "Downloads" / "Luma Downloader"
FFMPEG_PAGE = "https://ffmpeg.org/download.html"


class PrivateLogger:
    # yt-dlp diagnostics may contain signed URLs, cookies or account details.
    def debug(self, message): pass
    def warning(self, message): pass
    def error(self, message): pass


def writable_folder(value):
    folder = Path(value).expanduser().resolve()
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=folder) as check:
        check.write(b"Luma"); check.flush()
    return str(folder)


def tool_path(name):
    base = Path(sys.executable).parent / "tools" if getattr(sys, "frozen", False) else Path(__file__).parent / "vendor"
    bundled = base / (name + (".exe" if os.name == "nt" else ""))
    return str(bundled) if bundled.is_file() else shutil.which(name)


def send(event, **data):
    sys.stdout.write(json.dumps({"event": event, **data}, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def quality_label(mode, quality):
    if mode == "Áudio":
        return quality
    return {"Melhor qualidade": "MP4 · melhor qualidade", "1080p": "MP4 · até 1080p",
            "720p": "MP4 · até 720p", "480p": "MP4 · até 480p"}.get(quality, "MP4")


def make_job(url, category, title, thumbnail, fmt, folder, mode, quality, count=0):
    return {"id": uuid.uuid4().hex, "url": url, "category": category, "title": title,
            "thumbnail": thumbnail or "", "format": fmt, "folder": str(Path(folder)), "mode": mode,
            "quality": quality, "count": int(count or 0), "status": "Na fila", "final": "", "size": 0,
            "progress": 0, "downloaded": 0, "total": 0, "speed": 0, "eta": None}


def is_ffmpeg_error(message):
    lower = message.lower()
    return "ffmpeg" in lower or "ffprobe" in lower or "ffmpegextractaudio" in lower


def friendly_error(exc):
    message, lower = str(exc), str(exc).lower()
    if any(term in lower for term in ("cookie", "decrypt", "dpapi")):
        return "Não foi possível usar a sessão do navegador. Feche o navegador e tente novamente; se persistir, use Firefox com uma conta autorizada. A proteção de cookies do Chrome/Edge pode impedir o acesso."
    if any(term in lower for term in ("permission", "access denied", "winerror 5", "read-only")):
        return "Sem permissão para gravar. Escolha outra pasta de destino e tente novamente."
    if any(term in lower for term in ("no space", "disk full", "winerror 112")):
        return "Não há espaço suficiente. Libere espaço na pasta de destino e tente novamente."
    if any(term in lower for term in ("timed out", "timeout", "connection", "resolve", "network")):
        return "A conexão falhou. Verifique sua internet e tente novamente."
    if is_ffmpeg_error(message):
        return "O processamento com FFmpeg falhou. Verifique o espaço livre e reinstale a versão mais recente do Luma para restaurar FFmpeg e ffprobe."
    if any(term in lower for term in ("429", "too many requests", "rate limit", "throttl")):
        return "O site limitou temporariamente as solicitações. Aguarde e tente novamente mais tarde."
    if "403" in lower or "forbidden" in lower:
        return "O YouTube recusou a requisição (HTTP 403). Tente novamente e atualize o Luma. Se o vídeo exigir login, autorize o uso da sessão do navegador. Alguns vídeos continuam indisponíveis mesmo com uma conta autorizada."
    if any(term in lower for term in ("sign in", "login", "members-only", "private video", "confirm you are not a bot", "age", "restricted")):
        return "Este conteúdo exige uma conta autorizada. Confirme que consegue assisti-lo no navegador e habilite a sessão opcional antes de tentar novamente. Restrições do YouTube podem impedir o download mesmo com login."
    if "unavailable" in lower or "not available" in lower:
        return "Este conteúdo não está disponível. Confira o link e as permissões do vídeo."
    return "Não foi possível concluir. Confira o link, a pasta e o espaço livre; tente novamente ou instale a versão mais recente do Luma."


class Service:
    def __init__(self, settings_path):
        self.settings_path = Path(settings_path)
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.settings = json.loads(self.settings_path.read_text(encoding="utf-8"))
            if not isinstance(self.settings, dict): raise ValueError("Invalid settings")
        except Exception:
            self.settings = self.read_legacy_qsettings()
        self.settings.setdefault("videoFolder", str(DEFAULT_FOLDER / "Vídeos"))
        self.settings.setdefault("audioFolder", str(DEFAULT_FOLDER / "Áudios"))
        self.settings.setdefault("automatic", True)
        self.settings.setdefault("notifications", True)
        self.settings.setdefault("dark", True)
        self.settings.setdefault("ffmpegLocation", "")
        self.queue = []
        self.history_path = self.settings_path.with_name("history.json")
        try:
            self.history = json.loads(self.history_path.read_text(encoding="utf-8"))
            if not isinstance(self.history, list): self.history = []
        except Exception:
            self.history = []
        self.playlist = None
        self.lock = threading.RLock()
        self.io_lock = threading.Lock()
        self.busy = False
        self.inspecting = False
        self.cancel = threading.Event()
        self.pause = threading.Event()
        self.current_id = ""
        self.download_thread = None
        self.sessions = {}  # Browser choice only, never persisted with jobs/history.
        self.playlist_session = None
        self.last_progress = 0
        self.emit_snapshot()

    @staticmethod
    def read_legacy_qsettings():
        """Migrate the former Qt preferences on first Electron launch."""
        if os.name != "nt": return {}
        try:
            import winreg
            base = r"Software\Luma\Downloader"
            found = {}
            def visit(key, prefix=""):
                i = 0
                while True:
                    try: name, value, _ = winreg.EnumValue(key, i)
                    except OSError: break
                    found[(prefix + "/" + name).strip("/").replace("\\", "/").lower()] = value
                    i += 1
                i = 0
                while True:
                    try: name = winreg.EnumKey(key, i)
                    except OSError: break
                    try:
                        with winreg.OpenKey(key, name) as child: visit(child, (prefix + "/" + name).strip("/"))
                    except OSError: pass
                    i += 1
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, base) as root: visit(root)
            mappings = {"folder/video":"videoFolder", "folder/audio":"audioFolder", "theme/dark":"dark",
                "downloads/auto_start":"automatic", "notifications/completed":"notifications", "ffmpeg/location":"ffmpegLocation"}
            migrated = {}
            for old, new in mappings.items():
                if old not in found: continue
                value = found[old]
                migrated[new] = bool(value) if new in ("dark", "automatic", "notifications") else str(value)
            return migrated
        except OSError:
            return {}

    def emit(self, event, **data):
        with self.io_lock:
            send(event, **data)

    def save_settings(self):
        temp = self.settings_path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.settings, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.settings_path)

    def emit_snapshot(self):
        self.emit("snapshot", settings=self.settings, queue=self.queue, history=self.history, playlist=self.playlist, busy=self.busy, inspecting=self.inspecting)

    def changed(self):
        self.emit("queue", queue=self.queue, history=self.history, busy=self.busy, inspecting=self.inspecting)

    def record_history(self, job):
        if job.get("status") not in ("Concluído", "Falhou", "Cancelado"):
            return
        job["finishedAt"] = time.time()
        self.history = [item for item in self.history if item.get("id") != job.get("id")]
        self.history.append(dict(job))
        self.history = self.history[-300:]
        try:
            temp = self.history_path.with_suffix(".tmp")
            temp.write_text(json.dumps(self.history, ensure_ascii=False, indent=2), encoding="utf-8")
            temp.replace(self.history_path)
        except OSError:
            pass

    def command(self, message):
        cmd = message.get("command")
        if cmd == "setSetting":
            key = message.get("key")
            if key in {"automatic", "notifications", "dark", "ffmpegLocation"}:
                self.settings[key] = message.get("value")
                self.save_settings()
                self.emit("settings", settings=self.settings)
                if key == "automatic" and self.settings[key]: self.start_queue()
        elif cmd == "setFolder":
            key = "videoFolder" if message.get("kind") == "video" else "audioFolder"
            if not message.get("path"): return
            old = self.settings[key]
            try:
                self.settings[key] = writable_folder(message["path"])
                self.save_settings()
            except OSError as exc:
                self.settings[key] = old
                self.emit("error", kind="folder", message=friendly_error(exc)); return
            self.emit("settings", settings=self.settings)
        elif cmd == "inspect":
            with self.lock:
                if not self.inspecting: self.inspecting = True
                else:
                    self.emit("error", kind="busy", message="Aguarde a análise atual terminar."); return
            self.changed()
            threading.Thread(target=self.inspect, args=(message,), daemon=True).start()
        elif cmd == "selectPlaylist": self.select_playlist(message.get("indexes", []))
        elif cmd == "closePlaylist": self.playlist = None; self.emit("playlist", playlist=None)
        elif cmd == "startQueue": self.start_queue()
        elif cmd == "pause":
            if self.busy and self.current_id:
                self.pause.clear() if self.pause.is_set() else self.pause.set()
                self.changed()
        elif cmd == "cancel": self.cancel.set(); self.pause.clear(); self.changed()
        elif cmd == "remove":
            with self.lock:
                job = next((j for j in self.queue if j["id"] == message.get("id")), None)
                if job and job["status"] in ("Na fila", "Concluído", "Falhou", "Cancelado"):
                    self.queue.remove(job); self.changed()
        elif cmd == "retry":
            job = next((j for j in self.queue if j["id"] == message.get("id")), None)
            if job and job["status"] in ("Falhou", "Cancelado"):
                job.update(status="Na fila", error="", progress=0, final="", speed=0, eta=None)
                self.changed()
                self.start_queue()
        elif cmd == "clearFinished":
            self.queue = [j for j in self.queue if j["status"] not in ("Concluído", "Falhou", "Cancelado")]; self.changed()
        elif cmd == "openFfmpeg": webbrowser.open(FFMPEG_PAGE)

    def inspect(self, message):
        url, mode, quality = (str(message.get(k, "")).strip() for k in ("url", "mode", "quality"))
        folder = self.settings["audioFolder" if mode == "Áudio" else "videoFolder"]
        try:
            browser = message.get("browser") if message.get("sessionConsent") is True else None
            with yt_dlp.YoutubeDL({**self.common_options(browser), "skip_download": True,
                    "noplaylist": False, "extract_flat": "in_playlist", "socket_timeout": 20,
                    "retries": 5, "extractor_retries": 4}) as ydl:
                info = ydl.extract_info(url, download=False)
            if not info: raise RuntimeError("O site não retornou informações para este link.")
            entries = info.get("entries") or []
            is_playlist = info.get("_type") == "playlist" or bool(entries)
            fmt = quality_label(mode, quality)
            if is_playlist:
                normalized = []
                for e in entries:
                    if not e: continue
                    vid = e.get("id") or e.get("url")
                    if not vid: continue
                    link = e.get("url") or f"https://www.youtube.com/watch?v={vid}"
                    if not str(link).startswith(("http://", "https://")): link = f"https://www.youtube.com/watch?v={vid}"
                    normalized.append({"id": str(vid), "url": str(link), "title": e.get("title") or "Vídeo",
                        "thumbnail": e.get("thumbnail") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                        "duration": e.get("duration") or 0})
                self.playlist = {"url": url, "title": info.get("title") or "Playlist", "entries": normalized,
                    "count": info.get("playlist_count") or info.get("n_entries") or len(normalized),
                    "format": fmt, "mode": mode, "quality": quality, "folder": folder}
                self.playlist_session = browser
                self.emit("playlist", playlist=self.playlist)
            else:
                category = "audio" if mode == "Áudio" else "video"
                self.queue.append(make_job(url, category, info.get("title") or "Conteúdo online",
                    info.get("thumbnail") or f"https://i.ytimg.com/vi/{info.get('id','')}/hqdefault.jpg",
                    fmt, folder, mode, quality))
                self.sessions[self.queue[-1]["id"]] = browser
                self.changed()
        except Exception as exc:
            self.emit("error", kind="inspect", message=friendly_error(exc))
        finally:
            with self.lock: self.inspecting = False
            self.changed()
            if self.settings.get("automatic") and not self.playlist:
                self.start_queue()

    def select_playlist(self, indexes):
        data = self.playlist
        if not data: return
        selected = set(int(i) for i in indexes)
        if -1 in selected:
            selected = set(range(len(data["entries"])))
        category = "audio" if data["mode"] == "Áudio" else "video"
        for i, entry in enumerate(data["entries"]):
            if i in selected:
                job = make_job(entry["url"], category, entry["title"], entry["thumbnail"], data["format"], data["folder"], data["mode"], data["quality"])
                job["playlistTitle"] = data["title"]
                self.queue.append(job)
                self.sessions[job["id"]] = self.playlist_session
        self.playlist_session = None
        self.playlist = None
        self.emit("playlist", playlist=None); self.changed()
        if self.settings.get("automatic"): self.start_queue()

    def start_queue(self):
        with self.lock:
            pending = [j for j in self.queue if j["status"] == "Na fila"]
            if self.busy or not pending: return
            self.busy = True; self.cancel.clear(); self.pause.clear()
            self.current_id = pending[0]["id"]
            pending[0]["status"] = "Preparando"
            self.changed()
            self.download_thread = threading.Thread(target=self.download, args=(pending,), daemon=True)
            self.download_thread.start()

    def download(self, jobs):
        try:
            for job in jobs:
                if self.cancel.is_set(): break
                with self.lock:
                    if job not in self.queue: continue
                    self.current_id = job["id"]
                    job["status"] = "Preparando"
                try:
                    self.stage(job, "Analisando link")
                    folder = Path(writable_folder(job["folder"]))
                    opts = self.options(job)
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        if job["mode"] != "Áudio":
                            ffmpeg = self.ffmpeg_path()
                            ffprobe = str(Path(ffmpeg).with_name("ffprobe.exe" if os.name == "nt" else "ffprobe"))
                            ydl.add_post_processor(PremierePP(ydl, ffmpeg, ffprobe,
                                lambda stage, pct=None: self.stage(job, stage, pct), self.cancel.is_set), when="post_process")
                        info = ydl.extract_info(job["url"], download=True)
                        candidates = [Path(info["filepath"])] if info.get("filepath") else []
                        if job.get("final"): candidates.append(Path(job["final"]))
                        try: candidates.append(Path(ydl.prepare_filename(info)))
                        except Exception: pass
                        final = next((p for p in candidates if p.is_file()), None)
                        if not final:
                            vid = str(info.get("id") or "")
                            found = sorted((p for p in folder.iterdir() if p.is_file() and f"[{vid}]" in p.name), key=lambda p:p.stat().st_mtime, reverse=True) if vid else []
                            final = next(iter(found), None)
                        if not final: raise RuntimeError("Arquivo final não encontrado")
                        job["final"] = str(final.resolve()); job["size"] = final.stat().st_size
                        job["status"] = "Cancelado" if self.cancel.is_set() else "Concluído"
                        if job["status"] == "Concluído": job["progress"] = 100
                        self.record_history(job)
                        self.changed()
                        if job["status"] == "Concluído":
                            self.emit("completed", title=job["title"], path=job["final"], notify=self.settings.get("notifications"))
                except DownloadCancelled:
                    job["status"] = "Cancelado"; self.record_history(job); self.changed()
                except Exception as exc:
                    job["status"] = "Falhou"; job["error"] = friendly_error(exc); self.record_history(job); self.changed()
                    self.emit("error", kind="ffmpeg" if is_ffmpeg_error(str(exc)) else "download", message=friendly_error(exc))
            if self.cancel.is_set():
                for job in jobs:
                    if job["status"] in ("Na fila", "Preparando"):
                        job["status"] = "Cancelado"; self.record_history(job)
        finally:
            self.current_id = ""; self.busy = False; self.pause.clear(); self.cancel.clear(); self.changed()
            if self.settings.get("automatic") and any(j["status"] == "Na fila" for j in self.queue):
                self.start_queue()

    def common_options(self, browser=None):
        opts = {"quiet": True, "no_warnings": True, "logger": PrivateLogger(), "cachedir": False}
        deno = tool_path("deno")
        if deno: opts["js_runtimes"] = {"deno": {"path": deno}}
        if browser in ("firefox", "chrome", "edge", "brave"):
            opts["cookiesfrombrowser"] = (browser,)
        return opts

    def ffmpeg_path(self):
        configured = self.settings.get("ffmpegLocation")
        if configured and Path(configured).exists():
            p = Path(configured)
            return str(p / "ffmpeg.exe" if p.is_dir() else p)
        found = tool_path("ffmpeg")
        if not found: raise RuntimeError("FFmpeg ausente")
        return found

    def stage(self, job, name, pct=None):
        if self.cancel.is_set(): raise DownloadCancelled("Cancelado pelo usuário")
        job.update(status=name, progress=pct or 0, indeterminate=pct is None, speed=0, eta=None)
        self.changed()

    def options(self, job):
        opts = {**self.common_options(self.sessions.get(job["id"])), "outtmpl": os.path.join(job["folder"], "%(title).120B [%(id)s].%(ext)s"),
            "noplaylist": job["category"] != "playlist", "quiet": True, "no_warnings": True,
            "windowsfilenames": os.name == "nt", "socket_timeout": 30, "retries": 3,
            "fragment_retries": 6, "extractor_retries": 4, "file_access_retries": 5,
            "progress_hooks": [lambda d: self.progress(job, d)],
            "postprocessor_hooks": [lambda d: self.capture_final(job, d)]}
        opts["ffmpeg_location"] = self.ffmpeg_path()
        if job["mode"] == "Áudio":
            opts["format"] = "bestaudio/best"
            if job["quality"] in ("MP3", "M4A"):
                opts["postprocessors"] = [{"key":"FFmpegExtractAudio", "preferredcodec":job["quality"].lower(), "preferredquality":"192" if job["quality"]=="MP3" else "0"}]
        else:
            height = next((n for n in (1080,720,480) if f"{n}p" in job["quality"]), None)
            limit = f"[height<={height}]" if height else ""
            opts["format"] = f"bestvideo{limit}+bestaudio/best{limit}"
            opts["format_sort"] = ["res", "fps", "vcodec:h264", "acodec:aac"]
            opts["merge_output_format"] = "mkv"
        return opts

    def progress(self, job, data):
        while self.pause.is_set() and not self.cancel.is_set():
            job["status"] = "Pausado"; self.changed(); time.sleep(.15)
        if self.cancel.is_set(): raise DownloadCancelled("Cancelado pelo usuário")
        if data.get("status") == "downloading":
            done = data.get("downloaded_bytes") or 0; total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
            job.update(downloaded=done,total=total,speed=data.get("speed") or 0,eta=data.get("eta"),progress=(done*100/total if total else 0),status="Baixando",indeterminate=not total)
            if time.monotonic() - self.last_progress > .2:
                self.changed(); self.last_progress = time.monotonic()
        elif data.get("status") == "finished":
            filename = data.get("filename") or data.get("tmpfilename")
            if filename and Path(filename).is_file(): job["final"] = str(Path(filename).resolve()); job["size"] = Path(filename).stat().st_size

    def capture_final(self, job, data):
        if data.get("status") == "started":
            name = data.get("postprocessor", "")
            self.stage(job, "Juntando áudio e vídeo" if "Merger" in name else "Convertendo" if "ExtractAudio" in name else "Salvando")
        info=data.get("info_dict") or {}; filename=info.get("filepath") or info.get("_filename")
        if filename and Path(filename).is_file(): job["final"]=str(Path(filename).resolve()); job["size"]=Path(filename).stat().st_size


def main():
    # Electron IPC uses UTF-8 JSON lines on Windows; force an invariant codec.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    settings_path = sys.argv[1] if len(sys.argv) > 1 else str(Path.home()/"AppData"/"Roaming"/"Luma Downloader"/"settings.json")
    service = Service(settings_path)
    for line in sys.stdin:
        try: service.command(json.loads(line))
        except Exception as exc: service.emit("error", kind="backend", message=friendly_error(exc))


if __name__ == "__main__": main()
