# -*- mode: python ; coding: utf-8 -*-
"""
Tệp cấu hình PyInstaller (--onedir) cho ứng dụng Desktop Sprite Normalizer.
Đóng gói Backend FastAPI, Frontend đã build, tài nguyên tham chiếu và nhị phân llama-server
nhưng TUYỆT ĐỐI không đóng gói model AI dung lượng lớn (.gguf), CSDL cá nhân hoặc API Key.
"""

# ========================================================
# 1. THƯ VIỆN NỀN TẢNG PYTHON (Đường dẫn)
# ========================================================
# pathlib: Xác định đường dẫn tuyệt đối tương đối theo vị trí tệp .spec
from pathlib import Path

# ========================================================
# 2. THƯ VIỆN BÊN NGOÀI (PyInstaller)
# ========================================================
# PyInstaller: Gom phụ thuộc và tạo gói phân phối --onedir
from PyInstaller.utils.hooks import collect_submodules

# ========================================================
# 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Tài nguyên đóng gói)
# ========================================================
SPEC_DIR = Path(SPECPATH).resolve()
PROJECT_ROOT = SPEC_DIR.parent

datas = []

# Bản dựng tĩnh React Frontend (`frontend/dist`)
frontend_dist = PROJECT_ROOT / "frontend" / "dist"
if (frontend_dist / "index.html").is_file():
    datas.append((str(frontend_dist), "frontend/dist"))

# Ảnh tham chiếu cố định số 2 (Layout & Pose 3x5)
reference_assets = PROJECT_ROOT / "backend" / "assets" / "reference_image_2"
if reference_assets.is_dir():
    datas.append((str(reference_assets), "backend/assets/reference_image_2"))

# Kho tri thức Markdown gọn nhẹ cho RAG Offline (không kèm chỉ mục người dùng)
knowledge_dir = PROJECT_ROOT / "docs" / "knowledge"
if knowledge_dir.is_dir():
    datas.append((str(knowledge_dir), "docs/knowledge"))

# Chỉ đóng gói nhị phân `llama-server.exe` và các DLL chạy thực tế (không kèm CLI phụ và không kèm model .gguf)
binaries = []
llama_dir = PROJECT_ROOT / "tools" / "llama-cpp"
if llama_dir.is_dir():
    excluded_dll_prefixes = (
        "llama-batched-bench",
        "llama-bench",
        "llama-cli",
        "llama-completion",
        "llama-fit-params",
        "llama-perplexity",
    )
    server_exe = llama_dir / "llama-server.exe"
    if server_exe.is_file():
        binaries.append((str(server_exe), "tools/llama-cpp"))
    for dll_file in llama_dir.glob("*.dll"):
        if not dll_file.name.lower().startswith(excluded_dll_prefixes):
            binaries.append((str(dll_file), "tools/llama-cpp"))

# ========================================================
# 4. CẤU HÌNH ĐÓNG GÓI PYINSTALLER (Hidden Imports & Excludes)
# ========================================================
hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.http.httptools_impl",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "sqlalchemy.dialects.sqlite",
    "sqlalchemy.dialects.mysql",
    "sqlalchemy.dialects.mysql.pymysql",
    "pymysql",
    "multipart",
    "python_multipart",
    "bcrypt",
    "jwt",
    "psutil",
] + collect_submodules("backend")

excludes = [
    # Loại bỏ các gói nặng không dùng trực tiếp trong lõi Desktop để giảm dung lượng bộ cài
    "argostranslate",
    "ctranslate2",
    "stanza",
    "torch",
    "torchvision",
    "torchaudio",
    "transformers",
    "matplotlib",
    "tkinter",
    "pytest",
    "IPython",
    "notebook",
    "scipy.tests",
    "numpy.tests",
]

a = Analysis(
    [str(SPEC_DIR / "desktop_launcher.py")],
    pathex=[str(PROJECT_ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SpriteNormalizer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="SpriteNormalizer",
)
