import React, { useState } from 'react';
import {
  User,
  Mail,
  Lock,
  Eye,
  EyeOff,
  UserPlus,
  AlertCircle,
  CheckCircle2,
  RefreshCw,
  ArrowLeft,
  Check,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import AuthBrandPanel from '../components/AuthBrandPanel';

export default function RegisterPage({ onNavigateToLogin, onRegistrationSuccess }) {
  const { register } = useAuth();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const passwordChecks = [
    { label: 'At least 8 characters', met: password.length >= 8 },
    { label: 'One uppercase letter', met: /[A-Z]/.test(password) },
    { label: 'One lowercase letter', met: /[a-z]/.test(password) },
    { label: 'One digit (0-9)', met: /\d/.test(password) },
    { label: 'Passwords match', met: password.length > 0 && password === confirmPassword },
  ];

  const validateForm = () => {
    const cleanedName = fullName.trim();
    const cleanedEmail = email.trim();

    if (cleanedName.length < 2) {
      return 'Full name must be at least 2 characters.';
    }
    if (!cleanedEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanedEmail)) {
      return 'Please enter a valid email address.';
    }
    if (password.length < 8) {
      return 'Password must be at least 8 characters long.';
    }
    if (password.length > 128) {
      return 'Password must not exceed 128 characters.';
    }
    if (!/[A-Z]/.test(password)) {
      return 'Password must include at least one uppercase letter.';
    }
    if (!/[a-z]/.test(password)) {
      return 'Password must include at least one lowercase letter.';
    }
    if (!/\d/.test(password)) {
      return 'Password must include at least one digit.';
    }
    if (password !== confirmPassword) {
      return 'Password and confirmation password do not match.';
    }
    return '';
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (loading) return;

    const validationError = validateForm();
    if (validationError) {
      setError(validationError);
      setSuccessMsg('');
      return;
    }

    setError('');
    setSuccessMsg('');
    setLoading(true);

    try {
      const cleanEmail = email.trim().toLowerCase();
      await register(fullName.trim(), cleanEmail, password);
      setSuccessMsg('Account created successfully! Redirecting to sign in...');
      if (onRegistrationSuccess) {
        onRegistrationSuccess(cleanEmail);
      }
    } catch (err) {
      setError(err.message || 'Registration failed. Please check your details.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-shell">
        <AuthBrandPanel />

        <div className="auth-form-panel">
          <div style={{ marginBottom: '22px' }}>
            <h1 style={{
              fontSize: '1.6rem',
              fontWeight: 800,
              color: '#2F4156',
              letterSpacing: '-0.02em',
              marginBottom: '6px',
            }}>
              Create your account
            </h1>
            <p style={{ fontSize: '0.88rem', color: '#567C8D', margin: 0 }}>
              Register to save sessions and access ChurnTelSynth AI workflows.
            </p>
          </div>

          {successMsg && (
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: '10px',
              padding: '12px 14px',
              borderRadius: '10px',
              background: 'rgba(200, 217, 230, 0.4)',
              border: '1px solid #567C8D',
              color: '#2F4156',
              fontSize: '0.84rem',
              fontWeight: 600,
              marginBottom: '16px',
            }}>
              <CheckCircle2 size={18} color="#567C8D" style={{ flexShrink: 0 }} />
              <span>{successMsg}</span>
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
                marginBottom: '16px',
              }}
            >
              <AlertCircle size={18} color="#2F4156" style={{ flexShrink: 0 }} />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate>
            <div className="form-group" style={{ marginBottom: '14px' }}>
              <label htmlFor="register-name" className="form-label">
                Full Name
              </label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <User size={16} />
                </span>
                <input
                  id="register-name"
                  type="text"
                  autoComplete="name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  disabled={loading}
                  placeholder="Ada Lovelace"
                  className="form-control auth-input"
                  style={{ paddingRight: '14px' }}
                />
              </div>
            </div>

            <div className="form-group" style={{ marginBottom: '14px' }}>
              <label htmlFor="register-email" className="form-label">
                Email Address
              </label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <Mail size={16} />
                </span>
                <input
                  id="register-email"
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

            <div className="form-group" style={{ marginBottom: '14px' }}>
              <label htmlFor="register-password" className="form-label">
                Password
              </label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <Lock size={16} />
                </span>
                <input
                  id="register-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={loading}
                  placeholder="Minimum 8 characters"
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

            <div className="form-group" style={{ marginBottom: '14px' }}>
              <label htmlFor="register-confirm-password" className="form-label">
                Confirm Password
              </label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <Lock size={16} />
                </span>
                <input
                  id="register-confirm-password"
                  type={showConfirmPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  disabled={loading}
                  placeholder="Re-enter your password"
                  className="form-control auth-input"
                />
                <button
                  type="button"
                  onClick={() => setShowConfirmPassword((prev) => !prev)}
                  className="auth-eye-btn"
                  aria-label={showConfirmPassword ? 'Hide confirm password' : 'Show confirm password'}
                  title={showConfirmPassword ? 'Hide confirm password' : 'Show confirm password'}
                >
                  {showConfirmPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </div>

            {/* Password strength & rule checklist */}
            <div style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
              gap: '6px 10px',
              padding: '10px 12px',
              borderRadius: '10px',
              background: '#F5EFEB',
              border: '1px solid #C8D9E6',
              marginBottom: '18px',
            }}>
              {passwordChecks.map((rule) => (
                <div
                  key={rule.label}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px',
                    fontSize: '0.75rem',
                    fontWeight: rule.met ? 700 : 500,
                    color: rule.met ? '#2F4156' : '#567C8D',
                  }}
                >
                  <span style={{
                    width: '15px',
                    height: '15px',
                    borderRadius: '50%',
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    background: rule.met ? '#2F4156' : '#FFFFFF',
                    border: `1px solid ${rule.met ? '#2F4156' : '#C8D9E6'}`,
                    flexShrink: 0,
                  }}>
                    {rule.met && <Check size={10} color="#FFFFFF" strokeWidth={3} />}
                  </span>
                  <span>{rule.label}</span>
                </div>
              ))}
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
                  <span>Creating Account...</span>
                </>
              ) : (
                <>
                  <UserPlus size={17} color="#FFFFFF" />
                  <span>Create Account</span>
                </>
              )}
            </button>
          </form>

          <div style={{
            marginTop: '20px',
            paddingTop: '18px',
            borderTop: '1px solid #C8D9E6',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '8px',
            fontSize: '0.86rem',
            color: '#567C8D',
          }}>
            <span>Already have an account?</span>
            <button
              type="button"
              onClick={onNavigateToLogin}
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
              <ArrowLeft size={15} />
              <span>Back to Sign In</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
