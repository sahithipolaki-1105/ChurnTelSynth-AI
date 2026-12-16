import React, { useState, useEffect } from 'react';
import Sidebar from './components/Sidebar';
import Navbar from './components/Navbar';
import HomePage from './pages/HomePage';
import GeneratorPage from './pages/GeneratorPage';
import PreviewPage from './pages/PreviewPage';
import AnalyticsPage from './pages/AnalyticsPage';
import ModelEvaluationPage from './pages/ModelEvaluationPage';
import { fetchHealth, fetchDatasetSummary } from './services/api';
import { Sparkles, CheckCircle2 } from 'lucide-react';

export default function App() {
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
    loadInitialStatus();
  }, []);

  const handleGenerationSuccess = (res) => {
    if (res?.metadata) {
      setMetadata(res.metadata);
      setActiveRecords(res.metadata.record_count);
      setCurrentScenario(res.metadata.scenario);
      showToast(`Generated ${res.metadata.record_count.toLocaleString()} records under ${res.metadata.scenario.replace('_', ' ')}!`);
    }
  };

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
