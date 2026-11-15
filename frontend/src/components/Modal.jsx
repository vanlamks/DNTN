import { useEffect, useRef } from 'react'

/**
 * Cửa sổ nổi đè lên trang: đóng bằng Esc, bấm nền mờ hoặc nút ×; khoá cuộn nền khi đang mở;
 * trả tiêu điểm về nút đã mở nó khi đóng. width = bề rộng tối đa (px).
 */
export default function Modal({ title, subtitle, onClose, width = 860, children }) {
  const ref = useRef(null)
  useEffect(() => {
    const opener = document.activeElement
    const onKey = (e) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', onKey)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    ref.current?.focus()
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = prev
      if (opener && typeof opener.focus === 'function') opener.focus()
    }
  }, [onClose])
  return (
    <div className="modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose() }}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title} style={{ maxWidth: width }} ref={ref} tabIndex={-1}>
        <header className="modal-head">
          <div>
            <h3>{title}</h3>
            {subtitle && <p>{subtitle}</p>}
          </div>
          <button type="button" className="modal-x" onClick={onClose} aria-label="Đóng">×</button>
        </header>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  )
}
