import hashlib
import socket
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from fastapi.responses import Response

from peoplepulse_common.errors import bad_request, not_found
from peoplepulse_common.settings import Settings

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".png", ".jpg", ".jpeg", ".csv", ".md", ".xlsx"}


async def save_upload(upload: UploadFile, settings: Settings, folder: str) -> dict:
    filename = Path(upload.filename or "upload.bin").name
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise bad_request("Upload a PDF, DOCX, TXT, MD, CSV, PNG, or JPEG file")
    data = await upload.read()
    limit = settings.max_upload_mb * 1024 * 1024
    if not data:
        raise bad_request("The uploaded file is empty")
    if len(data) > limit:
        raise bad_request(f"Files must be {settings.max_upload_mb} MB or smaller")
    scan_status = await scan_bytes(settings, data)
    if scan_status == "infected":
        raise bad_request("The file was rejected by malware scanning")
    key = f"{folder}/{uuid4()}{extension}"
    path = resolve_storage_path(settings, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {
        "file_name": filename,
        "storage_key": key,
        "content_type": upload.content_type,
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "scan_status": scan_status,
        "data": data,
    }


def resolve_storage_path(settings: Settings, key: str) -> Path:
    root = Path(settings.upload_dir).resolve()
    path = (root / key).resolve()
    if root != path and root not in path.parents:
        raise bad_request("Invalid storage path")
    return path


def read_storage(settings: Settings, key: str) -> bytes:
    return resolve_storage_path(settings, key).read_bytes()


def file_response(data: bytes, filename: str, content_type: str | None, *, download: bool = False) -> Response:
    safe = (filename or "document").replace('"', "").replace("\n", " ")
    disposition = "attachment" if download else "inline"
    return Response(
        content=data,
        media_type=content_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'{disposition}; filename="{safe}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=60",
        },
    )


def stored_file_response(settings: Settings, key: str, filename: str, content_type: str | None, *, download: bool = False) -> Response:
    try:
        data = read_storage(settings, key)
    except FileNotFoundError as exc:
        raise not_found("The file is no longer on disk. Upload it again.") from exc
    return file_response(data, filename, content_type, download=download)


async def scan_bytes(settings: Settings, data: bytes) -> str:
    if not settings.clamav_host:
        return "skipped"
    try:
        with socket.create_connection((settings.clamav_host, settings.clamav_port), timeout=5) as sock:
            sock.sendall(b"zINSTREAM\0")
            view = memoryview(data)
            chunk_size = 1024 * 64
            for offset in range(0, len(view), chunk_size):
                chunk = view[offset : offset + chunk_size]
                sock.sendall(len(chunk).to_bytes(4, "big") + chunk.tobytes())
            sock.sendall((0).to_bytes(4, "big"))
            response = sock.recv(4096).decode("utf-8", errors="replace")
    except OSError as exc:
        raise bad_request("Malware scanning is configured but the scanner is unavailable") from exc
    if "FOUND" in response:
        return "infected"
    return "clean"
