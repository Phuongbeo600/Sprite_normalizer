// 1. THƯ VIỆN NỀN TẢNG (Phiên đăng nhập tại App)
import { useState } from 'react';

// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)

// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Giữ chính sách tài khoản và lưu trữ hiện tại)

// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng)

/** Kiểm tra dữ liệu phiên đã lưu trước khi vào màn hình dự án. */
function readStoredUser() {
  try {
    const user = JSON.parse(localStorage.getItem('sprite_current_user') || 'null');
    if (!user?.id || typeof user.access_token !== 'string') return null;

    const parts = user.access_token.split('.');
    if (parts.length !== 3 || parts.some((part) => !part)) return null;

    // Chỉ đọc thời hạn ở phía giao diện. Backend vẫn xác thực chữ ký JWT.
    const claims = JSON.parse(atob(parts[1].replace(/-/g, '+').replace(/_/g, '/')));
    if (String(claims.sub) !== String(user.id) || !Number.isFinite(claims.exp) || claims.exp <= Date.now() / 1000) {
      return null;
    }
    return user;
  } catch {
    return null;
  }
}

/** Sở hữu tài khoản và việc ghi localStorage; App tiếp tục điều phối điều hướng. */
export function useAuthSession() {
  const [currentUser, setCurrentUser] = useState(readStoredUser);

  const updateProfile = (updatedUser) => {
    const user = { ...currentUser, ...updatedUser };
    setCurrentUser(user);
    try {
      localStorage.setItem('sprite_current_user', JSON.stringify(user));
    } catch {}
  };

  const loginUser = (user) => {
    try {
      localStorage.setItem('sprite_current_user', JSON.stringify(user));
    } catch {}
    setCurrentUser(user);
  };

  const logoutUser = () => {
    try {
      localStorage.removeItem('sprite_current_user');
    } catch {}

    setCurrentUser(null);
  };

  return { currentUser, updateProfile, loginUser, logoutUser };
}
