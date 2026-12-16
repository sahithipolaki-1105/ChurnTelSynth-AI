import React, { useState } from 'react';
import {
  Mail,
  Lock,
  Eye,
  EyeOff,
  LogIn,
  AlertCircle,
  CheckCircle2,
  RefreshCw,
  ArrowRight,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import AuthBrandPanel from '../components/AuthBrandPanel';

export default function LoginPage({
  onNavigateToRegister,
  initialEmail = '',
  noticeMessage = '',
}) {
  const { login } = useAuth();
  const [email, setEmail] = useState(initialEmail);
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (loading) return;

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      setError('Please enter a valid email address.');
      return;
    }
    if (!password) {
      setError('Please enter your password.');
      return;
    }

    setError('');
    setLoading(true);
    try {
      await login(trimmedEmail, password);
    } catch (err) {
      setError(err.message || 'Invalid email or password.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-shell">
        <AuthBrandPanel />

        <div className="auth-form-panel">
          <div style={{ marginBottom: '26px' }}>
            <h1 style={{
              fontSize: '1.6rem',
              fontWeight: 800,
              color: '#2F4156',
              letterSpacing: '-0.02em',
              marginBottom: '6px',
            }}>
              Sign in to ChurnTelSynth
            </h1>
            <p style={{ fontSize: '0.88rem', color: '#567C8D', margin: 0 }}>
              Enter your workspace credentials to access the analytics platform.
            </p>
          </div>

          {noticeMessage && !error && (
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: '10px',
              padding: '12px 14px',
              borderRadius: '10px',
              background: 'rgba(200, 217, 230, 0.35)',
              border: '1px solid #567C8D',
              color: '#2F4156',
              fontSize: '0.84rem',
              fontWeight: 600,
              marginBottom: '18px',
            }}>
              <CheckCircle2 size={18} color="#567C8D" style={{ flexShrink: 0 }} />
              <span>{noticeMessage}</span>
            </div>
          )}

          {error && (
            <div
              role="alert"
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '10px',
                padding: '12px 14px',
                borderRadius: '10px',
                background: '#F5EFEB',
                border: '1.5px solid #2F4156',
                color: '#2F4156',
                fontSize: '0.84rem',
                fontWeight: 600,
                marginBottom: '18px',
              }}
            >
              <AlertCircle size={18} color="#2F4156" style={{ flexShrink: 0 }} />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate>
            <div className="form-group">
              <label htmlFor="login-email" className="form-label">
                Email Address
              </label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <Mail size={16} />
                </span>
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={loading}
                  placeholder="analyst@telecom.com"
                  className="form-control auth-input"
                  style={{ paddingRight: '14px' }}
                />
              </div>
            </div>

            <div className="form-group" style={{ marginBottom: '24px' }}>
              <label htmlFor="login-password" className="form-label">
                Password
              </label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <Lock size={16} />
                </span>
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={loading}
                  placeholder="Enter your password"
                  className="form-control auth-input"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  className="auth-eye-btn"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  title={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="btn btn-primary"
              style={{ width: '100%', padding: '12px 20px', fontSize: '0.95rem' }}
            >
              {loading ? (
                <>
                  <RefreshCw size={17} className="spin-animation" color="#FFFFFF" />
                  <span>Signing In...</span>
                </>
              ) : (
                <>
                  <LogIn size={17} color="#FFFFFF" />
                  <span>Sign In</span>
                </>
              )}
            </button>
          </form>

          <div style={{
            marginTop: '24px',
            paddingTop: '20px',
            borderTop: '1px solid #C8D9E6',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '8px',
            fontSize: '0.86rem',
            color: '#567C8D',
          }}>
            <span>New to ChurnTelSynth AI?</span>
            <button
              type="button"
              onClick={onNavigateToRegister}
              disabled={loading}
              style={{
                background: 'transparent',
                border: 'none',
                color: '#2F4156',
                fontWeight: 700,
                cursor: 'pointer',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '5px',
                padding: '4px 6px',
                fontSize: '0.86rem',
                fontFamily: 'inherit',
              }}
            >
              <span>Create an account</span>
              <ArrowRight size={15} />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
