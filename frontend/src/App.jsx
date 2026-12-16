import React, { useState, useEffect } from 'react';
import Sidebar from './components/Sidebar';
import Navbar from './components/Navbar';
import HomePage from './pages/HomePage';
import GeneratorPage from './pages/GeneratorPage';
import PreviewPage from './pages/PreviewPage';
import AnalyticsPage from './pages/AnalyticsPage';
import ModelEvaluationPage from './pages/ModelEvaluationPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import { useAuth } from './context/AuthContext';
import { fetchDatasetSummary } from './services/api';
import { CheckCircle2, RefreshCw, Radio } from 'lucide-react';

export default function App() {
  const { user, isAuthenticated, isCheckingAuth, logout } = useAuth();
  const [authView, setAuthView] = useState('login'); // 'login' | 'register'
  const [prefilledEmail, setPrefilledEmail] = useState('');
  const [loginNotice, setLoginNotice] = useState('');

  const [activeTab, setActiveTab] = useState('home');
  const [activeRecords, setActiveRecords] = useState(1000);
  const [currentScenario, setCurrentScenario] = useState('mixed_usage');
  const [metadata, setMetadata] = useState(null);
  const [toast, setToast] = useState(null);

  const showToast = (message) => {
    setToast(message);
    setTimeout(() => {
      setToast(null);
    }, 4500);
  };

  const loadInitialStatus = async () => {
    try {
      const summaryRes = await fetchDatasetSummary();
      if (summaryRes?.metadata) {
        setMetadata(summaryRes.metadata);
        setActiveRecords(summaryRes.metadata.record_count || 1000);
        setCurrentScenario(summaryRes.metadata.scenario || 'mixed_usage');
      }
    } catch (e) {
      console.warn('Initial fetch using defaults:', e);
    }
  };

  useEffect(() => {
    if (isAuthenticated) {
      loadInitialStatus();
    }
  }, [isAuthenticated]);

  const handleGenerationSuccess = (res) => {
    if (res?.metadata) {
      setMetadata(res.metadata);
      setActiveRecords(res.metadata.record_count);
      setCurrentScenario(res.metadata.scenario);
      showToast(`Generated ${res.metadata.record_count.toLocaleString()} records under ${res.metadata.scenario.replace('_', ' ')}!`);
    }
  };

  const handleRegistrationSuccess = (registeredEmail) => {
    setPrefilledEmail(registeredEmail || '');
    setLoginNotice('Account created successfully! Please sign in with your credentials.');
    setAuthView('login');
  };

  const handleLogout = async () => {
    await logout();
    setActiveTab('home');
    setLoginNotice('');
    setAuthView('login');
  };

  if (isCheckingAuth) {
    return (
      <div className="auth-page">
        <div
          className="glass-card"
          style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: '14px',
            padding: '36px 44px',
            textAlign: 'center',
          }}
        >
          <div style={{
            background: '#2F4156',
            padding: '12px',
            borderRadius: '14px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}>
            <Radio size={26} color="#FFFFFF" />
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', color: '#2F4156', fontWeight: 700 }}>
            <RefreshCw size={18} className="spin-animation" color="#567C8D" />
            <span>Restoring ChurnTelSynth AI session...</span>
          </div>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    if (authView === 'register') {
      return (
        <RegisterPage
          onNavigateToLogin={() => {
            setLoginNotice('');
            setAuthView('login');
          }}
          onRegistrationSuccess={handleRegistrationSuccess}
        />
      );
    }

    return (
      <LoginPage
        initialEmail={prefilledEmail}
        noticeMessage={loginNotice}
        onNavigateToRegister={() => {
          setLoginNotice('');
          setAuthView('register');
        }}
      />
    );
  }

  return (
    <div className="app-container">
      {/* Sidebar Navigation */}
      <Sidebar 
        activeTab={activeTab} 
        setActiveTab={setActiveTab} 
        activeRecords={activeRecords}
        currentScenario={currentScenario}
      />

      {/* Main Content Area */}
      <main className="main-content">
        <Navbar 
          activeRecords={activeRecords}
          currentScenario={currentScenario}
          metadata={metadata}
          onGenerateNew={() => setActiveTab('generator')}
          user={user}
          onLogout={handleLogout}
        />

        {activeTab === 'home' && (
          <HomePage onNavigateToGenerator={() => setActiveTab('generator')} />
        )}

        {activeTab === 'generator' && (
          <GeneratorPage 
            onGenerationSuccess={handleGenerationSuccess}
            onNavigateToPreview={() => setActiveTab('preview')}
            onNavigateToAnalytics={() => setActiveTab('analytics')}
          />
        )}

        {activeTab === 'preview' && (
          <PreviewPage activeRecords={activeRecords} />
        )}

        {activeTab === 'analytics' && (
          <AnalyticsPage />
        )}

        {activeTab === 'model' && (
          <ModelEvaluationPage activeRecords={activeRecords} />
        )}

        {/* Global Toast Notification */}
        {toast && (
          <div className="toast-banner">
            <CheckCircle2 size={18} color="#C8D9E6" />
            <span style={{ fontSize: '0.9rem', fontWeight: 600 }}>{toast}</span>
          </div>
        )}
      </main>
    </div>
  );
}
