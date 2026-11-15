import { useLanguage, LANGUAGES } from '../context/LanguageContext.jsx'

export default function LanguageSwitcher() {
  const { lang, setLang, t, languageNames } = useLanguage()

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <span style={{ fontSize: 12, color: '#9ca3af' }}>{t('languageLabel')}</span>
      <select
        value={lang}
        onChange={(e) => setLang(e.target.value)}
        style={{
          width: 'auto', margin: 0, padding: '4px 8px', fontSize: 13,
          background: '#1f2937', color: '#fff', border: '1px solid #374151',
        }}
      >
        {LANGUAGES.map((code) => (
          <option key={code} value={code}>{languageNames[code]}</option>
        ))}
      </select>
    </div>
  )
}
