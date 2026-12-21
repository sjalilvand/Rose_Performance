import React, { useEffect, useState } from 'react'

export default function App() {
  const [user, setUser] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [session, setSession] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetch('/api/me', { credentials: 'include' })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data && data.authenticated) setSession(data)
      })
      .finally(() => setLoading(false))
  }, [])

  async function handleLogin(e) {
    e.preventDefault()
    setError('')
    const form = new URLSearchParams({ user, password })
    const res = await fetch('/api/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: form.toString(),
      credentials: 'include',
    })
    if (!res.ok) {
      const data = await res.json().catch(() => ({}))
      setError(data.detail || 'نام کاربری یا رمز عبور صحیح نیست.')
      return
    }
    const data = await res.json()
    setSession({ authenticated: true, ...data })
  }

  async function handleLogout() {
    await fetch('/api/logout', { method: 'POST', credentials: 'include' })
    setSession(null)
  }

  if (loading) {
    return (
      <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', fontFamily: 'Vazirmatn, Tahoma, sans-serif' }}>
        در حال بارگذاری رادار رز سفید...
      </div>
    )
  }

  if (!session) {
    return (
      <div
        dir="rtl"
        style={{
          minHeight: '100vh',
          display: 'grid',
          placeItems: 'center',
          background: 'linear-gradient(135deg,#0f172a 0%,#1e1b4b 50%,#312e81 100%)',
          fontFamily: 'Vazirmatn, Tahoma, sans-serif',
          padding: 20,
        }}
      >
        <div
          style={{
            width: '100%',
            maxWidth: 420,
            background: 'rgba(255,255,255,0.96)',
            borderRadius: 20,
            padding: 32,
            boxShadow: '0 24px 60px rgba(0,0,0,0.35)',
          }}
        >
          <span
            style={{
              display: 'inline-block',
              background: '#ede9fe',
              color: '#5b21b6',
              padding: '4px 12px',
              borderRadius: 999,
              fontSize: 12,
              fontWeight: 700,
              marginBottom: 10,
            }}
          >
            FastAPI + React + SQLite
          </span>
          <h1 style={{ margin: '0 0 8px', fontSize: 22, color: '#0f172a' }}>رادار رز سفید</h1>
          <p style={{ margin: '0 0 20px', fontSize: 13, color: '#475569', lineHeight: 1.7 }}>
            سامانه جامع پایش عملکرد، کارنامه، شاخص‌ها و دفاع ماهانه.
          </p>
          {error && (
            <div style={{ color: '#b91c1c', background: '#fef2f2', border: '1px solid #fecaca', padding: 10, borderRadius: 10, fontSize: 13, marginBottom: 14 }}>
              {error}
            </div>
          )}
          <form onSubmit={handleLogin}>
            <label style={{ display: 'block', fontSize: 13, fontWeight: 700, marginBottom: 6 }}>نام کاربری</label>
            <input
              value={user}
              onChange={(e) => setUser(e.target.value)}
              placeholder="مثلاً rose00"
              required
              style={{ width: '100%', padding: '11px 14px', border: '1.5px solid #cbd5e1', borderRadius: 10, marginBottom: 16 }}
            />
            <label style={{ display: 'block', fontSize: 13, fontWeight: 700, marginBottom: 6 }}>رمز عبور</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              style={{ width: '100%', padding: '11px 14px', border: '1.5px solid #cbd5e1', borderRadius: 10, marginBottom: 16 }}
            />
            <button
              type="submit"
              style={{
                width: '100%',
                padding: 12,
                border: 0,
                borderRadius: 12,
                background: 'linear-gradient(90deg,#4f46e5,#7c3aed)',
                color: '#fff',
                fontSize: 15,
                fontWeight: 700,
                cursor: 'pointer',
              }}
            >
              ورود به میز کار
            </button>
          </form>
        </div>
      </div>
    )
  }

  return (
    <div dir="rtl" style={{ display: 'flex', flexDirection: 'column', height: '100vh', fontFamily: 'Vazirmatn, Tahoma, sans-serif' }}>
      <header
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '8px 16px',
          background: '#0f172a',
          color: '#fff',
          fontSize: 13,
        }}
      >
        <div>
          <strong>رادار رز سفید</strong> — خوش آمدید، {session.name} ({session.username})
        </div>
        <button
          onClick={handleLogout}
          style={{
            background: '#ef4444',
            color: '#fff',
            border: 0,
            borderRadius: 8,
            padding: '5px 12px',
            cursor: 'pointer',
            fontSize: 12,
          }}
        >
          خروج
        </button>
      </header>
      <iframe
        src="/app"
        title="Rose Performance Radar"
        style={{ flex: 1, width: '100%', border: 0 }}
      />
    </div>
  )
}
