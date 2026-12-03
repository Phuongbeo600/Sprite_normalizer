# Sprite Normalizer & AI Studio

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18.3-61DAFB?logo=react&logoColor=111111)
![Vite](https://img.shields.io/badge/Vite-6.1-646CFF?logo=vite&logoColor=white)
![Database](https://img.shields.io/badge/Database-SQLite%20%7C%20MySQL-4479A1)

Công cụ chuẩn hóa đồ họa nhân vật Pixel Art 2D, phân tích thông số hình học – bảng màu, hỗ trợ tạo sprite bằng AI và thử nghiệm hoạt họa trực tiếp theo chuẩn Godot Engine 4.

---

## Giới thiệu

Khi tạo nhân vật game 2D hoặc sprite sheet bằng các mô hình AI tạo ảnh, đầu ra thường khó dùng ngay trong game engine vì bốn vấn đề lặp lại:

- **Lệch tỷ lệ qua từng frame:** chiều cao nhân vật và tỷ lệ đầu/thân thay đổi giữa các bước đi.
- **Mất cấu trúc pixel art:** AI tự pha màu mượt (anti-aliasing/gradient) khiến bảng màu phình to và sai chất lượng pixel.
- **Lệch điểm neo tiếp đất:** nhân vật bị trôi lên xuống hoặc lệch tâm ngang khi chạy vòng lặp chuyển động.
- **Nhiễu nền và viền halo:** nền giả lập hoặc bóng sàn làm hỏng quá trình bóc tách frame.

Dự án giải quyết bài toán này bằng kiến trúc lai hai tầng:

1. **Tầng xử lý hình học & trắc lượng ngoại tuyến (`backend/core/`):** dùng NumPy, SciPy và Pillow để cắt viền trong suốt, căn điểm neo, đo tỷ lệ giải phẫu, phân tích bảng màu HSV và cắt sprite sheet mà không tốn API token.
2. **Tầng AI tích hợp (Online & Local):** sử dụng số đo thực tế từ tầng lõi để kiểm soát prompt khi phân tích/tạo ảnh, đồng thời cho phép người dùng chuyển đổi giữa các nhà cung cấp đám mây (Gemini, OpenAI, Cloudflare Workers AI, Groq) hoặc mô hình chạy cục bộ qua `llama.cpp` và Argos Translate.

---

## Tính năng chính

- **Phân tích mẫu & đo giải phẫu (`character-analysis`):** đo thủ công 11 thông số đoạn thẳng Point-to-Point trên sprite mẫu, đánh dấu vùng bị che khuất, trích xuất bảng màu (số màu, kỷ nguyên 8/16/32-bit, cel-shading, hue-shifting, kiểu viền) và biên dịch prompt kèm phân tích AI Vision.
- **Tạo ảnh AI & hậu xử lý Sheet 3×5 (`image-generation`):** tạo nhân vật hoặc chu kỳ bước đi qua Google Gemini, OpenAI hoặc Cloudflare Workers AI; tự động tách nền, khử viền halo, đóng gói lưới 3×5 và lưu lại lịch sử phiên làm việc (`ai_sessions`).
- **Studio xử lý & chuẩn hóa Sprite (`workspace`):** Alpha Trim, căn điểm neo (`Bottom-Center`, `Center`, `Top-Left`), dò lưới pixel tự nhiên, cắt Sprite Sheet tự động hoặc chỉnh đường cắt thủ công (tối đa 256 frame), Batch Resize và bộ công cụ chỉnh sửa pixel cơ bản.
- **Kho tài nguyên theo dự án (`project-assets`):** lưu trữ tách biệt các bộ ảnh tạo AI, bộ frame cắt từ sheet, ảnh đơn đã xử lý và dữ liệu nhân vật/map nền dùng cho thử nghiệm.
- **Phòng thử nghiệm Godot Engine 4 (`godot-testbed`):** chạy thử chuyển động theo cấu hình 5 frame (1 hướng) hoặc 15 frame (3 hướng), nạp nhân vật trực tiếp từ máy, từ Kho Ảnh Tạo AI (chọn ảnh gốc hoặc ảnh đã xử lý) hoặc từ Kho Ảnh Sheet; hỗ trợ quản lý bản đồ nền và xuất gói tài nguyên `.zip` sẵn sàng đưa vào Godot 4.
- **Chế độ AI kép theo tài khoản (`ai-settings` & `offline-chat`):** cho phép chuyển đổi giữa chế độ `online` (Groq + Cloudflare Embedding) và `local` (`Qwen3.5-4B`, `BGE-M3`, `Hunyuan PromptEnhancer 7B`, `Argos Translate`), kèm Chatbot RAG tra cứu tài liệu hướng dẫn ngay trong ứng dụng.

---

## Hình ảnh minh họa

1. **Đăng nhập & Đăng ký:** Màn hình xác thực tài khoản và đăng ký mới.

   ![Đăng nhập và Đăng ký](.github/assets/screenshots/01-login-screen.jpg)

2. **Quản lý Dự án:** Danh sách bản vẽ/dự án sau khi đăng nhập.

   ![Quản lý Dự án](.github/assets/screenshots/02-projects-dashboard.jpg)

3. **Phân tích ảnh mẫu:** Đo 11 thông số kích thước, kẻ đoạn thẳng trực tiếp trên sprite và trích xuất bảng màu Pixel Art bằng Python.

   ![Phân tích kích thước 11 thông số](.github/assets/screenshots/03-character-analysis.jpg)

   ![Công cụ đo đoạn thẳng giải phẫu 11 thông số](.github/assets/screenshots/03b-character-analysis-measure.jpg)

   ![Phân tích bảng màu và phong cách Pixel Art](.github/assets/screenshots/03c-character-analysis-palette.jpg)

4. **Phòng Rèn Ảnh AI:** Tạo Sprite Sheet 3×5 và quản lý phiên làm việc AI.

   ![Phòng Rèn Ảnh AI](.github/assets/screenshots/04-ai-image-forge.jpg)

5. **Xử lý & Chuẩn hóa Sprite:** Cắt lưới Sprite Sheet, căn tâm và neo chân nhân vật.

   ![Xử lý và Cắt lưới Sprite Sheet](.github/assets/screenshots/05-sprite-workspace.jpg)

6. **Kho Tài Nguyên Dự Án:** Quản lý phiên làm việc AI, kho ảnh tạo, kho ảnh xử lý, đội hình Godot và bản đồ nền.

   ![Kho Tài Nguyên Dự Án](.github/assets/screenshots/06-project-assets-vault.jpg)

7. **Phòng Thử Nghiệm Godot Engine 4:** So sánh trực tiếp tỷ lệ nhân vật, chạy thử chuyển động trên bản đồ nền và xuất gói `.zip`.

   ![Phòng Thử Nghiệm Godot Engine 4](.github/assets/screenshots/07-godot-testbed.jpg)

---

## Công nghệ sử dụng

- **Frontend:** React `^18.3.1`, Vite `^6.1.0`, `lucide-react`, `react-markdown`, `remark-gfm`, CSS thuần với hệ thống biến giao diện riêng.
- **Backend:** Python `3.11+`, FastAPI `>=0.110.0`, Uvicorn, Pydantic `>=2.6.0`, SQLAlchemy `>=2.0.0`, PyMySQL `>=1.1.0`, PyJWT, `bcrypt`, `requests`, `httpx`.
- **Xử lý ảnh & toán học:** `numpy >=1.26.0`, `pillow >=10.2.0`, `scipy >=1.11.4`.
- **Cơ sở dữ liệu:** SQLite (mặc định khi chạy cục bộ, tự khởi tạo tệp `.db`) hoặc MySQL.
- **AI Online & Local:** Google Gemini, OpenAI (và endpoint tương thích), Cloudflare Workers AI, Groq, `llama-server` (`llama.cpp` định dạng GGUF), `argostranslate >=1.9.0`.

---

## Kiến trúc hệ thống

Toàn bộ nghiệp vụ backend được tách lớp rõ ràng để phần xử lý ảnh thuần túy (`backend/core/`) không phụ thuộc vào web framework hay cơ sở dữ liệu:

```mermaid
flowchart LR
    UI["React 18 + Vite<br/>(frontend/src/features)"] -->|"/api/* (REST / SSE)"| API["FastAPI Routers<br/>(backend/api/v1)"]
    API --> SVC["Business Services<br/>(backend/services)"]
    SVC --> CORE["Core Engine 0-token<br/>(backend/core: NumPy, Pillow, SciPy)"]
    SVC --> ONLINE["Online AI Providers<br/>(Gemini, OpenAI, Cloudflare, Groq)"]
    SVC --> LOCAL["Local AI Runtime<br/>(llama.cpp GGUF, Argos Translate)"]
    SVC --> REPO["Repositories<br/>(backend/repositories)"]
    REPO --> DB[("SQLite / MySQL")]
```

Một số quyết định kỹ thuật đáng chú ý trong codebase:

- **Thứ tự phân giải khóa AI 3 tầng** ([ai_credentials_service.py](backend/services/ai_credentials_service.py)): ưu tiên tham số truyền trong request -> cấu hình lưu theo từng dự án trong CSDL (có mã hóa bằng `secret_storage.py`) -> biến môi trường hệ thống trong `.env`.
- **Giữ trạng thái màn hình giữa các tab:** các màn hình làm việc trong [ProjectTabs.jsx](frontend/src/app/ProjectTabs.jsx) dùng thuộc tính `hidden` thay vì unmount để tránh mất ảnh đang chỉnh sửa hoặc kết quả thử nghiệm khi chuyển tab.
- **Tải model local theo nhu cầu:** model GGUF và runtime `llama-cpp` không đóng gói vào Git hay Docker image; người dùng tải qua [models_manifest.json](backend/config/models_manifest.json) có kiểm tra SHA-256.

Tài liệu phân tích kiến trúc chi tiết xem tại [docs/technical/ARCHITECTURE.md](docs/technical/ARCHITECTURE.md).

---

## Cấu trúc dự án

```text
Sprite_normalizer/
├── backend/
│   ├── api/v1/                 # Các endpoint FastAPI (auth, projects, sprites, image_gen, testbed, models, offline_chat...)
│   ├── config/                 # Cấu hình tĩnh (models_manifest.json, translation_config.py)
│   ├── core/
│   │   ├── metrics/            # Đo đa giác/giải phẫu (region_measure.py), phân tích pixel & bảng màu HSV
│   │   └── processing/         # Alpha trim, căn neo, dò lưới pixel, cắt sheet, chỉnh sửa sprite
│   ├── providers/              # Adapter gọi Google Gemini, OpenAI, Cloudflare Workers AI, Groq
│   ├── repositories/           # Lớp truy xuất dữ liệu SQLAlchemy (SQLite / MySQL)
│   ├── schemas/                # Pydantic schemas cho request/response
│   ├── services/               # Điều phối nghiệp vụ, quản lý runtime llama.cpp, RAG, xuất Godot ZIP
│   ├── db.py & db_schema.py    # Khởi tạo kết nối CSDL và đồng bộ lược đồ
│   ├── requirements.txt        # Danh sách thư viện Python Backend
│   └── main.py                 # Điểm vào FastAPI app & phục vụ frontend/dist ở production
├── frontend/
│   ├── src/
│   │   ├── app/                # Khung ứng dụng, Sidebar, ProjectTabs
│   │   ├── features/           # Các phân hệ giao diện độc lập
│   │   ├── shared/             # Thành phần UI và helper dùng chung
│   │   ├── constants/ & styles/# Dữ liệu hằng số và hệ thống biến CSS
│   └── package.json            # Cấu hình và thư viện Frontend
├── docs/
│   ├── guides/                 # Hướng dẫn cài đặt & sử dụng (PDF)
│   ├── reports/                # Báo cáo sản phẩm & nhật ký sử dụng AI
│   ├── technical/              # Kiến trúc kỹ thuật (ARCHITECTURE.md) và tài liệu bàn giao
│   └── knowledge/              # Tài liệu hướng dẫn sử dụng & nguồn tri thức cho Chatbot RAG
├── tests/                      # Bộ kiểm thử Python (unittest) và kiểm thử logic Frontend (node:test)
├── tools/maintenance/          # Script bảo trì dữ liệu
├── .github/workflows/          # Quy trình CI (ci.yml) và đóng gói Release portable (release.yml)
├── .env.example                # Mẫu biến môi trường chuẩn
├── setup.bat / run.bat / run.py# Tiện ích thiết lập và khởi chạy nhanh môi trường cục bộ
├── Dockerfile & railway.json   # Cấu hình đóng gói container và triển khai Railway
├── CHANGELOG.md & VERSION      # Nhật ký thay đổi và phiên bản ứng dụng (1.0.0)
```

---

## Yêu cầu hệ thống

- **Phần mềm bắt buộc:** Python `3.11+` và Node.js `18+` (CI dùng Node `22`).
- **Cơ sở dữ liệu:** Không bắt buộc cài trước nếu dùng chế độ mặc định **SQLite**; cần MySQL nếu chuyển sang `SPRITE_DB_BACKEND=mysql`.
- **Phần cứng:**
  - Chế độ Web / AI Online: máy tính phổ thông 4 GB RAM trở lên.
  - Chế độ AI Local: mỗi mô hình GGUF có ngưỡng RAM khuyến nghị trong [models_manifest.json](backend/config/models_manifest.json) (khoảng `1.5 GB` cho `bge-m3`, `5 GB` cho `Qwen3.5-4B` và `8.5 GB` cho `Hunyuan PromptEnhancer 7B`). Runtime `llama-cpp` tự tải trong ứng dụng hiện cấu hình cho Windows x64 (`llama-cpp-win-x64.zip`).

---

## Hướng dẫn cài đặt và khởi chạy

### Cách 1: Cài đặt nhanh trên Windows

```bat
git clone <url-repository>
cd Sprite_normalizer

REM Tạo .venv, cài thư viện Backend & Frontend và tạo .env mặc định (SQLite)
.\setup.bat

REM Khởi chạy đồng thời Backend FastAPI (8000) và Frontend Vite (5173)
.\run.bat
```

### Cách 2: Cài đặt thủ công (Linux / macOS / Windows)

```bash
git clone <url-repository>
cd Sprite_normalizer

# 1. Tạo môi trường ảo Python và cài thư viện Backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt

# 2. Cài đặt thư viện Frontend
npm --prefix frontend ci

# 3. Tạo tệp cấu hình môi trường từ mẫu
cp .env.example .env

# 4. Chạy đồng thời cả Backend và Frontend
python run.py
```

Nếu cần chạy riêng từng tiến trình để debug:

```bash
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
npm --prefix frontend run dev
```

Sau khi khởi động, truy cập:

- Giao diện Web: `http://localhost:5173`
- Backend API: `http://127.0.0.1:8000`
- Tài liệu Swagger API: `http://127.0.0.1:8000/docs`

Ở chế độ `APP_ENV=development` (mặc định khi chạy local), hệ thống tự khởi tạo 2 tài khoản mẫu để thử nhanh: `admin` / `1` và `origin@gmail.com` / `123456`. Trong môi trường production (`APP_ENV=production`), tính năng tạo tài khoản mẫu tự động tắt trừ khi bật `SPRITE_ENABLE_DEMO_ACCOUNTS=true`.

---

## Cấu hình hệ thống

Toàn bộ biến cấu hình mẫu nằm trong [.env.example](.env.example), được chia thành 5 nhóm:

1. **Cơ sở dữ liệu:**
   - Mặc định dùng `SPRITE_DB_BACKEND=sqlite` (có thể chỉ định đường dẫn qua `SPRITE_SQLITE_PATH`).
   - Khi chuyển sang MySQL, đặt `SPRITE_DB_BACKEND=mysql` cùng bộ biến `SPRITE_DB_USER`, `SPRITE_DB_PASSWORD`, `SPRITE_DB_HOST`, `SPRITE_DB_PORT`, `SPRITE_DB_NAME` hoặc truyền trực tiếp `DATABASE_URL` / `MYSQL_URL`.
2. **Xác thực & bảo mật:** cấu hình `APP_ENV`, `JWT_SECRET_KEY` (khuyến nghị đặt khóa ngẫu nhiên mạnh khi deploy), `ACCESS_TOKEN_EXPIRE_MINUTES`, `SPRITE_ENABLE_DEMO_ACCOUNTS`, `SPRITE_ENCRYPT_SECRETS` và `CORS_ALLOW_ORIGINS`.
3. **Dịch vụ AI trực tuyến:** khóa mặc định hệ thống cho Gemini, OpenAI, Cloudflare Workers AI và Groq. Người dùng cũng có thể cấu hình API Key riêng cho từng dự án trực tiếp trên giao diện **Cài đặt dự án**.
4. **Mô hình AI cục bộ:** ghi đè thư mục lưu dữ liệu (`SPRITE_DATA_DIR`), thư mục model (`SPRITE_MODELS_DIR`) hoặc đường dẫn `LLAMA_SERVER_EXE` nếu không dùng vị trí mặc định.
5. **Máy chủ:** `UVICORN_HOST`, `UVICORN_PORT`, `MAX_UPLOAD_MB`.

Xem hướng dẫn cấu hình chi tiết giữa hai chế độ Online và Local tại [docs/knowledge/05_che_do_online_offline_va_cai_dat.md](docs/knowledge/05_che_do_online_offline_va_cai_dat.md).

---

## Mô hình AI và Provider được hỗ trợ

### 1. AI Online (API đám mây)

- **Phân tích Vision & Prompt:** Google Gemini (`gemini_provider.py`) và OpenAI hoặc API tương thích OpenAI qua `OPENAI_BASE_URL` / `ANALYSIS_BASE_URL` (`openai_provider.py`).
- **Tạo ảnh Sprite:** hỗ trợ 3 provider trong `backend/providers/image_gen/`:
  - `gemini` (Google Imagen)
  - `openai` (DALL-E / OpenAI Image API)
  - `cloudflare` (Cloudflare Workers AI)
- **Dịch thuật, gợi ý Prompt & RAG Online:** Groq (`openai/gpt-oss-20b` cho dịch/gợi ý prompt, `openai/gpt-oss-120b` cho chat RAG) kết hợp embedding `@cf/baai/bge-m3` của Cloudflare.

#### Lưu ý khi dùng Cloudflare Workers AI cho Tạo ảnh AI

Cấu hình tối thiểu trong `.env` (token cần quyền **Workers AI: Edit**):

```dotenv
IMAGE_GEN_PROVIDER=cloudflare
CLOUDFLARE_API_TOKEN=your_workers_ai_token
CLOUDFLARE_ACCOUNT_ID=your_32_character_account_id
CLOUDFLARE_MODEL_ID=@cf/black-forest-labs/flux-2-klein-4b
```

- Adapter hỗ trợ 2 model đã ánh xạ giao thức: `@cf/black-forest-labs/flux-2-klein-4b` (gửi ảnh nhân vật + ảnh bố cục qua multipart) và `@cf/black-forest-labs/flux-1-schnell` (chỉ text JSON tỉ lệ 1:1, từ chối nếu truyền ảnh tham chiếu). Vì pipeline hiện tại luôn đính kèm ảnh bố cục, hãy chọn `flux-2-klein-4b`.
- Cloudflare giới hạn kích thước ảnh tham chiếu nhỏ hơn `512×512`; adapter sẽ tự thu tỷ lệ ảnh vừa tối đa `511×511` bằng Nearest Neighbor mà không cắt ảnh.
- Gói Workers Free áp dụng hạn mức dùng chung 10.000 Neurons/ngày (đặt lại lúc 00:00 UTC); adapter không tự chuyển sang provider khác khi hết hạn mức hoặc lỗi API.
- Vì hệ thống ưu tiên key riêng của dự án trước `.env`, để thử Cloudflare cần chọn dự án chưa gán key riêng OpenAI/Gemini hoặc truyền tường minh `provider: "cloudflare"`.

### 2. AI Local (Tải theo nhu cầu trên giao diện)

Trong màn hình **Cài đặt chung → Quản Lý Gói AI Local**, ứng dụng cho phép tải và xác thực SHA-256 từng gói theo nhu cầu:

- **Chatbot RAG Offline:** `Qwen3.5-4B-Q4_K_M.gguf` + `bge-m3-q8_0.gguf`.
- **Prompt Enhancer Offline:** `promptenhancer-7b-Q4_K_M.gguf` (Hunyuan PromptEnhancer 7B).
- **Dịch thuật Offline (EN ⇄ VI):** gói mô hình Argos Translate v1.9 (`en_vi` và `vi_en`).

Hệ thống tự tải `llama-server` (`llama-cpp-win-x64.zip`) vào `tools/llama-cpp/` khi thiếu và lưu model tại `models/` (các thư mục này được bỏ qua bởi `.gitignore`).

---

## Hướng dẫn sử dụng nhanh

1. **Tạo tài khoản và dự án:** đăng nhập và tạo dự án mới để tách biệt tài nguyên và cấu hình API Key.
2. **Phân tích sprite mẫu:** tải ảnh tham chiếu ở tab Phân tích nhân vật, đo kích thước/giải phẫu và trích xuất bảng màu để sinh prompt chuẩn hóa.
3. **Tạo hoặc nhập sprite:** tạo biến thể/sheet 3×5 ở tab Tạo ảnh AI hoặc đưa ảnh sẵn có vào tab Xử lý ảnh.
4. **Chuẩn hóa & cắt sheet:** chạy Alpha Trim, căn điểm neo đáy, cắt lưới tự động hoặc chỉnh đường cắt thủ công rồi lưu vào Kho tài nguyên.
5. **Thử nghiệm & xuất Godot 4:** mở Godot Testbed, nạp nhân vật từ máy hoặc từ Kho tài nguyên, kiểm tra chuyển động trên bản đồ nền và xuất gói `.zip` cho Godot Engine 4.

Hướng dẫn chi tiết từng phân hệ nằm trong thư mục [docs/knowledge/](docs/knowledge/).

---

## Kiểm thử

Bộ kiểm thử Backend (`unittest`) có thể chạy hoàn toàn cục bộ với SQLite mà không cần API Key thật hay tải model nặng:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

Chạy riêng một tệp kiểm thử (ví dụ adapter Cloudflare hoặc xử lý ảnh lõi):

```bash
python -m unittest discover -s tests -p "test_cloudflare_image_gen.py"
```

Chạy kiểm thử logic và hook Frontend bằng Node test runner (`node:test`):

```bash
node --test tests/frontend/*.mjs
```

Kiểm tra đóng gói bản production Frontend:

```bash
npm --prefix frontend ci
npm --prefix frontend run build
```

---

## Triển khai

### Docker (Single-container Production)

[Dockerfile](Dockerfile) sử dụng multi-stage build (Node 22 để build `frontend/dist`, Python 3.11-slim để chạy `uvicorn backend.main:app` phục vụ cả API và static frontend):

```bash
docker build -t sprite-normalizer .
docker run -p 8000:8000 --env-file .env sprite-normalizer
```

### Railway & GitHub Actions

- **Railway:** tệp [railway.json](railway.json) cấu hình sẵn build bằng `Dockerfile` và healthcheck tại `/api/health`.
- **CI (`.github/workflows/ci.yml`):** tự động chạy kiểm tra rò rỉ khóa/tệp nhạy cảm (`secret-scan`), `backend-tests` trên Python 3.11, `frontend-build` trên Node 22 và xác minh `docker-build` khi có push/PR vào `main`.
- **Release (`.github/workflows/release.yml`):** khi đẩy tag dạng `v*` (theo Semantic Versioning), workflow tự kiểm thử, build `frontend/dist`, đóng gói bản Web Local Portable `.zip` kèm `SHA256SUMS.txt` và phát hành trên GitHub Releases.

---

## Tài liệu liên quan

- [Hướng dẫn cài đặt & vận hành hệ thống (PDF)](docs/guides/HUONG_DAN_CAI_DAT.pdf)
- [Hướng dẫn sử dụng (PDF)](docs/guides/HUONG_DAN_SU_DUNG.pdf)
- [Báo cáo sản phẩm (PDF)](docs/reports/Báo cáo sản phẩm.pdf)
- [Kiến trúc hệ thống & hướng dẫn mở rộng](docs/technical/ARCHITECTURE.md)
- [Nhật ký thay đổi (Changelog)](CHANGELOG.md)
- [Hướng dẫn bắt đầu, tài khoản & dự án](docs/knowledge/03_bat_dau_tai_khoan_du_an.md)
- [Phân tích Sprite & Tạo ảnh AI](docs/knowledge/04_phan_tich_va_tao_anh_ai.md)
- [Xử lý ảnh, cắt Sprite Sheet & chuẩn hóa](docs/knowledge/01_sample_sprite_normalization.md)
- [Chu kỳ bước đi 3×5, Kho tài nguyên & Godot Testbed](docs/knowledge/02_sample_walk_cycle_and_godot.md)
- [Chế độ Online vs AI Local & cài đặt](docs/knowledge/05_che_do_online_offline_va_cai_dat.md)
- [Xử lý lỗi thường gặp & FAQ](docs/knowledge/06_xu_ly_loi_va_cau_hoi_thuong_gap.md)
- [Đặc tả API phiên làm việc AI (`ai_sessions`)](docs/knowledge/07_ai_sessions_backend_contract.md)

---

## Định hướng phát triển

Theo danh sách vấn đề kỹ thuật đã ghi nhận trong [docs/technical/ARCHITECTURE.md](docs/technical/ARCHITECTURE.md), các cải tiến tiếp theo cho tầng đo lường lõi gồm:

- Tính độ bão hòa trung bình có trọng số theo diện tích pixel thay vì trung bình cộng trên các màu độc nhất.
- Đo độ tương phản giữa nhóm màu Base và Shadow lân cận thay vì lấy cực trị toàn sprite (giúp tránh sai lệch do viền đen).
- Tự động nhận diện hệ số phóng đại pixel (`Pixel Scale Factor`) cho các sprite đã được upscale Nearest-Neighbor (2x, 3x, 4x).

---

## Tác giả

- **Họ và tên:** Bùi Nguyễn Phương
- **Trường:** Trường Đại học Công nghệ – Đại học Quốc gia Hà Nội (VNU-UET)
- **Ngành:** Mạng máy tính và Dữ liệu truyền thông
- **Học phần:** Trí tuệ nhân tạo (Artificial Intelligence)
- **Hình thức:** Bài tập lớn cá nhân – Application Track
- **Vai trò:** Thiết kế kiến trúc hệ thống, phát triển Full Stack và tích hợp AI
- **GitHub:** [Phuongbeo600](https://github.com/Phuongbeo600)

Dự án được xây dựng nhằm ứng dụng trí tuệ nhân tạo vào quá trình tạo, xử lý, chuẩn hóa và thử nghiệm tài nguyên Pixel Art phục vụ phát triển trò chơi 2D.
