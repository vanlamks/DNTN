import { Component } from 'react'

/** Bắt lỗi khi vẽ trang để không bị trắng xoá: hiện thông báo lỗi thay vì màn hình trống. */
export default class ErrorBoundary extends Component {
  state = { error: null }
  static getDerivedStateFromError(error) { return { error } }
  componentDidUpdate(prev) { if (prev.resetKey !== this.props.resetKey && this.state.error) this.setState({ error: null }) }
  render() {
    if (!this.state.error) return this.props.children
    return <div className="alert error" role="alert">
      <b>Trang này gặp lỗi khi hiển thị.</b> Hãy tải lại trang (Ctrl+F5). Nếu vẫn lỗi, gửi dòng sau cho người phát triển:
      <pre style={{ whiteSpace: 'pre-wrap' }}>{String(this.state.error?.stack || this.state.error).slice(0, 600)}</pre>
    </div>
  }
}
