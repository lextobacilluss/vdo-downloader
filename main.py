import asyncio
import os
import re
import uuid
import json
import time
import shutil
import zipfile
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional, Dict, Any, List

import yt_dlp
from fastapi import (
    FastAPI, WebSocket, WebSocketDisconnect,
    HTTPException, BackgroundTasks, UploadFile, File,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
import aiofiles

# ─── App Setup ───────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    cleanup_task = asyncio.create_task(periodic_cleanup())
    try:
        yield
    finally:
        cleanup_task.cancel()

app = FastAPI(title="VDO Downloader", version="1.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

DOWNLOAD_DIR = Path("downloads")
DOWNLOAD_DIR.mkdir(exist_ok=True)

COOKIE_DIR = Path("cookies")
COOKIE_DIR.mkdir(exist_ok=True)

CLEANUP_AGE_SECONDS = 3600

ws_connections: Dict[str, WebSocket] = {}
job_status: Dict[str, Dict] = {}
job_created: Dict[str, float] = {}

JOB_RETENTION_SECONDS = 2 * CLEANUP_AGE_SECONDS

# Path to the gallery-dl binary (prefer local .venv, fallback to system PATH)
_venv_gallery_dl = Path(__file__).parent / ".venv" / "bin" / "gallery-dl"
GALLERY_DL_BIN = str(_venv_gallery_dl) if _venv_gallery_dl.exists() else (shutil.which("gallery-dl") or "gallery-dl")


# ─── Models ──────────────────────────────────────────────────────────────────
class DownloadRequest(BaseModel):
    url: str
    quality: str = "best"
    format: str = "mp4"


class InfoRequest(BaseModel):
    url: str


class BulkDownloadRequest(BaseModel):
    url: str
    limit: int = 10          # max posts to download
    media_type: str = "all"  # all, video, image


# ─── Helpers ─────────────────────────────────────────────────────────────────
def detect_platform(url: str) -> str:
    patterns = {
        "YouTube": r"(youtube\.com|youtu\.be)",
        "Facebook": r"(facebook\.com|fb\.watch|fb\.com)",
        "Instagram": r"(instagram\.com)",
        "TikTok": r"(tiktok\.com|vm\.tiktok\.com)",
        "X / Twitter": r"(twitter\.com|x\.com)",
    }
    for name, pattern in patterns.items():
        if re.search(pattern, url, re.IGNORECASE):
            return name
    return "Unknown"


def is_profile_url(url: str) -> bool:
    """Detect if a URL is a profile/channel/playlist rather than a single post."""
    # Instagram profile: instagram.com/username (no /p/ /reel/ /stories/)
    if re.search(r"instagram\.com/[^/]+/?$", url) and not re.search(
        r"instagram\.com/(p|reel|stories|tv)/", url
    ):
        return True
    # YouTube channel or playlist
    if re.search(r"youtube\.com/(@[^/]+|channel/|playlist\?|/c/|/user/)", url):
        return True
    # TikTok profile
    if re.search(r"tiktok\.com/@[^/]+/?$", url):
        return True
    return False


def get_cookie_file() -> Optional[str]:
    """Return the path to cookies.txt, restoring from COOKIES_TXT env var if needed."""
    cookie_path = COOKIE_DIR / "cookies.txt"
    if cookie_path.exists() and cookie_path.stat().st_size > 0:
        return str(cookie_path)

    env_cookies = os.environ.get("COOKIES_TXT") or os.environ.get("INSTAGRAM_COOKIES")
    if env_cookies and env_cookies.strip():
        try:
            cookie_path.write_text(env_cookies.strip() + "\n", encoding="utf-8")
            return str(cookie_path)
        except Exception:
            pass
    return None


def is_cookie_error(err: str) -> bool:
    lowered = err.lower()
    return any(k in lowered for k in (
        "empty media response",
        "rate-limit reached",
        "login required",
        "sign in",
        "--cookies",
        "cookies",
        "cookie",
        "not granting access",
    ))


def translate_ydl_error(err: str) -> str:
    lowered = err.lower()
    if not err.strip():
        return "ไม่สามารถประมวลผลลิงก์นี้ได้"
    if "empty media response" in lowered or "rate-limit reached" in lowered or "login required" in lowered:
        return (
            "แพลตฟอร์มนี้จำกัดการเข้าถึงจากเซิร์ฟเวอร์ (Empty Media / Login Wall) "
            "กรุณาอัปโหลดไฟล์ cookies.txt จากเบราว์เซอร์ที่ล็อกอินอยู่ แล้วกดลองใหม่อีกครั้ง"
        )
    if "not a valid url" in lowered or "unsupported url" in lowered:
        return "รูปแบบ URL ไม่ถูกต้อง กรุณาวางลิงก์วิดีโอที่สมบูรณ์ (ขึ้นต้นด้วย https://)"
    if "sign in" in lowered or "login" in lowered or "confirm your age" in lowered:
        return "วิดีโอนี้ต้องล็อกอินหรือยืนยันอายุ กรุณาลองลิงก์อื่น"
    if "private" in lowered:
        return "วิดีโอนี้เป็น Private ไม่สามารถดาวน์โหลดได้"
    if "members-only" in lowered or "premium" in lowered:
        return "วิดีโอนี้จำกัดเฉพาะสมาชิก ไม่สามารถดาวน์โหลดได้"
    if "unavailable" in lowered or "removed" in lowered or "deleted" in lowered:
        return "วิดีโอนี้ไม่พร้อมใช้งานหรือถูกลบแล้ว"
    if "no video formats found" in lowered:
        return "ไม่พบสตรีมวิดีโอสำหรับลิงก์นี้ (อาจถูกจำกัดสิทธิ์หรือลิงก์ไม่ถูกต้อง)"
    if "geographic restriction" in lowered or "geo restriction" in lowered:
        return "วิดีโอนี้ถูกจำกัดการเข้าถึงตามภูมิภาค"
    if "forbidden" in lowered or "http error 403" in lowered:
        return "เซิร์ฟเวอร์ต้นทางปฏิเสธการเข้าถึง (403) ลองลิงก์อื่น"
    if "http error 404" in lowered:
        return "ไม่พบวิดีโอ (404) ลิงก์อาจไม่ถูกต้องหรือถูกลบแล้ว"
    if "timed out" in lowered or "timeout" in lowered:
        return "เชื่อมต่อเซิร์ฟเวอร์ต้นทางไม่ได้หรือหมดเวลา ลองใหม่ภายหลัง"
    if "cookies" in lowered or "cookie" in lowered:
        return "แพลตฟอร์มนี้ต้องการ Cookies เพื่อเข้าถึง กรุณาอัปโหลดไฟล์ cookies.txt"
    cleaned = re.sub(r"^ERROR:\s*", "", err)
    cleaned = re.sub(r"; please report this issue.*$", "", cleaned, flags=re.S)
    return cleaned[:200] or "เกิดข้อผิดพลาดในการประมวลผลลิงก์"


# ─── yt-dlp Single Download ──────────────────────────────────────────────────
def build_ydl_opts(quality: str, fmt: str, job_id: str, loop: Optional[asyncio.AbstractEventLoop]) -> dict:
    output_tmpl = str(DOWNLOAD_DIR / f"{job_id}_%(title).80s.%(ext)s")
    postprocessors = []
    merge_output_format = None
    quality_ok = quality.isdigit()

    if fmt == "mp3":
        fmt_sel = "bestaudio/best"
        postprocessors = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "320",
        }]
    elif fmt == "m4a":
        fmt_sel = "bestaudio[ext=m4a]/bestaudio/best"
    elif fmt == "webm":
        merge_output_format = "webm"
        if quality == "best":
            fmt_sel = (
                "bestvideo[ext=webm]+bestaudio[ext=webm]/"
                "bestvideo[ext=webm]+bestaudio/"
                "bestvideo+bestaudio/best[ext=webm]/best"
            )
        elif quality_ok:
            fmt_sel = (
                f"bestvideo[height<={quality}][ext=webm]+bestaudio[ext=webm]/"
                f"bestvideo[height<={quality}][ext=webm]+bestaudio/"
                f"bestvideo[height<={quality}]+bestaudio/"
                f"best[height<={quality}][ext=webm]/best[height<={quality}]/best"
            )
        else:
            fmt_sel = "bestvideo+bestaudio/best"
    else:
        merge_output_format = "mp4"
        if quality == "best":
            fmt_sel = (
                "bestvideo[ext=mp4]+bestaudio[ext=m4a]/"
                "bestvideo[ext=mp4]+bestaudio/"
                "bestvideo+bestaudio/best[ext=mp4]/best"
            )
        elif quality_ok:
            fmt_sel = (
                f"bestvideo[height<={quality}][ext=mp4]+bestaudio[ext=m4a]/"
                f"bestvideo[height<={quality}][ext=mp4]+bestaudio/"
                f"bestvideo[height<={quality}]+bestaudio/"
                f"best[height<={quality}][ext=mp4]/best[height<={quality}]/best"
            )
        else:
            fmt_sel = "bestvideo+bestaudio/best"

    def progress_hook(d):
        try:
            status = d.get("status")
            if status == "downloading":
                downloaded = d.get("downloaded_bytes", 0)
                total = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
                speed = d.get("speed", 0) or 0
                eta = d.get("eta", 0) or 0
                pct = (downloaded / total * 100) if total else 0
                msg = {
                    "type": "progress",
                    "percent": round(pct, 1),
                    "downloaded": downloaded,
                    "total": total,
                    "speed": speed,
                    "eta": eta,
                }
            elif status == "finished":
                msg = {"type": "finished", "filename": d.get("filename", "")}
            else:
                return

            job_status[job_id] = msg
            ws = ws_connections.get(job_id)
            if ws is not None and loop is not None and not loop.is_closed():
                try:
                    loop.call_soon_threadsafe(_ws_send, ws, msg)
                except Exception:
                    pass
        except Exception:
            pass

    opts = {
        "format": fmt_sel,
        "outtmpl": output_tmpl,
        "postprocessors": postprocessors,
        "merge_output_format": merge_output_format,
        "progress_hooks": [progress_hook],
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "retries": 3,
        "fragment_retries": 3,
        "concurrent_fragment_downloads": 4,
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        },
    }

    cookie_file = get_cookie_file()
    if cookie_file:
        opts["cookiefile"] = cookie_file

    return opts


def _ws_send(ws: WebSocket, msg: dict):
    try:
        asyncio.ensure_future(ws.send_json(msg))
    except Exception:
        pass


async def run_download(job_id: str, url: str, quality: str, fmt: str):
    loop = asyncio.get_running_loop()
    opts = build_ydl_opts(quality, fmt, job_id, loop)

    async def send(msg: dict):
        job_status[job_id] = msg
        ws = ws_connections.get(job_id)
        if ws is not None:
            try:
                await ws.send_json(msg)
            except Exception:
                pass

    await send({"type": "status", "message": "กำลังวิเคราะห์ลิงก์..."})

    try:
        def _download():
            with yt_dlp.YoutubeDL(opts) as ydl:
                return ydl.download([url])

        await send({"type": "status", "message": "กำลังดาวน์โหลด..."})
        await loop.run_in_executor(None, _download)

        files = sorted(
            DOWNLOAD_DIR.glob(f"{job_id}_*"),
            key=lambda f: f.stat().st_mtime,
            reverse=True,
        )
        if not files:
            await send({"type": "error", "message": "ไม่พบไฟล์หลังดาวน์โหลด"})
            return

        filepath = files[0]
        try:
            os.utime(filepath, None)
        except Exception:
            pass

        filesize = filepath.stat().st_size
        filename = filepath.name[len(job_id) + 1:]

        await send({
            "type": "complete",
            "job_id": job_id,
            "filename": filename,
            "filesize": filesize,
            "download_url": f"/download/{job_id}",
        })

    except yt_dlp.utils.DownloadError as e:
        raw = str(e)
        await send({
            "type": "error",
            "message": translate_ydl_error(raw),
            "needs_cookies": is_cookie_error(raw),
        })
    except Exception as e:
        raw = str(e)
        await send({
            "type": "error",
            "message": translate_ydl_error(raw),
            "needs_cookies": is_cookie_error(raw),
        })


# ─── Instagram / Bulk Download via gallery-dl ────────────────────────────────
def _run_gallery_dl_list(url: str, limit: int) -> List[dict]:
    """Use gallery-dl to list posts from an Instagram profile (metadata only)."""
    job_dir = DOWNLOAD_DIR / f"_meta_{uuid.uuid4().hex[:8]}"
    job_dir.mkdir(exist_ok=True)

    cmd = [
        GALLERY_DL_BIN,
        "--range", f"1-{limit}",
        "--dump-json",
        url,
    ]

    cookie_file = get_cookie_file()
    if cookie_file:
        cmd.insert(1, "--cookies")
        cmd.insert(2, cookie_file)

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=120,
        cwd=str(job_dir),
    )

    # Clean up temp dir
    shutil.rmtree(job_dir, ignore_errors=True)

    posts = []
    for line in result.stdout.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
            if isinstance(data, list) and len(data) >= 3:
                # gallery-dl JSON format: [category_id, metadata_dict, ...]
                # or [[directory_info], [url, metadata]]
                meta = data[1] if isinstance(data[1], dict) else {}
                url_val = data[0] if isinstance(data[0], str) and data[0].startswith("http") else ""
                posts.append({
                    "url": url_val or meta.get("url", ""),
                    "shortcode": meta.get("shortcode", ""),
                    "typename": meta.get("typename", meta.get("_type", "")),
                    "caption": str(meta.get("description", meta.get("caption", "")))[:120],
                    "timestamp": meta.get("date", meta.get("timestamp", "")),
                    "thumbnail": meta.get("display_url", ""),
                })
            elif isinstance(data, dict):
                posts.append({
                    "url": data.get("url", ""),
                    "shortcode": data.get("shortcode", ""),
                    "typename": data.get("typename", data.get("_type", "")),
                    "caption": str(data.get("description", data.get("caption", "")))[:120],
                    "timestamp": data.get("date", data.get("timestamp", "")),
                    "thumbnail": data.get("display_url", ""),
                })
        except json.JSONDecodeError:
            continue

    return posts


async def run_bulk_download(job_id: str, url: str, limit: int, media_type: str):
    """Download posts from an Instagram profile and package as ZIP."""
    loop = asyncio.get_running_loop()

    async def send(msg: dict):
        job_status[job_id] = msg
        ws = ws_connections.get(job_id)
        if ws is not None:
            try:
                await ws.send_json(msg)
            except Exception:
                pass

    await send({
        "type": "bulk_status",
        "message": "กำลังเตรียมดาวน์โหลดจากโปรไฟล์...",
        "current": 0,
        "total": limit,
    })

    # Create a dedicated directory for this bulk job
    bulk_dir = DOWNLOAD_DIR / f"bulk_{job_id}"
    bulk_dir.mkdir(exist_ok=True)

    try:
        # Build gallery-dl command
        cmd = [
            GALLERY_DL_BIN,
            "--range", f"1-{limit}",
            "--directory", str(bulk_dir),
            "--filename", "{num:>03}_{filename}.{extension}",
            url,
        ]

        cookie_file = get_cookie_file()
        if cookie_file:
            cmd.insert(1, "--cookies")
            cmd.insert(2, cookie_file)

        # Filter by media type
        if media_type == "video":
            cmd.extend(["--filter", "extension in ('mp4', 'webm', 'mov')"])
        elif media_type == "image":
            cmd.extend(["--filter", "extension in ('jpg', 'jpeg', 'png', 'webp')"])

        await send({
            "type": "bulk_status",
            "message": f"กำลังดาวน์โหลด {limit} รายการจากโปรไฟล์...",
            "current": 0,
            "total": limit,
        })

        # Run gallery-dl in a subprocess with progress monitoring
        def _run_download():
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                cwd=str(DOWNLOAD_DIR),
            )

            downloaded_count = 0
            for line in proc.stdout:
                line = line.strip()
                if not line:
                    continue
                # gallery-dl prints the downloaded file path on each line
                if bulk_dir.name in line or line.startswith("/") or line.startswith("#"):
                    downloaded_count += 1
                    # Update progress from the download thread
                    pct = (downloaded_count / limit) * 100
                    msg = {
                        "type": "bulk_progress",
                        "current": downloaded_count,
                        "total": limit,
                        "percent": round(min(pct, 100), 1),
                        "message": f"กำลังดาวน์โหลดรายการที่ {downloaded_count}/{limit}...",
                    }
                    job_status[job_id] = msg
                    ws = ws_connections.get(job_id)
                    if ws is not None and loop is not None and not loop.is_closed():
                        try:
                            loop.call_soon_threadsafe(_ws_send, ws, msg)
                        except Exception:
                            pass

            proc.wait()
            return proc.returncode

        return_code = await loop.run_in_executor(None, _run_download)

        # Count actual downloaded files
        downloaded_files = [
            f for f in bulk_dir.iterdir()
            if f.is_file() and not f.name.startswith(".")
        ]

        if not downloaded_files:
            # If gallery-dl failed, try yt-dlp as fallback for the platform
            await send({
                "type": "bulk_status",
                "message": "gallery-dl ไม่พบไฟล์ กำลังลองด้วย yt-dlp...",
                "current": 0,
                "total": limit,
            })

            ydl_opts = {
                "format": "best",
                "outtmpl": str(bulk_dir / "%(autonumber)03d_%(title).60s.%(ext)s"),
                "quiet": True,
                "no_warnings": True,
                "playlistend": limit,
                "http_headers": {
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"
                    )
                },
            }

            cookie_file = get_cookie_file()
            if cookie_file:
                ydl_opts["cookiefile"] = cookie_file

            def _ydl_download():
                try:
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        ydl.download([url])
                except Exception:
                    pass

            await loop.run_in_executor(None, _ydl_download)

            downloaded_files = [
                f for f in bulk_dir.iterdir()
                if f.is_file() and not f.name.startswith(".")
            ]

        if not downloaded_files:
            platform = detect_platform(url)
            if platform == "Instagram":
                await send({
                    "type": "error",
                    "message": (
                        "ไม่พบไฟล์จากโปรไฟล์นี้ — Instagram ต้องการ Cookies เพื่อเข้าถึงโปรไฟล์ "
                        "กรุณาอัปโหลดไฟล์ cookies.txt จากเบราว์เซอร์ที่ล็อกอิน Instagram อยู่"
                    ),
                })
            else:
                await send({
                    "type": "error",
                    "message": "ไม่พบไฟล์จากโปรไฟล์นี้ กรุณาตรวจสอบลิงก์และลองใหม่",
                })
            shutil.rmtree(bulk_dir, ignore_errors=True)
            return

        await send({
            "type": "bulk_status",
            "message": f"กำลังรวมไฟล์ {len(downloaded_files)} รายการเป็น ZIP...",
            "current": len(downloaded_files),
            "total": len(downloaded_files),
        })

        # Create ZIP file
        # Extract username from URL for naming
        username_match = re.search(r"(?:instagram\.com|tiktok\.com)/@?([^/?#]+)", url)
        username = username_match.group(1) if username_match else "profile"
        zip_filename = f"{job_id}_{username}_bulk_{len(downloaded_files)}files.zip"
        zip_path = DOWNLOAD_DIR / zip_filename

        def _create_zip():
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for f in sorted(downloaded_files, key=lambda x: x.name):
                    zf.write(f, arcname=f.name)

        await loop.run_in_executor(None, _create_zip)

        # Touch the zip so cleanup doesn't delete it immediately
        os.utime(zip_path, None)

        # Clean up the temp bulk directory
        shutil.rmtree(bulk_dir, ignore_errors=True)

        filesize = zip_path.stat().st_size

        await send({
            "type": "complete",
            "job_id": job_id,
            "filename": f"{username}_bulk_{len(downloaded_files)}files.zip",
            "filesize": filesize,
            "download_url": f"/download/{job_id}",
            "file_count": len(downloaded_files),
            "is_bulk": True,
        })

    except subprocess.TimeoutExpired:
        shutil.rmtree(bulk_dir, ignore_errors=True)
        await send({
            "type": "error",
            "message": "การดาวน์โหลดหมดเวลา กรุณาลดจำนวนรายการและลองใหม่",
        })
    except Exception as e:
        shutil.rmtree(bulk_dir, ignore_errors=True)
        await send({
            "type": "error",
            "message": f"เกิดข้อผิดพลาดในการดาวน์โหลด: {str(e)[:200]}",
        })


# ─── Cleanup ─────────────────────────────────────────────────────────────────
def cleanup_old_files():
    now = time.time()
    for f in DOWNLOAD_DIR.iterdir():
        if f.is_file() and (now - f.stat().st_mtime) > CLEANUP_AGE_SECONDS:
            try:
                f.unlink()
            except Exception:
                pass
        # Clean up old bulk directories
        if f.is_dir() and f.name.startswith("bulk_") and (now - f.stat().st_mtime) > CLEANUP_AGE_SECONDS:
            try:
                shutil.rmtree(f, ignore_errors=True)
            except Exception:
                pass

    for jid in list(job_created.keys()):
        if now - job_created[jid] > JOB_RETENTION_SECONDS:
            job_created.pop(jid, None)
            job_status.pop(jid, None)


async def periodic_cleanup():
    while True:
        await asyncio.sleep(300)
        try:
            await asyncio.get_running_loop().run_in_executor(None, cleanup_old_files)
        except Exception:
            pass


# ─── Routes ──────────────────────────────────────────────────────────────────
@app.get("/")
async def serve_index():
    return FileResponse("static/index.html")


@app.post("/api/info")
async def get_video_info(req: InfoRequest):
    """Fetch video metadata (single video or profile detection)."""
    cleanup_old_files()

    platform = detect_platform(req.url)
    profile_mode = is_profile_url(req.url)

    if profile_mode:
        # For profile URLs, return profile-level info
        username_match = re.search(
            r"(?:instagram\.com|tiktok\.com)/@?([^/?#]+)", req.url
        )
        if not username_match:
            username_match = re.search(r"youtube\.com/(@[^/?#]+)", req.url)

        username = username_match.group(1) if username_match else "profile"

        return {
            "title": f"โปรไฟล์: {username}",
            "thumbnail": "",
            "duration": 0,
            "uploader": username,
            "platform": platform,
            "view_count": 0,
            "available_heights": [],
            "has_audio": False,
            "is_profile": True,
            "username": username,
        }

    # Single video — use yt-dlp
    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        },
    }

    cookie_file = get_cookie_file()
    if cookie_file:
        opts["cookiefile"] = cookie_file

    try:
        loop = asyncio.get_event_loop()

        def _info():
            with yt_dlp.YoutubeDL(opts) as ydl:
                return ydl.extract_info(req.url, download=False)

        info = await loop.run_in_executor(None, _info)

        formats = info.get("formats", [])
        heights = sorted(
            {f.get("height") for f in formats if f.get("height")},
            reverse=True,
        )

        return {
            "title": info.get("title", ""),
            "thumbnail": info.get("thumbnail", ""),
            "duration": info.get("duration", 0),
            "uploader": info.get("uploader", ""),
            "platform": platform,
            "view_count": info.get("view_count", 0),
            "available_heights": heights[:8],
            "has_audio": any(f.get("acodec", "none") != "none" for f in formats),
            "is_profile": False,
        }
    except Exception as e:
        raw = str(e)
        return JSONResponse(
            status_code=400,
            content={
                "detail": translate_ydl_error(raw),
                "needs_cookies": is_cookie_error(raw),
            },
        )


@app.post("/api/download/start")
async def start_download(req: DownloadRequest, background_tasks: BackgroundTasks):
    cleanup_old_files()
    job_id = uuid.uuid4().hex
    job_status[job_id] = {"type": "queued"}
    job_created[job_id] = time.time()
    background_tasks.add_task(run_download, job_id, req.url, req.quality, req.format)
    return {"job_id": job_id}


@app.post("/api/bulk/start")
async def start_bulk_download(req: BulkDownloadRequest, background_tasks: BackgroundTasks):
    """Start a bulk profile download job."""
    cleanup_old_files()

    # Cap limit to 50 for safety
    limit = min(max(req.limit, 1), 50)

    job_id = uuid.uuid4().hex
    job_status[job_id] = {"type": "queued"}
    job_created[job_id] = time.time()
    background_tasks.add_task(run_bulk_download, job_id, req.url, limit, req.media_type)
    return {"job_id": job_id}


@app.get("/api/download/status/{job_id}")
async def get_status(job_id: str):
    return job_status.get(job_id, {"type": "not_found"})


@app.get("/api/cookies/status")
async def cookies_status():
    """Check if a cookies.txt file is configured."""
    cookie_file = get_cookie_file()
    return {
        "has_cookies": cookie_file is not None,
        "filename": "cookies.txt" if cookie_file else None,
    }


@app.post("/api/cookies/upload")
async def upload_cookies(file: UploadFile = File(...)):
    """Upload a Netscape-format cookies.txt file."""
    if not file.filename.endswith(".txt"):
        raise HTTPException(status_code=400, detail="กรุณาอัปโหลดไฟล์ .txt เท่านั้น")

    content = await file.read()
    if len(content) > 1_000_000:  # 1MB max
        raise HTTPException(status_code=400, detail="ไฟล์ใหญ่เกินไป (สูงสุด 1MB)")

    cookie_path = COOKIE_DIR / "cookies.txt"
    async with aiofiles.open(cookie_path, "wb") as f:
        await f.write(content)

    return {"status": "ok", "message": "อัปโหลด cookies.txt สำเร็จ"}


@app.delete("/api/cookies")
async def delete_cookies():
    """Remove the stored cookies.txt file."""
    cookie_path = COOKIE_DIR / "cookies.txt"
    if cookie_path.exists():
        cookie_path.unlink()
    return {"status": "ok", "message": "ลบ cookies.txt แล้ว"}


@app.websocket("/ws/{job_id}")
async def websocket_endpoint(websocket: WebSocket, job_id: str):
    await websocket.accept()
    ws_connections[job_id] = websocket

    if job_id in job_status:
        await websocket.send_json(job_status[job_id])

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        ws_connections.pop(job_id, None)


@app.get("/download/{job_id}")
async def serve_file(job_id: str):
    files = sorted(
        DOWNLOAD_DIR.glob(f"{job_id}_*"),
        key=lambda f: f.stat().st_mtime,
        reverse=True,
    )
    if not files:
        raise HTTPException(status_code=404, detail="File not found or expired")

    filepath = files[0]
    filename = filepath.name[len(job_id) + 1:]

    return FileResponse(
        path=str(filepath),
        filename=filename,
        media_type="application/octet-stream",
    )


# ─── Static files (must be LAST) ─────────────────────────────────────────────
app.mount("/static", StaticFiles(directory="static"), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
