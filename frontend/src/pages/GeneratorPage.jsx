import React, { useState, useRef, useEffect } from 'react';
import { 
  Cpu, 
  Sliders, 
  Sparkles, 
  TrendingUp, 
  TrendingDown, 
  Crown, 
  Rocket, 
  Shuffle, 
  CheckCircle2, 
  AlertCircle,
  RefreshCw,
  Send,
  MessageSquare,
  ChevronDown,
  ChevronUp,
  Table,
  BarChart2,
  CornerDownLeft,
  Layers,
  ArrowRight
} from 'lucide-react';
import { generateDataset, generateDatasetFromChat } from '../services/api';

const SCENARIOS = [
  {
    id: 'high_churn',
    name: 'High Churn Scenario',
    churnBadge: '~52% Churn',
    icon: TrendingUp,
    iconColor: '#2F4156',
    description: 'Frequent payment delays, repeated customer support calls, high monthly rates, and predominant month-to-month contracts driving elevated churn.',
    defaults: {
      churnRate: 52,
      basicPlan: 35,
      standardPlan: 45,
      premiumPlan: 20,
      tenureMin: 1,
      tenureMax: 36,
      usagePattern: 'High'
    }
  },
  {
    id: 'low_churn',
    name: 'Low Churn Scenario',
    churnBadge: '~11% Churn',
    icon: TrendingDown,
    iconColor: '#567C8D',
    description: 'High customer satisfaction, minimal complaints, automatic payments, and long-term 1-year and 2-year contracts ensuring strong customer retention.',
    defaults: {
      churnRate: 11,
      basicPlan: 25,
      standardPlan: 50,
      premiumPlan: 25,
      tenureMin: 12,
      tenureMax: 72,
      usagePattern: 'Medium'
    }
  },
  {
    id: 'premium_plan',
    name: 'Premium Plan Scenario',
    churnBadge: '~22% Churn',
    icon: Crown,
    iconColor: '#2F4156',
    description: 'Heavy enterprise and high-usage consumers (70% Premium plans). High monthly billing with high fiber usage; churn sensitive to support resolution speed.',
    defaults: {
      churnRate: 22,
      basicPlan: 5,
      standardPlan: 25,
      premiumPlan: 70,
      tenureMin: 6,
      tenureMax: 60,
      usagePattern: 'High'
    }
  },
  {
    id: 'new_plan_launch',
    name: 'New Plan Launch Scenario',
    churnBadge: '~32% Churn',
    icon: Rocket,
    iconColor: '#567C8D',
    description: 'Simulates newly introduced tariff offerings: fresh customer cohort with short tenure (1-12 months), high onboarding inquiries, and promotional prices.',
    defaults: {
      churnRate: 32,
      basicPlan: 30,
      standardPlan: 45,
      premiumPlan: 25,
      tenureMin: 1,
      tenureMax: 12,
      usagePattern: 'Medium'
    }
  },
  {
    id: 'mixed_usage',
    name: 'Mixed Usage Scenario',
    churnBadge: '~26% Churn',
    icon: Shuffle,
    iconColor: '#2F4156',
    description: 'Balanced, real-world industry baseline across all demographics, contract structures, usage profiles, and payment channels.',
    defaults: {
      churnRate: 26,
      basicPlan: 33,
      standardPlan: 42,
      premiumPlan: 25,
      tenureMin: 1,
      tenureMax: 72,
      usagePattern: 'Mixed'
    }
  }
];

const EXAMPLE_PROMPTS = [
  "Generate 5,000 prepaid telecom customers with high churn, mostly month-to-month contracts, moderate data usage, and frequent support calls.",
  "Synthesize 2,000 enterprise premium accounts with high data usage, fiber internet, long tenure, and very low churn.",
  "Create 1,500 new plan subscribers with promotional discounts, short tenure (1-12 months), and 30% churn risk.",
  "Generate 3,000 balanced nationwide telecom customers across all contract types and billing channels."
];

export default function GeneratorPage({ onGenerationSuccess, onNavigateToPreview, onNavigateToAnalytics }) {
  // Chat state
  const [inputPrompt, setInputPrompt] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [progressStep, setProgressStep] = useState(null); // 'interpreting' | 'generating' | null
  const [chatMessages, setChatMessages] = useState([
    {
      id: 'welcome',
      sender: 'assistant',
      text: 'Welcome to ChurnTelSynth AI! Describe your desired telecom dataset in natural language. Gemini 3.5 Flash-Lite interprets your requirements into calibrated distributions, and Python synthesizes all records locally.',
      suggestions: EXAMPLE_PROMPTS
    }
  ]);

  // Collapsible Advanced Settings state
  const [showAdvanced, setShowAdvanced] = useState(false);

  // Manual configuration attributes
  const [selectedScenario, setSelectedScenario] = useState('mixed_usage');
  const [recordCount, setRecordCount] = useState(1000);
  const [customRecordCount, setCustomRecordCount] = useState('');
  const [targetChurn, setTargetChurn] = useState(26);
  const [basicRatio, setBasicRatio] = useState(33);
  const [standardRatio, setStandardRatio] = useState(42);
  const [premiumRatio, setPremiumRatio] = useState(25);
  const [tenureMin, setTenureMin] = useState(1);
  const [tenureMax, setTenureMax] = useState(72);
  const [usagePattern, setUsagePattern] = useState('Mixed');
  const [monthToMonthRatio, setMonthToMonthRatio] = useState(55);
  const [oneYearRatio, setOneYearRatio] = useState(25);
  const [twoYearRatio, setTwoYearRatio] = useState(20);
  const [seed, setSeed] = useState('');
  const [useGemini, setUseGemini] = useState(true);

  // Manual generation states
  const [manualLoading, setManualLoading] = useState(false);
  const [manualFeedback, setManualFeedback] = useState(null);

  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatMessages, progressStep]);

  // Handle Natural Language Chat Generation
  const handleSendChat = async (promptToSend) => {
    const promptText = (promptToSend || inputPrompt).trim();
    if (!promptText || chatLoading) return;

    // Add user message to conversation
    const userMsgId = Date.now().toString();
    setChatMessages((prev) => [
      ...prev,
      {
        id: userMsgId,
        sender: 'user',
        text: promptText,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      }
    ]);

    setInputPrompt('');
    setChatLoading(true);
    setProgressStep('interpreting');

    try {
      // Step 1: Interpreting with Gemini
      // Midway progress indicator
      const progressTimer = setTimeout(() => {
        setProgressStep('generating');
      }, 1200);

      const res = await generateDatasetFromChat({ prompt: promptText });
      clearTimeout(progressTimer);

      setProgressStep(null);
      setChatLoading(false);

      // Append assistant result
      setChatMessages((prev) => [
        ...prev,
        {
          id: (Date.now() + 1).toString(),
          sender: 'assistant',
          result: res,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        }
      ]);

      if (onGenerationSuccess) {
        onGenerationSuccess(res);
      }
    } catch (err) {
      setProgressStep(null);
      setChatLoading(false);
      setChatMessages((prev) => [
        ...prev,
        {
          id: (Date.now() + 1).toString(),
          sender: 'assistant',
          error: err.message || 'Dataset generation failed. Please verify API connectivity and try again.',
          retryPrompt: promptText,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        }
      ]);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendChat();
    }
  };

  // Manual Scenario Change
  const handleScenarioChange = (scenId) => {
    setSelectedScenario(scenId);
    const scen = SCENARIOS.find((s) => s.id === scenId);
    if (scen) {
      setTargetChurn(scen.defaults.churnRate);
      setBasicRatio(scen.defaults.basicPlan);
      setStandardRatio(scen.defaults.standardPlan);
      setPremiumRatio(scen.defaults.premiumPlan);
      setTenureMin(scen.defaults.tenureMin);
      setTenureMax(scen.defaults.tenureMax);
      setUsagePattern(scen.defaults.usagePattern);
    }
  };

  const handleRecordPreset = (cnt) => {
    setRecordCount(cnt);
    setCustomRecordCount('');
  };

  const handleCustomCountChange = (e) => {
    const val = e.target.value;
    setCustomRecordCount(val);
    const num = parseInt(val, 10);
    if (!isNaN(num) && num > 0) {
      setRecordCount(num);
    }
  };

  // Manual Generate execution
  const handleManualGenerate = async () => {
    setManualLoading(true);
    setManualFeedback(null);

    const planDistribution = {
      Basic: basicRatio / 100,
      Standard: standardRatio / 100,
      Premium: premiumRatio / 100
    };

    const contractDistribution = {
      "Month-to-month": monthToMonthRatio / 100,
      "One year": oneYearRatio / 100,
      "Two year": twoYearRatio / 100
    };

    const seedValue = seed !== '' ? parseInt(seed, 10) : undefined;

    const payload = {
      n_records: recordCount,
      scenario: selectedScenario,
      use_gemini: useGemini,
      target_churn_rate: targetChurn / 100,
      tenure_range: [tenureMin, tenureMax],
      usage_pattern: usagePattern,
      plan_distribution: planDistribution,
      contract_distribution: contractDistribution,
      seed: seedValue,
      plan_proportions: planDistribution,
      contract_proportions: contractDistribution,
      random_state: seedValue
    };

    try {
      const res = await generateDataset(payload);
      const geminiMeta = res.gemini || res.metadata || {};
      setManualFeedback({
        type: 'success',
        message: `Successfully synthesized ${res.metadata.record_count.toLocaleString()} customer records under "${res.metadata.scenario}"! Realized churn: ${res.metadata.churn_rate}%.`,
        gemini: geminiMeta
      });
      if (onGenerationSuccess) {
        onGenerationSuccess(res);
      }
    } catch (err) {
      setManualFeedback({
        type: 'error',
        message: err.message || 'Dataset generation failed. Check API connectivity.',
        gemini: null
      });
    } finally {
      setManualLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '28px' }}>
      {/* Page Header */}
      <div>
        <h1 className="page-title">
          <Cpu color="#2F4156" />
          <span>Synthetic Telecom Dataset Generator</span>
        </h1>
        <p className="page-description">
          Generate realistic synthetic telecom customer cohorts. Simply describe your desired customer demographics, contract behaviors, usage profiles, or churn scenarios in the chat below, or expand Advanced Settings for manual controls.
        </p>
      </div>

      {/* ========================================================= */}
      {/* 1. PRIMARY SECTION: CONVERSATIONAL DATASET GENERATOR CHAT */}
      {/* ========================================================= */}
      <div 
        className="glass-card" 
        style={{ 
          display: 'flex', 
          flexDirection: 'column', 
          borderRadius: '16px', 
          border: '1.5px solid #C8D9E6',
          boxShadow: '0 8px 30px rgba(47, 65, 86, 0.08)',
          background: '#FFFFFF',
          overflow: 'hidden'
        }}
      >
        {/* Chat Card Header */}
        <div style={{
          padding: '16px 22px',
          background: 'linear-gradient(135deg, #2F4156 0%, #3d546f 100%)',
          color: '#FFFFFF',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '12px'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div style={{
              width: '36px',
              height: '36px',
              borderRadius: '10px',
              background: 'rgba(200, 217, 230, 0.2)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center'
            }}>
              <MessageSquare size={18} color="#FFFFFF" />
            </div>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span style={{ fontWeight: 700, fontSize: '1.05rem', letterSpacing: '-0.2px' }}>
                  Natural Language Dataset Generator
                </span>
                <span style={{
                  padding: '2px 8px',
                  borderRadius: '10px',
                  fontSize: '0.72rem',
                  fontWeight: 700,
                  background: 'rgba(200, 217, 230, 0.25)',
                  color: '#FFFFFF',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '4px'
                }}>
                  <Sparkles size={11} color="#C8D9E6" />
                  gemini-3.5-flash-lite
                </span>
              </div>
              <p style={{ margin: 0, fontSize: '0.8rem', color: '#C8D9E6', opacity: 0.9 }}>
                Describe customer volume, churn risk, usage patterns, or plan types in natural language
              </p>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.78rem', color: '#C8D9E6' }}>
            <span style={{
              display: 'inline-block',
              width: '8px',
              height: '8px',
              borderRadius: '50%',
              background: '#567C8D'
            }} />
            <span>AI Rule Interpreter Active</span>
          </div>
        </div>

        {/* Conversation Stream */}
        <div style={{
          padding: '24px 22px',
          minHeight: '340px',
          maxHeight: '520px',
          overflowY: 'auto',
          background: '#F5EFEB',
          display: 'flex',
          flexDirection: 'column',
          gap: '20px'
        }}>
          {chatMessages.map((msg) => (
            <div
              key={msg.id}
              style={{
                display: 'flex',
                flexDirection: 'column',
                alignItems: msg.sender === 'user' ? 'flex-end' : 'flex-start',
                width: '100%'
              }}
            >
              {/* Message Sender & Timestamp */}
              <div style={{
                fontSize: '0.75rem',
                color: '#567C8D',
                marginBottom: '4px',
                padding: '0 4px',
                display: 'flex',
                alignItems: 'center',
                gap: '6px'
              }}>
                <span>{msg.sender === 'user' ? 'You' : 'ChurnTelSynth AI'}</span>
                {msg.timestamp && <span>• {msg.timestamp}</span>}
              </div>

              {/* Message Content Bubble */}
              {msg.sender === 'user' ? (
                <div style={{
                  maxWidth: '82%',
                  padding: '14px 18px',
                  borderRadius: '16px 16px 2px 16px',
                  background: 'linear-gradient(135deg, #2F4156 0%, #3c526d 100%)',
                  color: '#FFFFFF',
                  fontSize: '0.94rem',
                  lineHeight: '1.45',
                  boxShadow: '0 4px 14px rgba(47, 65, 86, 0.15)'
                }}>
                  {msg.text}
                </div>
              ) : (
                <div style={{
                  maxWidth: '88%',
                  width: msg.result ? '100%' : 'auto',
                  padding: '16px 20px',
                  borderRadius: '16px 16px 16px 2px',
                  background: '#FFFFFF',
                  color: '#2F4156',
                  border: '1.5px solid #C8D9E6',
                  boxShadow: '0 4px 16px rgba(47, 65, 86, 0.05)',
                  fontSize: '0.92rem',
                  lineHeight: '1.5'
                }}>
                  {/* Normal Text */}
                  {msg.text && (
                    <div style={{ marginBottom: msg.suggestions ? '16px' : 0 }}>
                      {msg.text}
                    </div>
                  )}

                  {/* Suggestion Chips */}
                  {msg.suggestions && (
                    <div>
                      <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#567C8D', marginBottom: '8px', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                        Try an example request:
                      </div>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                        {msg.suggestions.map((suggestion, idx) => (
                          <button
                            key={idx}
                            onClick={() => handleSendChat(suggestion)}
                            disabled={chatLoading}
                            style={{
                              textAlign: 'left',
                              padding: '10px 14px',
                              borderRadius: '8px',
                              background: '#F5EFEB',
                              border: '1px solid #C8D9E6',
                              color: '#2F4156',
                              fontSize: '0.84rem',
                              cursor: 'pointer',
                              transition: 'all 0.15s ease',
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'space-between',
                              gap: '10px'
                            }}
                            onMouseEnter={(e) => {
                              e.currentTarget.style.background = '#C8D9E6';
                              e.currentTarget.style.borderColor = '#567C8D';
                            }}
                            onMouseLeave={(e) => {
                              e.currentTarget.style.background = '#F5EFEB';
                              e.currentTarget.style.borderColor = '#C8D9E6';
                            }}
                          >
                            <span>“{suggestion}”</span>
                            <ArrowRight size={14} color="#567C8D" style={{ flexShrink: 0 }} />
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Result Card */}
                  {msg.result && (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                      {/* Header with Status Badge */}
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <CheckCircle2 size={20} color="#567C8D" />
                          <span style={{ fontWeight: 700, fontSize: '0.98rem', color: '#2F4156' }}>
                            {msg.result.message}
                          </span>
                        </div>
                        <span style={{
                          padding: '3px 10px',
                          borderRadius: '12px',
                          fontSize: '0.75rem',
                          fontWeight: 700,
                          background: msg.result.gemini?.gemini_status === 'applied' ? '#2F4156' : '#C8D9E6',
                          color: msg.result.gemini?.gemini_status === 'applied' ? '#FFFFFF' : '#2F4156'
                        }}>
                          {msg.result.gemini?.gemini_status === 'applied' ? 'Gemini Rules Applied' : 'Preset Fallback Used'}
                        </span>
                      </div>

                      {/* Rationale / Persona Summary */}
                      {msg.result.interpreted?.rationale && (
                        <div style={{
                          padding: '10px 14px',
                          borderRadius: '8px',
                          background: 'rgba(200, 217, 230, 0.35)',
                          borderLeft: '4px solid #567C8D',
                          fontSize: '0.86rem',
                          color: '#2F4156'
                        }}>
                          <strong>Interpreted Persona:</strong> {msg.result.interpreted.rationale}
                        </div>
                      )}

                      {/* Metrics 4-Grid */}
                      <div style={{
                        display: 'grid',
                        gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))',
                        gap: '10px'
                      }}>
                        <div style={{ padding: '10px 12px', borderRadius: '8px', background: '#F5EFEB', border: '1px solid #C8D9E6' }}>
                          <div style={{ fontSize: '0.74rem', color: '#567C8D', fontWeight: 600 }}>SYNTHESIZED</div>
                          <div style={{ fontSize: '1.2rem', fontWeight: 800, color: '#2F4156' }}>
                            {msg.result.metadata?.record_count?.toLocaleString() || '1,000'}
                          </div>
                        </div>

                        <div style={{ padding: '10px 12px', borderRadius: '8px', background: '#F5EFEB', border: '1px solid #C8D9E6' }}>
                          <div style={{ fontSize: '0.74rem', color: '#567C8D', fontWeight: 600 }}>SCENARIO</div>
                          <div style={{ fontSize: '0.92rem', fontWeight: 700, color: '#2F4156', textTransform: 'capitalize' }}>
                            {(msg.result.interpreted?.scenario || msg.result.metadata?.scenario || 'Mixed').replace('_', ' ')}
                          </div>
                        </div>

                        <div style={{ padding: '10px 12px', borderRadius: '8px', background: '#F5EFEB', border: '1px solid #C8D9E6' }}>
                          <div style={{ fontSize: '0.74rem', color: '#567C8D', fontWeight: 600 }}>REALIZED CHURN</div>
                          <div style={{ fontSize: '1.2rem', fontWeight: 800, color: '#2F4156' }}>
                            {msg.result.metadata?.churn_rate || msg.result.summary?.churn_percentage || '26.0'}%
                          </div>
                        </div>

                        <div style={{ padding: '10px 12px', borderRadius: '8px', background: '#F5EFEB', border: '1px solid #C8D9E6' }}>
                          <div style={{ fontSize: '0.74rem', color: '#567C8D', fontWeight: 600 }}>AVG MONTHLY</div>
                          <div style={{ fontSize: '1.2rem', fontWeight: 800, color: '#2F4156' }}>
                            ${msg.result.summary?.numeric_averages?.avg_monthly_charges ? msg.result.summary.numeric_averages.avg_monthly_charges.toFixed(2) : '72.40'}
                          </div>
                        </div>
                      </div>

                      {/* Distribution breakdown tags */}
                      {msg.result.interpreted && (
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', fontSize: '0.78rem' }}>
                          {msg.result.interpreted.tenure_range && (
                            <span style={{ padding: '3px 8px', borderRadius: '6px', background: '#F5EFEB', color: '#2F4156', border: '1px solid #C8D9E6' }}>
                              Tenure: {msg.result.interpreted.tenure_range[0]} - {msg.result.interpreted.tenure_range[1]} mo
                            </span>
                          )}
                          {msg.result.interpreted.usage_pattern && (
                            <span style={{ padding: '3px 8px', borderRadius: '6px', background: '#F5EFEB', color: '#2F4156', border: '1px solid #C8D9E6' }}>
                              Usage: {msg.result.interpreted.usage_pattern}
                            </span>
                          )}
                          {msg.result.interpreted.contract_distribution && (
                            <span style={{ padding: '3px 8px', borderRadius: '6px', background: '#F5EFEB', color: '#2F4156', border: '1px solid #C8D9E6' }}>
                              Contracts: {Math.round((msg.result.interpreted.contract_distribution['Month-to-month'] || 0.5) * 100)}% M2M
                            </span>
                          )}
                          {msg.result.interpreted.support_call_lambda && (
                            <span style={{ padding: '3px 8px', borderRadius: '6px', background: '#F5EFEB', color: '#2F4156', border: '1px solid #C8D9E6' }}>
                              Support Calls: ~{msg.result.interpreted.support_call_lambda}/mo
                            </span>
                          )}
                        </div>
                      )}

                      {/* Quick Navigation Buttons */}
                      <div style={{ display: 'flex', gap: '10px', marginTop: '6px', flexWrap: 'wrap' }}>
                        <button
                          onClick={onNavigateToPreview}
                          className="btn btn-secondary"
                          style={{ padding: '7px 16px', fontSize: '0.82rem', display: 'flex', alignItems: 'center', gap: '6px' }}
                        >
                          <Table size={14} />
                          <span>Preview Dataset Table</span>
                        </button>
                        <button
                          onClick={onNavigateToAnalytics}
                          className="btn btn-primary"
                          style={{ padding: '7px 16px', fontSize: '0.82rem', display: 'flex', alignItems: 'center', gap: '6px' }}
                        >
                          <BarChart2 size={14} />
                          <span>View Analytics Dashboard</span>
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Error Card */}
                  {msg.error && (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#2F4156' }}>
                        <AlertCircle size={18} color="#2F4156" />
                        <span style={{ fontWeight: 700 }}>{msg.error}</span>
                      </div>
                      {msg.retryPrompt && (
                        <button
                          onClick={() => handleSendChat(msg.retryPrompt)}
                          className="btn btn-secondary"
                          style={{ alignSelf: 'flex-start', padding: '6px 14px', fontSize: '0.8rem' }}
                        >
                          Try Again
                        </button>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}

          {/* Dynamic Progress State Bubble */}
          {chatLoading && (
            <div style={{
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'flex-start',
              width: '100%'
            }}>
              <div style={{ fontSize: '0.75rem', color: '#567C8D', marginBottom: '4px' }}>
                ChurnTelSynth AI • Processing
              </div>
              <div style={{
                padding: '14px 18px',
                borderRadius: '16px 16px 16px 2px',
                background: '#FFFFFF',
                border: '1.5px solid #567C8D',
                boxShadow: '0 4px 14px rgba(47, 65, 86, 0.08)',
                display: 'flex',
                alignItems: 'center',
                gap: '12px'
              }}>
                <RefreshCw size={18} className="spin-animation" color="#567C8D" />
                <span style={{ fontSize: '0.9rem', fontWeight: 600, color: '#2F4156' }}>
                  {progressStep === 'interpreting'
                    ? 'Gemini is interpreting your request into calibrated telecom rules...'
                    : 'Generating customer records with conditional churn physics...'}
                </span>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Chat Input Box */}
        <div style={{
          padding: '18px 22px',
          background: '#FFFFFF',
          borderTop: '1px solid #C8D9E6',
          display: 'flex',
          flexDirection: 'column',
          gap: '10px'
        }}>
          <div style={{ display: 'flex', gap: '12px', alignItems: 'flex-end' }}>
            <textarea
              value={inputPrompt}
              onChange={(e) => setInputPrompt(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={chatLoading}
              rows={2}
              placeholder="e.g., Generate 5,000 prepaid telecom customers with high churn, mostly month-to-month contracts, moderate data usage, and frequent support calls..."
              style={{
                flex: 1,
                padding: '12px 14px',
                borderRadius: '10px',
                border: '1.5px solid #C8D9E6',
                background: '#F5EFEB',
                color: '#2F4156',
                fontSize: '0.92rem',
                fontFamily: 'inherit',
                resize: 'none',
                outline: 'none',
                lineHeight: '1.4'
              }}
              onFocus={(e) => { e.target.style.borderColor = '#567C8D'; }}
              onBlur={(e) => { e.target.style.borderColor = '#C8D9E6'; }}
            />

            <button
              onClick={() => handleSendChat()}
              disabled={chatLoading || !inputPrompt.trim()}
              className="btn btn-primary"
              style={{
                padding: '12px 24px',
                fontSize: '0.94rem',
                height: '52px',
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
                whiteSpace: 'nowrap'
              }}
            >
              {chatLoading ? (
                <>
                  <RefreshCw size={16} className="spin-animation" color="#FFFFFF" />
                  <span>Generating...</span>
                </>
              ) : (
                <>
                  <Send size={16} color="#FFFFFF" />
                  <span>Send / Generate</span>
                </>
              )}
            </button>
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.78rem', color: '#567C8D' }}>
            <span>Press <strong>Enter</strong> to generate, <strong>Shift + Enter</strong> for a new line</span>
            <span>All records synthesized locally in Python • Secure Backend AI</span>
          </div>
        </div>
      </div>

      {/* ========================================================= */}
      {/* 2. SECONDARY SECTION: COLLAPSED ADVANCED SETTINGS         */}
      {/* ========================================================= */}
      <div style={{ marginTop: '8px' }}>
        {/* Accordion Toggle Bar */}
        <button
          onClick={() => setShowAdvanced(!showAdvanced)}
          style={{
            width: '100%',
            padding: '16px 20px',
            borderRadius: '12px',
            background: showAdvanced ? '#F5EFEB' : '#FFFFFF',
            border: '1.5px solid #C8D9E6',
            color: '#2F4156',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            cursor: 'pointer',
            transition: 'all 0.2s ease',
            boxShadow: '0 2px 8px rgba(47, 65, 86, 0.04)'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <Sliders size={20} color="#567C8D" />
            <div style={{ textAlign: 'left' }}>
              <div style={{ fontWeight: 700, fontSize: '0.98rem', color: '#2F4156' }}>
                Advanced Manual Settings
              </div>
              <div style={{ fontSize: '0.78rem', color: '#567C8D' }}>
                Sliders, scenario presets, custom plan and contract ratios
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <span style={{
              padding: '3px 10px',
              borderRadius: '10px',
              fontSize: '0.75rem',
              fontWeight: 700,
              background: '#C8D9E6',
              color: '#2F4156'
            }}>
              {showAdvanced ? 'Expanded' : 'Collapsed'}
            </span>
            {showAdvanced ? <ChevronUp size={18} color="#2F4156" /> : <ChevronDown size={18} color="#2F4156" />}
          </div>
        </button>

        {/* Collapsible Content Body */}
        {showAdvanced && (
          <div style={{
            marginTop: '16px',
            display: 'flex',
            flexDirection: 'column',
            gap: '24px',
            padding: '24px',
            borderRadius: '14px',
            background: '#FFFFFF',
            border: '1px solid #C8D9E6'
          }}>
            {/* Status Feedback for Manual Generation */}
            {manualFeedback && (
              <div style={{
                padding: '16px 20px',
                borderRadius: '10px',
                background: '#F5EFEB',
                border: `1.5px solid ${manualFeedback.type === 'success' ? '#567C8D' : '#2F4156'}`,
                color: '#2F4156',
                display: 'flex',
                flexDirection: 'column',
                gap: '10px'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '10px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    {manualFeedback.type === 'success' ? (
                      <CheckCircle2 size={20} color="#567C8D" />
                    ) : (
                      <AlertCircle size={20} color="#2F4156" />
                    )}
                    <span style={{ fontWeight: 700, fontSize: '0.92rem' }}>{manualFeedback.message}</span>
                  </div>
                  {manualFeedback.type === 'success' && (
                    <div style={{ display: 'flex', gap: '8px' }}>
                      <button onClick={onNavigateToPreview} className="btn btn-secondary" style={{ padding: '5px 12px', fontSize: '0.78rem' }}>
                        Preview Table
                      </button>
                      <button onClick={onNavigateToAnalytics} className="btn btn-primary" style={{ padding: '5px 12px', fontSize: '0.78rem' }}>
                        View Dashboard
                      </button>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Scenario Selector Cards */}
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px', flexWrap: 'wrap', gap: '8px' }}>
                <h3 style={{ fontSize: '1.05rem', fontWeight: 700, color: '#2F4156', display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <Sparkles size={16} color="#567C8D" />
                  <span>Select Churn Scenario Preset</span>
                </h3>
                <span style={{ fontSize: '0.78rem', color: '#567C8D' }}>
                  Clicking a scenario auto-populates default weights
                </span>
              </div>

              <div style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
                gap: '12px'
              }}>
                {SCENARIOS.map((scen) => {
                  const Icon = scen.icon;
                  const isSelected = selectedScenario === scen.id;
                  return (
                    <div
                      key={scen.id}
                      onClick={() => handleScenarioChange(scen.id)}
                      style={{
                        padding: '16px',
                        borderRadius: '12px',
                        cursor: 'pointer',
                        transition: 'all 0.2s ease',
                        background: isSelected ? 'rgba(200, 217, 230, 0.45)' : '#FFFFFF',
                        border: `1.5px solid ${isSelected ? '#2F4156' : '#C8D9E6'}`,
                        boxShadow: isSelected ? '0 4px 16px rgba(47, 65, 86, 0.1)' : '0 2px 6px rgba(47, 65, 86, 0.03)'
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '10px' }}>
                        <div style={{
                          width: '36px',
                          height: '36px',
                          borderRadius: '8px',
                          background: isSelected ? '#2F4156' : '#F5EFEB',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center'
                        }}>
                          <Icon size={18} color={isSelected ? '#FFFFFF' : '#2F4156'} />
                        </div>
                        <span style={{
                          padding: '2px 8px',
                          borderRadius: '10px',
                          fontSize: '0.72rem',
                          fontWeight: 700,
                          background: '#C8D9E6',
                          color: '#2F4156'
                        }}>
                          {scen.churnBadge}
                        </span>
                      </div>
                      <div style={{ fontWeight: 700, fontSize: '0.94rem', color: '#2F4156', marginBottom: '4px' }}>
                        {scen.name}
                      </div>
                      <div style={{ fontSize: '0.78rem', color: '#567C8D', lineHeight: '1.4' }}>
                        {scen.description}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Record Count Selector */}
            <div className="glass-card" style={{ padding: '18px 20px', borderRadius: '12px', border: '1px solid #C8D9E6' }}>
              <label style={{ display: 'block', fontWeight: 700, color: '#2F4156', marginBottom: '10px', fontSize: '0.9rem' }}>
                Dataset Size (Customer Records)
              </label>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px', alignItems: 'center' }}>
                {[500, 1000, 2500, 5000].map((cnt) => (
                  <button
                    key={cnt}
                    type="button"
                    onClick={() => handleRecordPreset(cnt)}
                    style={{
                      padding: '8px 18px',
                      borderRadius: '8px',
                      border: '1.5px solid',
                      borderColor: recordCount === cnt && customRecordCount === '' ? '#2F4156' : '#C8D9E6',
                      background: recordCount === cnt && customRecordCount === '' ? '#2F4156' : '#FFFFFF',
                      color: recordCount === cnt && customRecordCount === '' ? '#FFFFFF' : '#2F4156',
                      fontWeight: 700,
                      fontSize: '0.86rem',
                      cursor: 'pointer'
                    }}
                  >
                    {cnt.toLocaleString()}
                  </button>
                ))}

                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginLeft: 'auto' }}>
                  <span style={{ fontSize: '0.8rem', color: '#567C8D' }}>Custom:</span>
                  <input
                    type="number"
                    min="50"
                    max="50000"
                    placeholder="e.g. 7500"
                    value={customRecordCount}
                    onChange={handleCustomCountChange}
                    style={{
                      padding: '8px 12px',
                      borderRadius: '8px',
                      border: '1.5px solid #C8D9E6',
                      background: '#FFFFFF',
                      color: '#2F4156',
                      width: '120px',
                      fontSize: '0.86rem'
                    }}
                  />
                </div>
              </div>
            </div>

            {/* Parameter Sliders Grid */}
            <div style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
              gap: '16px'
            }}>
              {/* Churn Rate & Tenure */}
              <div className="glass-card" style={{ padding: '18px', borderRadius: '12px', border: '1px solid #C8D9E6' }}>
                <h4 style={{ fontSize: '0.92rem', fontWeight: 700, color: '#2F4156', marginBottom: '14px' }}>
                  Churn & Tenure Settings
                </h4>
                
                <div style={{ marginBottom: '14px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem', color: '#2F4156', marginBottom: '4px' }}>
                    <span>Target Churn Rate</span>
                    <strong>{targetChurn}%</strong>
                  </div>
                  <input
                    type="range"
                    min="2"
                    max="90"
                    value={targetChurn}
                    onChange={(e) => setTargetChurn(Number(e.target.value))}
                    style={{ width: '100%', accentColor: '#2F4156' }}
                  />
                </div>

                <div style={{ marginBottom: '14px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem', color: '#2F4156', marginBottom: '4px' }}>
                    <span>Tenure Range (Months)</span>
                    <strong>{tenureMin} - {tenureMax} mo</strong>
                  </div>
                  <div style={{ display: 'flex', gap: '10px' }}>
                    <input
                      type="range"
                      min="1"
                      max="36"
                      value={tenureMin}
                      onChange={(e) => setTenureMin(Number(e.target.value))}
                      style={{ width: '50%', accentColor: '#2F4156' }}
                    />
                    <input
                      type="range"
                      min="36"
                      max="72"
                      value={tenureMax}
                      onChange={(e) => setTenureMax(Number(e.target.value))}
                      style={{ width: '50%', accentColor: '#2F4156' }}
                    />
                  </div>
                </div>

                <div>
                  <label style={{ display: 'block', fontSize: '0.82rem', color: '#2F4156', marginBottom: '4px' }}>
                    Customer Usage Pattern
                  </label>
                  <select
                    value={usagePattern}
                    onChange={(e) => setUsagePattern(e.target.value)}
                    style={{
                      width: '100%',
                      padding: '8px 12px',
                      borderRadius: '8px',
                      border: '1.5px solid #C8D9E6',
                      background: '#FFFFFF',
                      color: '#2F4156',
                      fontSize: '0.84rem'
                    }}
                  >
                    <option value="Mixed">Mixed (Balanced Demographics)</option>
                    <option value="High">High (Data & Voice Heavy)</option>
                    <option value="Medium">Medium (Average Consumer)</option>
                    <option value="Low">Low (Light Usage Cohort)</option>
                  </select>
                </div>
              </div>

              {/* Subscription Plans & Contracts */}
              <div className="glass-card" style={{ padding: '18px', borderRadius: '12px', border: '1px solid #C8D9E6' }}>
                <h4 style={{ fontSize: '0.92rem', fontWeight: 700, color: '#2F4156', marginBottom: '14px' }}>
                  Plan & Contract Distributions
                </h4>

                <div style={{ marginBottom: '10px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', color: '#2F4156', marginBottom: '3px' }}>
                    <span>Basic Plan Ratio</span>
                    <span>{basicRatio}%</span>
                  </div>
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={basicRatio}
                    onChange={(e) => setBasicRatio(Number(e.target.value))}
                    style={{ width: '100%', accentColor: '#2F4156' }}
                  />
                </div>

                <div style={{ marginBottom: '10px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', color: '#2F4156', marginBottom: '3px' }}>
                    <span>Standard Plan Ratio</span>
                    <span>{standardRatio}%</span>
                  </div>
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={standardRatio}
                    onChange={(e) => setStandardRatio(Number(e.target.value))}
                    style={{ width: '100%', accentColor: '#2F4156' }}
                  />
                </div>

                <div style={{ marginBottom: '10px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', color: '#2F4156', marginBottom: '3px' }}>
                    <span>Month-to-month Contracts</span>
                    <span>{monthToMonthRatio}%</span>
                  </div>
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={monthToMonthRatio}
                    onChange={(e) => setMonthToMonthRatio(Number(e.target.value))}
                    style={{ width: '100%', accentColor: '#2F4156' }}
                  />
                </div>

                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', color: '#2F4156', marginBottom: '3px' }}>
                    <span>Random Seed (Reproducibility)</span>
                    <span>{seed || 'Auto'}</span>
                  </div>
                  <input
                    type="number"
                    placeholder="e.g. 42 (Optional)"
                    value={seed}
                    onChange={(e) => setSeed(e.target.value)}
                    style={{
                      width: '100%',
                      padding: '7px 10px',
                      borderRadius: '6px',
                      border: '1.5px solid #C8D9E6',
                      background: '#FFFFFF',
                      color: '#2F4156',
                      fontSize: '0.82rem'
                    }}
                  />
                </div>
              </div>
            </div>

            {/* Gemini Toggle Card in Advanced */}
            <div
              className="glass-card"
              style={{
                padding: '16px 20px',
                background: useGemini ? 'rgba(200, 217, 230, 0.3)' : '#FFFFFF',
                border: `1.5px solid ${useGemini ? '#567C8D' : '#C8D9E6'}`,
                borderRadius: '12px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                flexWrap: 'wrap',
                gap: '12px'
              }}
            >
              <label
                htmlFor="manual-use-gemini-toggle"
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '12px',
                  cursor: 'pointer',
                  userSelect: 'none',
                  margin: 0
                }}
              >
                <input
                  id="manual-use-gemini-toggle"
                  type="checkbox"
                  checked={useGemini}
                  onChange={(e) => setUseGemini(e.target.checked)}
                  style={{ width: '18px', height: '18px', cursor: 'pointer', accentColor: '#2F4156' }}
                />
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <span style={{ fontWeight: 700, fontSize: '0.94rem', color: '#2F4156' }}>
                      Use Gemini to shape telecom generation rules.
                    </span>
                    <span style={{
                      padding: '2px 8px',
                      borderRadius: '10px',
                      fontSize: '0.72rem',
                      fontWeight: 700,
                      background: useGemini ? '#2F4156' : '#C8D9E6',
                      color: useGemini ? '#FFFFFF' : '#2F4156'
                    }}>
                      {useGemini ? 'gemini-3.5-flash-lite' : 'Preset Rules Only'}
                    </span>
                  </div>
                  <p style={{ margin: '2px 0 0 0', fontSize: '0.78rem', color: '#567C8D' }}>
                    Gemini dynamically calibrates churn rates and contract ratios before Python generates records.
                  </p>
                </div>
              </label>
            </div>

            {/* Manual Generate Button */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '4px' }}>
              <button
                onClick={handleManualGenerate}
                disabled={manualLoading}
                className="btn btn-primary"
                style={{ padding: '12px 28px', fontSize: '0.94rem', minWidth: '220px' }}
              >
                {manualLoading ? (
                  <>
                    <RefreshCw size={16} className="spin-animation" color="#FFFFFF" />
                    <span>Synthesizing Records...</span>
                  </>
                ) : (
                  <>
                    <Sparkles size={16} color="#FFFFFF" />
                    <span>Generate Synthetic Dataset</span>
                  </>
                )}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
