// 1. THƯ VIỆN NỀN TẢNG (Không sử dụng)
// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Không sử dụng)
// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Nhãn chế độ AI)
export const AI_MODES = [
  {
    value: 'online',
    title: 'Mặc định',
    label: 'Online API',
    description: 'Dịch Anh ↔ Việt, gợi ý prompt và Chatbot RAG qua Groq & Cloudflare Workers AI.',
  },
  {
    value: 'local',
    title: 'Nhà phát triển',
    label: 'AI Local',
    description: 'Dùng các model trên máy và công cụ quản lý AI Local hiện tại.',
  },
];

export const AI_ONLINE_NOT_CONFIGURED = 'Tính năng này chỉ khả dụng ở chế độ AI Local.';
