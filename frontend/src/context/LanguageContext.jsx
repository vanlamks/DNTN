import { createContext, useContext, useState, useCallback, useMemo } from 'react'
import { translations, LANGUAGE_NAMES } from '../i18n/translations'

export const LANGUAGES = Object.keys(translations) // ['vi', 'en', 'zh']
const STORAGE_KEY = 'credit-risk-pca:lang'
const DEFAULT_LANG = 'vi'

const LanguageContext = createContext(null)

function readInitialLang() {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY)
    if (saved && LANGUAGES.includes(saved)) return saved
  } catch {
    // localStorage có thể không khả dụng (chế độ ẩn danh...) — bỏ qua, dùng mặc định
  }
  return DEFAULT_LANG
}

// Lấy giá trị lồng nhau theo đường dẫn "a.b.c" trong object translations[lang]
function resolvePath(obj, path) {
  return path.split('.').reduce((acc, key) => (acc == null ? undefined : acc[key]), obj)
}

export function LanguageProvider({ children }) {
  const [lang, setLangState] = useState(readInitialLang)

  const setLang = useCallback((next) => {
    if (!LANGUAGES.includes(next)) return
    setLangState(next)
    try {
      window.localStorage.setItem(STORAGE_KEY, next)
    } catch {
      // bỏ qua nếu không lưu được
    }
  }, [])

  // t("riskPrediction.title") -> chuỗi đã dịch theo ngôn ngữ hiện tại.
  // Nếu thiếu bản dịch, rơi về tiếng Việt rồi rơi về chính path (để lộ lỗi thay vì crash).
  const t = useCallback(
    (path) => {
      const value = resolvePath(translations[lang], path)
      if (value !== undefined) return value
      const fallback = resolvePath(translations[DEFAULT_LANG], path)
      return fallback !== undefined ? fallback : path
    },
    [lang]
  )

  const value = useMemo(() => ({ lang, setLang, t, languageNames: LANGUAGE_NAMES }), [lang, setLang, t])

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}

export function useLanguage() {
  const ctx = useContext(LanguageContext)
  if (!ctx) throw new Error('useLanguage phải dùng bên trong <LanguageProvider>')
  return ctx
}
