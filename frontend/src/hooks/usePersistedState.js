import { useState, useEffect, useRef } from 'react'

/**
 * useState có nhớ giá trị trong sessionStorage của tab hiện tại.
 * Dùng cho biểu mẫu dự báo của khách chưa đăng nhập: chuyển sang trang Phân tích/Giải thích rồi quay lại
 * thì các ô đã nhập vẫn còn để sửa. Dữ liệu mất khi đóng tab (không để lại trên máy dùng chung).
 * Mọi thao tác storage đều bọc try/catch: bị chặn hoặc đầy thì hoạt động như useState thường.
 */
export function usePersistedState(key, initial) {
  const init = useRef(initial)
  const [value, setValue] = useState(() => {
    try {
      const raw = sessionStorage.getItem(key)
      if (raw != null) {
        const v = JSON.parse(raw)
        // Giữ các khoá mới của giá trị mặc định nếu bản lưu cũ thiếu (object phẳng).
        return v && typeof v === 'object' && !Array.isArray(v) && typeof initial === 'object' ? { ...initial, ...v } : v
      }
    } catch { /* bỏ qua */ }
    return typeof initial === 'function' ? initial() : initial
  })
  useEffect(() => {
    try { sessionStorage.setItem(key, JSON.stringify(value)) } catch { /* bỏ qua */ }
  }, [key, value])
  const reset = () => {
    try { sessionStorage.removeItem(key) } catch { /* bỏ qua */ }
    const i = init.current
    setValue(typeof i === 'function' ? i() : i)
  }
  return [value, setValue, reset]
}

/** Xoá toàn bộ biểu mẫu đã nhớ (gọi khi đăng xuất hoặc bấm "Nhập lại từ đầu"). */
export function clearFormMemory() {
  try { Object.keys(sessionStorage).filter((k) => k.startsWith('credit_form_')).forEach((k) => sessionStorage.removeItem(k)) } catch { /* bỏ qua */ }
}
