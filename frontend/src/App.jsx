import React, { useState, useEffect, useCallback } from 'react';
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
import { fetchDatasetSummary, fetchUserDatasets } from './services/api';
import { CheckCircle2, RefreshCw, Radio } from 'lucide-react';

export default function App() {
  const { user, isAuthenticated, isCheckingAuth, logout } = useAuth();
  const [authView, setAuthView] = useState('login'); // 'login' | 'register'
  const [prefilledEmail, setPrefilledEmail] = useState('');
  const [loginNotice, setLoginNotice] = useState('');

  const [activeTab, setActiveTab] = useState('home');
  const [activeRecords, setActiveRecords] = useState(0);
  const [currentScenario, setCurrentScenario] = useState('mixed_usage');
  const [metadata, setMetadata] = useState(null);
  const [datasetHistory, setDatasetHistory] = useState([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState(null);
  const [toast, setToast] = useState(null);

  const showToast = (message) => {
    setToast(message);
    setTimeout(() => {
      setToast(null);
    }, 4500);
  };

  const clearUserDashboardState = useCallback(() => {
    setActiveTab('home');
    setActiveRecords(0);
    setCurrentScenario('mixed_usage');
    setMetadata(null);
    setDatasetHistory([]);
    setSelectedDatasetId(null);
    setToast(null);
  }, []);

  const loadUserDashboardData = useCallback(async (targetDatasetId = null) => {
    try {
      const historyRes = await fetchUserDatasets();
      const items = historyRes?.datasets || [];
      setDatasetHistory(items);

      if (items.length === 0) {
        setMetadata(null);
        setActiveRecords(0);
        setCurrentScenario('mixed_usage');
        setSelectedDatasetId(null);
        return;
      }

      const effectiveId = targetDatasetId || items[0].dataset_id;
      setSelectedDatasetId(effectiveId);

      const summaryRes = await fetchDatasetSummary(effectiveId);
      if (summaryRes?.metadata) {
        setMetadata(summaryRes.metadata);
        setActiveRecords(summaryRes.metadata.record_count || 0);
        setCurrentScenario(summaryRes.metadata.scenario || 'mixed_usage');
      }
    } catch (e) {
      if (e?.status === 404) {
        setMetadata(null);
        setActiveRecords(0);
      } else {
        console.warn('Could not load user dataset state:', e);
      }
    }
  }, []);

  useEffect(() => {
    if (isAuthenticated && user?.id) {
      loadUserDashboardData();
    } else if (!isAuthenticated && !isCheckingAuth) {
      clearUserDashboardState();
    }
  }, [isAuthenticated, user?.id, isCheckingAuth, loadUserDashboardData, clearUserDashboardState]);

  const handleSelectDataset = async (datasetId) => {
    setSelectedDatasetId(datasetId);
    try {
      const summaryRes = await fetchDatasetSummary(datasetId);
      if (summaryRes?.metadata) {
        setMetadata(summaryRes.metadata);
        setActiveRecords(summaryRes.metadata.record_count || 0);
        setCurrentScenario(summaryRes.metadata.scenario || 'mixed_usage');
      }
    } catch (e) {
      console.warn('Failed to switch dataset:', e);
    }
  };

  const handleGenerationSuccess = async (res) => {
    if (res?.metadata) {
      setMetadata(res.metadata);
      setActiveRecords(res.metadata.record_count);
      setCurrentScenario(res.metadata.scenario);
      if (res.metadata.dataset_id) {
        setSelectedDatasetId(res.metadata.dataset_id);
      }
      showToast(`Generated ${res.metadata.record_count.toLocaleString()} records under ${res.metadata.scenario.replace('_', ' ')}!`);
      try {
        const historyRes = await fetchUserDatasets();
        setDatasetHistory(historyRes?.datasets || []);
      } catch (e) {
        console.warn('Failed to refresh dataset history:', e);
      }
    }
  };

  const handleRegistrationSuccess = (registeredEmail) => {
    setPrefilledEmail(registeredEmail || '');
    setLoginNotice('Account created successfully! Please sign in with your credentials.');
    setAuthView('login');
  };

  const handleLogout = async () => {
    await logout();
    clearUserDashboardState();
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
          selectedDatasetId={selectedDatasetId}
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
          <PreviewPage
            activeRecords={activeRecords}
            datasetId={selectedDatasetId}
            datasetHistory={datasetHistory}
            onSelectDataset={handleSelectDataset}
            onNavigateToGenerator={() => setActiveTab('generator')}
          />
        )}

        {activeTab === 'analytics' && (
          <AnalyticsPage
            datasetId={selectedDatasetId}
            onNavigateToGenerator={() => setActiveTab('generator')}
          />
        )}

        {activeTab === 'model' && (
          <ModelEvaluationPage
            activeRecords={activeRecords}
            datasetId={selectedDatasetId}
            onNavigateToGenerator={() => setActiveTab('generator')}
          />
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
