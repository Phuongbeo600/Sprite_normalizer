"""
Module: backend.services.model_manager_service
Mục đích: Quản lý vòng đời, tải xuống (hỗ trợ tạm dừng/tiếp tục), kiểm tra tính toàn vẹn SHA-256,
xóa và thay đổi thư mục lưu trữ cho các gói model AI Local (Prompt Enhancer, Chatbot RAG, Dịch thuật Offline).
Ai gọi nó: `backend.api.v1.models`.
Tại sao tồn tại: Tách biệt hoàn toàn nghiệp vụ quản lý tệp model cục bộ khỏi tầng router Web và runtime suy luận.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Hệ thống, Tệp, Băm & Luồng)
# ========================================================
# dataclasses: Lưu trữ trạng thái tải xuống theo thời gian thực của từng model
from dataclasses import dataclass, field
# hashlib: Kiểm tra mã băm SHA-256 xác minh tính toàn vẹn tệp model
import hashlib
# json: Đọc tệp khai báo danh sách model `models_manifest.json`
import json
# logging: Ghi nhận sự kiện tải xuống, xác minh và lỗi I/O
import logging
# os, shutil: Kiểm tra quyền ghi, dung lượng ổ đĩa trống và thao tác tệp an toàn
import os
import shutil
# pathlib: Xử lý đường dẫn tệp model đa nền tảng
from pathlib import Path
# threading: Quản lý luồng tải nền, khóa đồng bộ và tín hiệu hủy tải
import threading
# time: Tính tốc độ tải (MB/s)
import time
# typing: Khai báo kiểu dữ liệu
from typing import Any, Dict, List, Optional, Tuple
# zipfile: Giải nén an toàn gói runtime llama.cpp khi còn thiếu
import zipfile

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
# ========================================================
# psutil: Đọc thông số RAM hệ thống cảnh báo tài nguyên
import psutil
# requests: Tải tệp model theo luồng với hỗ trợ HTTP Range (tiếp tục tải gián đoạn)
import requests

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Đường dẫn & Runtime AI Local)
# ========================================================
# app_paths: Quản lý đường dẫn manifest, thư mục model, llama-server và cấu hình bền vững config.json
from backend.app_paths import (
    get_llama_server_exe,
    get_models_dir,
    get_models_manifest_path,
    resolve_model_path,
    save_user_config,
)
# AiRuntimeManager: Kiểm tra model có đang được sử dụng hay không trước khi xóa/di chuyển
from backend.services.ai_runtime_manager import AiRuntimeManager

# ========================================================
# 4. CẤU HÌNH & HẰNG SỐ QUẢN LÝ MODEL (Constants)
# ========================================================
logger = logging.getLogger(__name__)
DOWNLOAD_CHUNK_BYTES = 1024 * 1024  # Đọc ghi từng khối 1 MB khi tải tệp lớn
HASH_CHUNK_BYTES = 4 * 1024 * 1024  # Đọc từng khối 4 MB khi tính SHA-256
DOWNLOAD_TIMEOUT = (15, 60)


class ModelManagerError(RuntimeError):
    """Ngoại lệ nghiệp vụ chuẩn hóa cho phân hệ quản lý model (kèm mã trạng thái HTTP)."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass
class _DownloadTaskState:
    """Trạng thái tải xuống tại bộ nhớ cho một mã model cụ thể."""

    status: str = "idle"  # idle | downloading | verifying | installed | cancelled | error
    downloaded_bytes: int = 0
    total_bytes: int = 0
    speed_mbps: float = 0.0
    error: str = ""
    cancel_event: threading.Event = field(default_factory=threading.Event)
    thread: Optional[threading.Thread] = None


def _compute_sha256(file_path: Path) -> str:
    """Tính mã băm SHA-256 theo luồng cho tệp dung lượng lớn mà không chiếm RAM."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest().lower()


def _is_valid_gguf(file_path: Path) -> bool:
    """Kiểm tra nhanh 4 byte đầu của tệp trọng số có đúng chuẩn GGUF hay không."""
    try:
        with file_path.open("rb") as handle:
            return handle.read(4) == b"GGUF"
    except OSError:
        return False


def _get_argos_packages_dir() -> Path:
    """Xác định thư mục cài đặt gói dịch Argos Translate mặc định trên máy người dùng."""
    try:
        import argostranslate.settings as argos_settings
        return Path(argos_settings.package_data_dir)
    except Exception:
        return Path.home() / ".local" / "share" / "argos-translate" / "packages"


class ModelManagerService:
    """
    Dịch vụ trung tâm quản lý danh mục, trạng thái, tải/hủy/tiếp tục, xác minh toàn vẹn,
    xóa và đổi thư mục lưu trữ cho các mô hình AI Local.
    """

    _lock = threading.RLock()
    _tasks: Dict[str, _DownloadTaskState] = {}

    @classmethod
    def _load_manifest_payload(cls) -> Dict[str, Any]:
        """Đọc toàn bộ cấu trúc từ `backend/config/models_manifest.json` (runtime, packs, models)."""
        manifest_path = get_models_manifest_path()
        if not manifest_path.is_file():
            raise ModelManagerError(
                f"Không tìm thấy tệp cấu hình danh sách model tại: {manifest_path}",
                status_code=500,
            )
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ModelManagerError(f"Tệp models_manifest.json không hợp lệ: {exc}", status_code=500) from exc
        return payload if isinstance(payload, dict) else {}

    @classmethod
    def _load_manifest(cls) -> List[Dict[str, Any]]:
        """Đọc danh sách model từ `backend/config/models_manifest.json`."""
        models = cls._load_manifest_payload().get("models", [])
        return models if isinstance(models, list) else []

    @classmethod
    def _get_runtime_spec(cls) -> Dict[str, Any]:
        """Đọc cấu hình runtime llama.cpp trong manifest."""
        runtime = cls._load_manifest_payload().get("runtime")
        return runtime if isinstance(runtime, dict) else {}

    @classmethod
    def _get_packs_spec(cls) -> List[Dict[str, Any]]:
        """Đọc danh sách 3 gói chức năng (packs) trong manifest."""
        packs = cls._load_manifest_payload().get("packs", [])
        return packs if isinstance(packs, list) else []

    @classmethod
    def _get_pack_entry(cls, pack_id: str) -> Dict[str, Any]:
        """Tìm định nghĩa một gói chức năng theo mã định danh."""
        for pack in cls._get_packs_spec():
            if pack.get("id") == pack_id:
                return pack
        raise ModelManagerError(f"Không tìm thấy gói AI với mã '{pack_id}'.", status_code=404)

    @classmethod
    def _get_entry(cls, model_id: str) -> Dict[str, Any]:
        """Tìm thông tin một model theo mã định danh trong manifest."""
        for entry in cls._load_manifest():
            if entry.get("id") == model_id:
                return entry
        raise ModelManagerError(f"Không tìm thấy model với mã '{model_id}'.", status_code=404)

    @classmethod
    def _get_task(cls, model_id: str) -> _DownloadTaskState:
        """Lấy hoặc khởi tạo bản ghi trạng thái tải xuống cho model."""
        with cls._lock:
            task = cls._tasks.get(model_id)
            if task is None:
                task = _DownloadTaskState()
                cls._tasks[model_id] = task
            return task

    @classmethod
    def _target_file_path(cls, entry: Dict[str, Any]) -> Path:
        """Đường dẫn đích theo cấu trúc thư mục con chuẩn (`prompt_enhancer/`, `rag_chatbot/llm/`, `rag_chatbot/embedding/`)."""
        models_dir = get_models_dir()
        subpath = (entry.get("subpath") or "").strip().replace("\\", "/").lstrip("/")
        if subpath:
            return models_dir / subpath
        if entry.get("kind") == "argos_translation":
            return models_dir / "translation" / entry["filename"]
        return models_dir / entry["filename"]

    @classmethod
    def _resolve_existing_path(cls, entry: Dict[str, Any]) -> Tuple[Optional[Path], int]:
        """
        Tự động nhận diện model đã tồn tại sẵn (trong thư mục người dùng, thư mục dev hoặc cache Argos)
        để tái sử dụng mà không bắt người dùng tải lại.
        """
        if entry.get("kind") == "argos_translation":
            argos_dir = _get_argos_packages_dir()
            pairs = entry.get("argos_pairs") or ["en_vi", "vi_en"]
            if argos_dir.is_dir():
                matched_dirs = [
                    p for p in argos_dir.iterdir()
                    if p.is_dir() and any(f"translate-{pair}" in p.name for pair in pairs)
                ]
                if len(matched_dirs) >= len(pairs):
                    total_sz = sum(f.stat().st_size for d in matched_dirs for f in d.rglob("*") if f.is_file())
                    return argos_dir, total_sz
            local_target = cls._target_file_path(entry)
            if local_target.is_file() and local_target.stat().st_size > 0:
                return local_target, local_target.stat().st_size
            return None, 0

        resolved = resolve_model_path(
            entry.get("dev_relative_path", ""),
            entry["filename"],
            env_var=entry.get("env_var", ""),
        )
        if resolved.is_file() and resolved.stat().st_size > 0:
            return resolved, resolved.stat().st_size
        return None, 0

    @classmethod
    def _is_model_in_use(cls, entry: Dict[str, Any]) -> bool:
        """Kiểm tra model có đang được nạp/sử dụng bởi AiRuntimeManager hay không."""
        slot_id = entry.get("slot_id")
        if slot_id:
            return AiRuntimeManager.is_slot_in_use(slot_id)
        return False

    @classmethod
    def _has_active_download(cls) -> bool:
        """Kiểm tra có tiến trình tải/xác minh model nào đang chạy nền hay không."""
        with cls._lock:
            return any(t.status in ("downloading", "verifying") for t in cls._tasks.values())

    @classmethod
    def get_system_resources(cls) -> Dict[str, Any]:
        """Thu thập thông số RAM và dung lượng ổ đĩa trống tại thư mục lưu model hiện tại."""
        models_dir = get_models_dir()
        models_dir.mkdir(parents=True, exist_ok=True)
        vm = psutil.virtual_memory()
        disk = shutil.disk_usage(models_dir)
        return {
            "models_dir": str(models_dir),
            "ram_total_mb": round(vm.total / (1024 * 1024), 1),
            "ram_available_mb": round(vm.available / (1024 * 1024), 1),
            "ram_used_percent": round(float(vm.percent), 1),
            "disk_total_gb": round(disk.total / (1024 ** 3), 2),
            "disk_free_gb": round(disk.free / (1024 ** 3), 2),
            "disk_free_bytes": int(disk.free),
        }

    @classmethod
    def _build_model_item(cls, entry: Dict[str, Any], resources: Dict[str, Any]) -> Dict[str, Any]:
        """Tổng hợp đầy đủ trạng thái cài đặt, tiến trình tải, đang dùng và cảnh báo tài nguyên cho 1 model."""
        model_id = entry["id"]
        existing_path, existing_size = cls._resolve_existing_path(entry)
        target_path = cls._target_file_path(entry)
        part_path = target_path.with_name(target_path.name + ".part")
        partial_bytes = part_path.stat().st_size if part_path.is_file() else 0
        in_use = cls._is_model_in_use(entry)

        with cls._lock:
            task = cls._get_task(model_id)
            task_status = task.status
            downloaded_bytes = task.downloaded_bytes
            total_bytes = task.total_bytes or int(entry.get("size_bytes", 0))
            speed_mbps = task.speed_mbps
            error_msg = task.error

        installed = existing_path is not None
        if task_status in ("downloading", "verifying"):
            status = task_status
        elif installed:
            status = "in_use" if in_use else "installed"
            downloaded_bytes = existing_size
            total_bytes = existing_size or total_bytes
        elif partial_bytes > 0:
            status = "paused" if task_status in ("idle", "cancelled", "error") else task_status
            downloaded_bytes = partial_bytes
        elif task_status == "error":
            status = "error"
        else:
            status = "not_installed"
            downloaded_bytes = 0

        percent = round(min(100.0, (downloaded_bytes / total_bytes) * 100.0), 1) if total_bytes > 0 else 0.0

        warnings: List[str] = []
        min_ram_mb = int(entry.get("min_ram_mb", 0))
        if min_ram_mb > 0 and resources["ram_total_mb"] < min_ram_mb:
            warnings.append(
                f"RAM tổng ({resources['ram_total_mb'] / 1024:.1f} GB) thấp hơn mức khuyến nghị ({min_ram_mb / 1024:.1f} GB)."
            )
        elif min_ram_mb > 0 and resources["ram_available_mb"] < min_ram_mb:
            warnings.append(
                f"RAM trống hiện tại ({resources['ram_available_mb'] / 1024:.1f} GB) có thể chưa đủ khi nạp đồng thời nhiều model."
            )
        needed_disk = max(0, int(entry.get("size_bytes", 0)) - partial_bytes)
        if not installed and resources["disk_free_bytes"] < needed_disk + (512 * 1024 * 1024):
            warnings.append(
                f"Dung lượng ổ đĩa trống ({resources['disk_free_gb']:.1f} GB) có thể không đủ để tải tệp này."
            )

        return {
            "id": model_id,
            "group": entry.get("group", "other"),
            "group_label": entry.get("group_label", "AI Local"),
            "display_name": entry.get("display_name", model_id),
            "description": entry.get("description", ""),
            "feature_dependency": entry.get("feature_dependency", ""),
            "kind": entry.get("kind", "gguf"),
            "slot_id": entry.get("slot_id"),
            "filename": entry.get("filename", ""),
            "installed": installed,
            "in_use": in_use,
            "status": status,
            "can_resume": (not installed) and partial_bytes > 0 and status not in ("downloading", "verifying"),
            "installed_path": str(existing_path) if existing_path else None,
            "size_bytes": int(entry.get("size_bytes", 0)),
            "installed_size_bytes": existing_size,
            "downloaded_bytes": downloaded_bytes,
            "total_bytes": total_bytes,
            "percent": 100.0 if installed and status not in ("downloading", "verifying") else percent,
            "speed_mbps": speed_mbps if status == "downloading" else 0.0,
            "min_ram_mb": min_ram_mb,
            "sha256_expected": entry.get("sha256", ""),
            "warnings": warnings,
            "error": error_msg if status == "error" else "",
        }

    @classmethod
    def _get_runtime_status(cls) -> Dict[str, Any]:
        """Kiểm tra trạng thái runtime `llama-server.exe` + các DLL cốt lõi trong `tools/llama-cpp/`."""
        spec = cls._get_runtime_spec()
        exe_path = get_llama_server_exe()
        runtime_dir = exe_path.parent
        required_files = spec.get("required_files") or [exe_path.name]
        missing_files = [name for name in required_files if not (runtime_dir / name).is_file()]
        installed = exe_path.is_file() and len(missing_files) == 0

        runtime_id = spec.get("id", "llama_cpp_runtime")
        with cls._lock:
            task = cls._get_task(runtime_id)
            task_status = task.status
            downloaded_bytes = task.downloaded_bytes
            total_bytes = task.total_bytes
            speed_mbps = task.speed_mbps
            error_msg = task.error

        if task_status in ("downloading", "verifying"):
            status = task_status
        elif installed:
            status = "installed"
        elif task_status == "error":
            status = "error"
        else:
            status = "not_installed"

        percent = round(min(100.0, (downloaded_bytes / total_bytes) * 100.0), 1) if total_bytes > 0 else (100.0 if installed else 0.0)
        return {
            "id": runtime_id,
            "display_name": spec.get("display_name", "Runtime AI Local (llama-server)"),
            "installed": installed,
            "status": status,
            "path": str(exe_path),
            "missing_files": missing_files,
            "downloaded_bytes": downloaded_bytes,
            "total_bytes": total_bytes,
            "percent": 100.0 if installed and status == "installed" else percent,
            "speed_mbps": speed_mbps if status == "downloading" else 0.0,
            "error": error_msg if status == "error" else "",
        }

    @classmethod
    def _ensure_runtime_installed(cls, parent_cancel_event: threading.Event) -> None:
        """
        Tự động kiểm tra, tải và giải nén gói runtime `llama.cpp` vào `tools/llama-cpp/` nếu còn thiếu.
        Không thay thế phiên bản nếu nguồn tải chưa sẵn sàng; ném lỗi rõ nghĩa hướng dẫn kiểm tra nguồn.
        """
        runtime_status = cls._get_runtime_status()
        if runtime_status["installed"]:
            return

        spec = cls._get_runtime_spec()
        download_url = (spec.get("download_url") or "").strip()
        if not download_url:
            raise ModelManagerError(
                "Thiếu nguồn tải runtime llama.cpp trong models_manifest.json. "
                "Vui lòng bổ sung tệp nén llama-cpp-win-x64.zip vào kho phân phối.",
                status_code=503,
            )

        runtime_id = spec.get("id", "llama_cpp_runtime")
        with cls._lock:
            rt_task = cls._get_task(runtime_id)
            rt_task.status = "downloading"
            rt_task.error = ""
            rt_task.speed_mbps = 0.0
            rt_task.cancel_event = parent_cancel_event

        target_dir = get_llama_server_exe().parent
        target_dir.mkdir(parents=True, exist_ok=True)
        archive_path = target_dir / (spec.get("archive_filename") or "llama-cpp-win-x64.zip")

        try:
            cls._download_single_file(
                url=download_url,
                dest_path=archive_path,
                expected_sha256=spec.get("sha256", ""),
                is_gguf=False,
                task=rt_task,
            )
            if parent_cancel_event.is_set():
                with cls._lock:
                    rt_task.status = "cancelled"
                    rt_task.speed_mbps = 0.0
                return

            # Giải nén an toàn (chống Zip Slip), giữ nguyên cấu trúc tệp trong tools/llama-cpp/
            resolved_root = target_dir.resolve()
            with zipfile.ZipFile(archive_path, "r") as zf:
                for member in zf.infolist():
                    if member.is_dir():
                        continue
                    filename = Path(member.filename).name
                    if not filename:
                        continue
                    dest_file = (resolved_root / filename).resolve()
                    if not str(dest_file).startswith(str(resolved_root)):
                        continue
                    with zf.open(member, "r") as src, dest_file.open("wb") as dst:
                        shutil.copyfileobj(src, dst)
            archive_path.unlink(missing_ok=True)

            if not cls._get_runtime_status()["installed"]:
                raise ModelManagerError(
                    "Gói runtime llama.cpp sau khi giải nén vẫn thiếu llama-server.exe hoặc DLL bắt buộc.",
                    status_code=500,
                )
            with cls._lock:
                rt_task.status = "installed"
                rt_task.speed_mbps = 0.0
                rt_task.error = ""
        except Exception as exc:
            with cls._lock:
                rt_task.status = "error"
                rt_task.speed_mbps = 0.0
                rt_task.error = str(exc)
            raise

    @classmethod
    def _build_packs_summary(
        cls,
        items_by_id: Dict[str, Dict[str, Any]],
        runtime_status: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Tổng hợp 3 gói chức năng thân thiện với người dùng từ trạng thái từng model và runtime."""
        packs_out: List[Dict[str, Any]] = []
        for pack in cls._get_packs_spec():
            model_ids = [mid for mid in pack.get("model_ids", []) if mid in items_by_id]
            members = [items_by_id[mid] for mid in model_ids]
            requires_runtime = bool(pack.get("requires_runtime", False))

            total_size = sum(m["size_bytes"] for m in members)
            downloaded_bytes = sum(m["downloaded_bytes"] for m in members)
            total_bytes = sum(m["total_bytes"] or m["size_bytes"] for m in members)
            all_models_installed = bool(members) and all(m["installed"] for m in members)
            runtime_ready = (not requires_runtime) or runtime_status["installed"]
            installed = all_models_installed and runtime_ready
            in_use = any(m["in_use"] for m in members)
            is_downloading = any(m["status"] in ("downloading", "verifying") for m in members) or (
                requires_runtime and runtime_status["status"] in ("downloading", "verifying")
            )
            can_resume = (not installed) and (not is_downloading) and any(m["can_resume"] for m in members)
            active_speed = max((m["speed_mbps"] for m in members), default=0.0)
            if requires_runtime and runtime_status["status"] == "downloading":
                active_speed = max(active_speed, runtime_status["speed_mbps"])

            if is_downloading:
                status = "verifying" if any(m["status"] == "verifying" for m in members) else "downloading"
            elif installed:
                status = "in_use" if in_use else "installed"
            elif any(m["status"] == "error" for m in members) or (requires_runtime and runtime_status["status"] == "error"):
                status = "error"
            elif can_resume or any(m["installed"] for m in members):
                status = "paused"
            else:
                status = "not_installed"

            percent = 100.0 if installed else (
                round(min(100.0, (downloaded_bytes / total_bytes) * 100.0), 1) if total_bytes > 0 else 0.0
            )
            warnings: List[str] = []
            for m in members:
                for w in m.get("warnings", []):
                    if w not in warnings:
                        warnings.append(w)

            error_msg = next((m["error"] for m in members if m.get("error")), "")
            if not error_msg and requires_runtime and runtime_status.get("error"):
                error_msg = runtime_status["error"]

            packs_out.append({
                "id": pack["id"],
                "title": pack.get("title", pack["id"]),
                "description": pack.get("description", ""),
                "requires_runtime": requires_runtime,
                "runtime_ready": runtime_ready,
                "model_ids": model_ids,
                "installed": installed,
                "models_installed": all_models_installed,
                "in_use": in_use,
                "status": status,
                "can_resume": can_resume,
                "size_bytes": total_size,
                "downloaded_bytes": downloaded_bytes,
                "total_bytes": total_bytes,
                "percent": percent,
                "speed_mbps": active_speed if status == "downloading" else 0.0,
                "min_ram_mb": max((m["min_ram_mb"] for m in members), default=0),
                "warnings": warnings,
                "error": error_msg if status == "error" else "",
            })
        return packs_out

    @classmethod
    def list_models(cls) -> Dict[str, Any]:
        """Trả về toàn bộ danh sách model, gói chức năng, trạng thái runtime và tài nguyên hệ thống."""
        resources = cls.get_system_resources()
        items = [cls._build_model_item(entry, resources) for entry in cls._load_manifest()]
        items_by_id = {item["id"]: item for item in items}
        runtime_status = cls._get_runtime_status()
        packs = cls._build_packs_summary(items_by_id, runtime_status)
        installed_ids = {item["id"] for item in items if item["installed"]}
        runtime_ok = runtime_status["installed"]
        features = {
            "prompt_enhancer": {
                "available": runtime_ok and ("hunyuan_enhancer" in installed_ids),
                "missing_models": [] if "hunyuan_enhancer" in installed_ids else ["hunyuan_enhancer"],
                "missing_runtime": not runtime_ok,
            },
            "rag_chatbot": {
                "available": runtime_ok and {"qwen_chat", "bge_m3_embedding"}.issubset(installed_ids),
                "missing_models": [m for m in ("qwen_chat", "bge_m3_embedding") if m not in installed_ids],
                "missing_runtime": not runtime_ok,
            },
            "offline_translation": {
                "available": "offline_translation" in installed_ids,
                "missing_models": [] if "offline_translation" in installed_ids else ["offline_translation"],
                "missing_runtime": False,
            },
        }
        return {
            "system": resources,
            "runtime": runtime_status,
            "packs": packs,
            "has_active_download": cls._has_active_download(),
            "any_model_in_use": AiRuntimeManager.is_any_slot_in_use(),
            "features": features,
            "models": items,
        }

    @classmethod
    def start_download(cls, model_id: str) -> Dict[str, Any]:
        """Bắt đầu hoặc tiếp tục tải xuống tệp model trong luồng nền (hỗ trợ HTTP Range)."""
        entry = cls._get_entry(model_id)
        existing_path, _ = cls._resolve_existing_path(entry)
        if existing_path is not None:
            return cls._build_model_item(entry, cls.get_system_resources())

        with cls._lock:
            task = cls._get_task(model_id)
            if task.status in ("downloading", "verifying"):
                return cls._build_model_item(entry, cls.get_system_resources())

            task.status = "downloading"
            task.error = ""
            task.speed_mbps = 0.0
            task.total_bytes = int(entry.get("size_bytes", 0))
            task.cancel_event = threading.Event()
            worker = threading.Thread(
                target=cls._download_worker,
                args=(entry, task),
                name=f"model-download-{model_id}",
                daemon=True,
            )
            task.thread = worker
            worker.start()

        return cls._build_model_item(entry, cls.get_system_resources())

    @classmethod
    def _download_single_file(
        cls,
        url: str,
        dest_path: Path,
        expected_sha256: str,
        is_gguf: bool,
        task: _DownloadTaskState,
    ) -> None:
        """Tải một tệp với hỗ trợ nối tiếp (HTTP Range), kiểm tra SHA-256 và đổi tên nguyên tử."""
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        part_path = dest_path.with_name(dest_path.name + ".part")
        existing_bytes = part_path.stat().st_size if part_path.is_file() else 0

        headers: Dict[str, str] = {"User-Agent": "SpriteNormalizer-ModelManager/2.0"}
        if existing_bytes > 0:
            headers["Range"] = f"bytes={existing_bytes}-"

        with requests.get(url, headers=headers, stream=True, timeout=DOWNLOAD_TIMEOUT, allow_redirects=True) as resp:
            if resp.status_code == 416 and existing_bytes > 0:
                # Đã tải xong toàn bộ byte trước đó, chuyển thẳng sang xác minh toàn vẹn
                pass
            elif resp.status_code in (200, 206):
                resuming = resp.status_code == 206 and existing_bytes > 0
                mode = "ab" if resuming else "wb"
                written = existing_bytes if resuming else 0
                content_len = int(resp.headers.get("Content-Length") or 0)
                total = (existing_bytes + content_len) if (resuming and content_len > 0) else (content_len or task.total_bytes)

                with cls._lock:
                    task.downloaded_bytes = written
                    if total > 0:
                        task.total_bytes = total

                last_tick = time.monotonic()
                bytes_since_tick = 0
                with part_path.open(mode) as out_file:
                    for chunk in resp.iter_content(chunk_size=DOWNLOAD_CHUNK_BYTES):
                        if task.cancel_event.is_set():
                            return
                        if not chunk:
                            continue
                        out_file.write(chunk)
                        written += len(chunk)
                        bytes_since_tick += len(chunk)
                        now = time.monotonic()
                        elapsed = now - last_tick
                        if elapsed >= 0.4:
                            speed = (bytes_since_tick / (1024 * 1024)) / elapsed
                            with cls._lock:
                                task.downloaded_bytes = written
                                task.speed_mbps = round(speed, 2)
                            last_tick = now
                            bytes_since_tick = 0
                with cls._lock:
                    task.downloaded_bytes = written
            else:
                raise ModelManagerError(
                    f"Máy chủ tải model phản hồi mã HTTP {resp.status_code} ({url}).",
                    status_code=502,
                )

        if task.cancel_event.is_set():
            return

        with cls._lock:
            task.status = "verifying"
            task.speed_mbps = 0.0

        if is_gguf and not _is_valid_gguf(part_path):
            part_path.unlink(missing_ok=True)
            raise ModelManagerError("Tệp tải về không đúng định dạng GGUF (có thể bị hỏng hoặc sai nguồn tải).")

        if expected_sha256:
            actual_sha = _compute_sha256(part_path)
            if actual_sha != expected_sha256.lower():
                part_path.unlink(missing_ok=True)
                raise ModelManagerError(
                    f"Kiểm tra SHA-256 thất bại (kỳ vọng {expected_sha256[:12]}..., thực tế {actual_sha[:12]}...). "
                    "Tệp lỗi đã được xóa tự động, vui lòng tải lại."
                )

        part_path.replace(dest_path)

    @classmethod
    def _download_worker(cls, entry: Dict[str, Any], task: _DownloadTaskState) -> None:
        """Luồng nền thực thi tải runtime (nếu thiếu) và cài đặt tệp cho cả GGUF lẫn gói dịch thuật Argos."""
        try:
            is_gguf = entry.get("kind") == "gguf"
            if is_gguf:
                cls._ensure_runtime_installed(task.cancel_event)
                if task.cancel_event.is_set():
                    with cls._lock:
                        task.status = "cancelled"
                        task.speed_mbps = 0.0
                    return

            dest_path = cls._target_file_path(entry)
            cls._download_single_file(
                url=entry["download_url"],
                dest_path=dest_path,
                expected_sha256=entry.get("sha256", ""),
                is_gguf=is_gguf,
                task=task,
            )
            if task.cancel_event.is_set():
                with cls._lock:
                    task.status = "cancelled"
                    task.speed_mbps = 0.0
                return

            # Nếu gói dịch thuật có tệp chiều ngược lại (vi -> en), tải tiếp và cài vào Argos nếu có thư viện
            downloaded_files = [dest_path]
            for extra in entry.get("secondary_files", []):
                extra_dest = dest_path.parent / extra["filename"]
                cls._download_single_file(
                    url=extra["download_url"],
                    dest_path=extra_dest,
                    expected_sha256=extra.get("sha256", ""),
                    is_gguf=False,
                    task=task,
                )
                if task.cancel_event.is_set():
                    with cls._lock:
                        task.status = "cancelled"
                        task.speed_mbps = 0.0
                    return
                downloaded_files.append(extra_dest)

            if entry.get("kind") == "argos_translation":
                try:
                    from backend.services.translation_service import TranslationService, _get_argos
                    argos = _get_argos()
                    for pkg_file in downloaded_files:
                        argos.package.install_from_path(str(pkg_file))
                    TranslationService.reload()
                except ImportError as exc:
                    raise ModelManagerError(
                        f"Không tìm thấy runtime Argos Translate để cài gói dịch thuật: {exc}",
                        status_code=500,
                    ) from exc

            with cls._lock:
                task.status = "installed"
                task.speed_mbps = 0.0
                task.error = ""
        except Exception as exc:
            logger.warning("Tải model '%s' thất bại: %s", entry.get("id"), exc)
            with cls._lock:
                task.status = "error"
                task.speed_mbps = 0.0
                task.error = str(exc)

    @classmethod
    def cancel_download(cls, model_id: str) -> Dict[str, Any]:
        """Hủy tiến trình đang tải (giữ lại tệp `.part` để người dùng có thể bấm Tiếp tục tải sau)."""
        entry = cls._get_entry(model_id)
        with cls._lock:
            task = cls._get_task(model_id)
            if task.status in ("downloading", "verifying"):
                task.cancel_event.set()
                task.status = "cancelled"
                task.speed_mbps = 0.0
        return cls._build_model_item(entry, cls.get_system_resources())

    @classmethod
    def verify_model(cls, model_id: str) -> Dict[str, Any]:
        """Kiểm tra tính toàn vẹn (tồn tại, định dạng GGUF, mã băm SHA-256) của model đã cài."""
        entry = cls._get_entry(model_id)
        existing_path, existing_size = cls._resolve_existing_path(entry)
        if existing_path is None:
            raise ModelManagerError(f"Model '{entry['display_name']}' chưa được cài đặt.", status_code=404)

        if entry.get("kind") == "argos_translation":
            return {
                "model_id": model_id,
                "valid": True,
                "path": str(existing_path),
                "size_bytes": existing_size,
                "sha256": None,
                "message": "Gói dịch thuật Offline hợp lệ và sẵn sàng sử dụng.",
            }

        if not _is_valid_gguf(existing_path):
            return {
                "model_id": model_id,
                "valid": False,
                "path": str(existing_path),
                "size_bytes": existing_size,
                "sha256": None,
                "message": "Tệp model không đúng chữ ký định dạng GGUF (tệp có thể bị hỏng).",
            }

        expected_sha = (entry.get("sha256") or "").strip().lower()
        actual_sha = _compute_sha256(existing_path)
        valid = (not expected_sha) or (actual_sha == expected_sha)
        msg = (
            "Xác minh SHA-256 thành công! Tệp model nguyên vẹn 100%."
            if valid
            else f"SHA-256 không khớp (kỳ vọng {expected_sha[:12]}..., thực tế {actual_sha[:12]}...)."
        )
        return {
            "model_id": model_id,
            "valid": valid,
            "path": str(existing_path),
            "size_bytes": existing_size,
            "sha256": actual_sha,
            "message": msg,
        }

    @classmethod
    def delete_model(cls, model_id: str) -> Dict[str, Any]:
        """Xóa tệp model đã cài hoặc tệp tải dở `.part`; chặn tuyệt đối nếu model đang chạy hoặc đang tải."""
        entry = cls._get_entry(model_id)
        with cls._lock:
            task = cls._get_task(model_id)
            if task.status in ("downloading", "verifying"):
                raise ModelManagerError(
                    "Model đang trong quá trình tải hoặc xác minh. Vui lòng hủy tải trước khi xóa.",
                    status_code=409,
                )

        if cls._is_model_in_use(entry):
            raise ModelManagerError(
                f"Không thể xóa '{entry['display_name']}' vì model đang được sử dụng. "
                "Vui lòng dừng model trước khi xóa.",
                status_code=409,
            )

        target_path = cls._target_file_path(entry)
        part_path = target_path.with_name(target_path.name + ".part")
        if part_path.is_file():
            part_path.unlink(missing_ok=True)

        existing_path, _ = cls._resolve_existing_path(entry)
        if existing_path is not None:
            if entry.get("kind") == "argos_translation" and existing_path.is_dir():
                pairs = entry.get("argos_pairs") or ["en_vi", "vi_en"]
                for pkg_dir in list(existing_path.iterdir()):
                    if pkg_dir.is_dir() and any(f"translate-{pair}" in pkg_dir.name for pair in pairs):
                        shutil.rmtree(pkg_dir, ignore_errors=True)
            elif existing_path.is_file():
                existing_path.unlink(missing_ok=True)
            for extra in entry.get("secondary_files", []):
                extra_file = target_path.parent / extra["filename"]
                extra_file.unlink(missing_ok=True)
                extra_file.with_name(extra_file.name + ".part").unlink(missing_ok=True)
            if entry.get("kind") == "argos_translation":
                try:
                    from backend.services.translation_service import TranslationService
                    TranslationService.reload()
                except Exception:
                    pass

        with cls._lock:
            task = cls._get_task(model_id)
            task.status = "idle"
            task.downloaded_bytes = 0
            task.speed_mbps = 0.0
            task.error = ""

        return cls._build_model_item(entry, cls.get_system_resources())

    @classmethod
    def start_pack_download(cls, pack_id: str) -> Dict[str, Any]:
        """Tải trọn gói 1 chức năng (tự động cài runtime nếu thiếu và tải tuần tự các model thành phần)."""
        pack = cls._get_pack_entry(pack_id)
        model_ids = pack.get("model_ids", [])
        requires_runtime = bool(pack.get("requires_runtime", False))
        entries = [cls._get_entry(mid) for mid in model_ids]

        pending_entries = [e for e in entries if cls._resolve_existing_path(e)[0] is None]
        if not pending_entries and (not requires_runtime or cls._get_runtime_status()["installed"]):
            return cls.list_models()

        cancel_event = threading.Event()
        with cls._lock:
            for e in pending_entries:
                task = cls._get_task(e["id"])
                if task.status in ("downloading", "verifying"):
                    return cls.list_models()
                task.status = "downloading"
                task.error = ""
                task.speed_mbps = 0.0
                task.total_bytes = int(e.get("size_bytes", 0))
                task.cancel_event = cancel_event

        def _pack_worker():
            try:
                if requires_runtime:
                    cls._ensure_runtime_installed(cancel_event)
                    if cancel_event.is_set():
                        return
                for e in pending_entries:
                    if cancel_event.is_set():
                        break
                    t = cls._get_task(e["id"])
                    cls._download_worker(e, t)
                    if t.status in ("error", "cancelled"):
                        break
            except Exception as exc:
                for e in pending_entries:
                    t = cls._get_task(e["id"])
                    with cls._lock:
                        if t.status in ("downloading", "verifying"):
                            t.status = "error"
                            t.error = str(exc)
                            t.speed_mbps = 0.0

        threading.Thread(target=_pack_worker, name=f"pack-download-{pack_id}", daemon=True).start()
        return cls.list_models()

    @classmethod
    def cancel_pack_download(cls, pack_id: str) -> Dict[str, Any]:
        """Hủy tiến trình tải của toàn bộ các model và runtime thuộc một gói chức năng."""
        pack = cls._get_pack_entry(pack_id)
        for mid in pack.get("model_ids", []):
            cls.cancel_download(mid)
        if pack.get("requires_runtime"):
            runtime_id = cls._get_runtime_spec().get("id", "llama_cpp_runtime")
            with cls._lock:
                rt_task = cls._get_task(runtime_id)
                if rt_task.status in ("downloading", "verifying"):
                    rt_task.cancel_event.set()
                    rt_task.status = "cancelled"
                    rt_task.speed_mbps = 0.0
        return cls.list_models()

    @classmethod
    def delete_pack(cls, pack_id: str) -> Dict[str, Any]:
        """Xóa toàn bộ tệp model thuộc một gói chức năng (chặn nếu bất kỳ model nào trong gói đang chạy/tải)."""
        pack = cls._get_pack_entry(pack_id)
        model_ids = pack.get("model_ids", [])
        for mid in model_ids:
            entry = cls._get_entry(mid)
            with cls._lock:
                if cls._get_task(mid).status in ("downloading", "verifying"):
                    raise ModelManagerError(
                        "Gói AI đang được tải xuống. Vui lòng hủy tải trước khi xóa.",
                        status_code=409,
                    )
            if cls._is_model_in_use(entry):
                raise ModelManagerError(
                    f"Không thể xóa gói '{pack.get('title')}' vì '{entry['display_name']}' đang được sử dụng.",
                    status_code=409,
                )
        for mid in model_ids:
            cls.delete_model(mid)
        return cls.list_models()

    @classmethod
    def set_models_dir(cls, new_dir: str) -> Dict[str, Any]:
        """
        Thay đổi thư mục lưu trữ model AI Local và lưu bền vững vào `config.json`.
        Chặn thay đổi nếu có model đang chạy hoặc đang tải để tránh mất đồng bộ tệp.
        """
        clean_dir = (new_dir or "").strip()
        if not clean_dir:
            raise ModelManagerError("Đường dẫn thư mục lưu trữ không được để trống.", status_code=400)

        if cls._has_active_download():
            raise ModelManagerError(
                "Không thể đổi thư mục lưu trữ khi đang có model đang tải xuống.",
                status_code=409,
            )
        if AiRuntimeManager.is_any_slot_in_use():
            raise ModelManagerError(
                "Không thể đổi thư mục lưu trữ khi đang có model AI Local đang hoạt động. "
                "Vui lòng dừng model trước.",
                status_code=409,
            )

        target = Path(clean_dir).expanduser().resolve()
        try:
            target.mkdir(parents=True, exist_ok=True)
            probe_file = target / ".write_probe.tmp"
            probe_file.write_text("ok", encoding="utf-8")
            probe_file.unlink(missing_ok=True)
        except OSError as exc:
            raise ModelManagerError(f"Không thể ghi vào thư mục '{target}': {exc}", status_code=400) from exc

        save_user_config({"models_dir": str(target)})
        return cls.list_models()
