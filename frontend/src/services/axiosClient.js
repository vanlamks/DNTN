import axios from 'axios'

const axiosClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  headers: { 'Content-Type': 'application/json' },
  timeout: 15000,
})

axiosClient.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('credit_access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

axiosClient.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const message = error.response?.data?.detail || error.message || 'Đã có lỗi xảy ra'
    const err = new Error(typeof message === 'string' ? message : JSON.stringify(message))
    err.status = error.response?.status
    return Promise.reject(err)
  }
)

export default axiosClient
