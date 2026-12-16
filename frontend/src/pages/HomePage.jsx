import React from 'react';
import { 
  Cpu, 
  BrainCircuit, 
  BarChart, 
  ArrowRight, 
  Sliders, 
  FileSpreadsheet, 
  Layers,
  Sparkles
} from 'lucide-react';

export default function HomePage({ onNavigateToGenerator }) {
  const features = [
    {
      title: '17 Realistic Attributes',
      desc: 'Generates Customer ID, demographics, subscription plans, usage metrics (GB, calls, SMS), support complaints, and payment friction.',
      icon: Layers,
      color: '#2F4156'
    },
    {
      title: 'Causal Churn Modeling',
      desc: 'Employs calibrated logistic-sigmoid link functions and behavioral physics—not detached random numbers.',
      icon: Cpu,
      color: '#567C8D'
    },
    {
      title: '5 Pre-built Scenarios',
      desc: 'Simulate High Churn, Low Churn, Premium VIP Plans, New Plan Launches, and Heterogeneous Mixed Usage with one click.',
      icon: Sliders,
      color: '#567C8D'
    },
    {
      title: 'ML Benchmarking Suite',
      desc: 'Train Logistic Regression, Random Forest, and Gradient Boosting models directly on synthetic samples with leak-proof splits.',
      icon: BrainCircuit,
      color: '#2F4156'
    },
    {
      title: 'Interactive Analytics',
      desc: 'Visual dashboards for plan distributions, tenure vs churn curves, billing histograms, and feature importance drivers.',
      icon: BarChart,
      color: '#567C8D'
    },
    {
      title: 'Dual Export Engine',
      desc: 'Instantly download your generated datasets in standards-compliant CSV and Microsoft Excel (.xlsx) formats.',
      icon: FileSpreadsheet,
      color: '#2F4156'
    }
  ];

  const attributesList = [
    { name: 'Customer ID', type: 'String (UUID/SYN-TEL-*)', role: 'Unique identifier' },
    { name: 'Age', type: 'Integer (18-85)', role: 'Demographic factor' },
    { name: 'Gender', type: 'Categorical', role: 'Male, Female, Non-Binary' },
    { name: 'Location', type: 'Categorical', role: 'State/Region markets' },
    { name: 'Subscription Plan', type: 'Categorical', role: 'Basic, Standard, Premium' },
    { name: 'Tenure (Months)', type: 'Integer (1-72)', role: 'Customer loyalty indicator' },
    { name: 'Monthly Charges', type: 'Float ($25 - $150+)', role: 'Price sensitivity signal' },
    { name: 'Total Charges', type: 'Float', role: 'Lifetime customer billing' },
    { name: 'Data Usage (GB)', type: 'Float (0.5 - 250+ GB)', role: 'Plan bandwidth consumption' },
    { name: 'Call Minutes', type: 'Integer', role: 'Voice service usage' },
    { name: 'SMS Count', type: 'Integer', role: 'Messaging volume' },
    { name: 'Support Calls', type: 'Integer (0 - 12)', role: 'Service dissatisfaction / complaints' },
    { name: 'Payment Method', type: 'Categorical', role: 'Electronic Check, Auto Bank, Card, etc.' },
    { name: 'Payment Delays', type: 'Integer (0 - 5+)', role: 'Billing friction factor' },
    { name: 'Contract Type', type: 'Categorical', role: 'Month-to-month, 1-yr, 2-yr' },
    { name: 'Internet Service Type', type: 'Categorical', role: 'Fiber optic, DSL, 5G Wireless, None' },
    { name: 'Customer Churn', type: 'Binary Target (Yes/No)', role: 'Predictive ground-truth target' },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
      {/* Hero Banner with Nordic Navy/Teal gradient */}
      <div className="glass-card" style={{
        background: 'linear-gradient(135deg, #2F4156 0%, #3D5570 70%, #567C8D 100%)',
        border: '1px solid #567C8D',
        position: 'relative',
        overflow: 'hidden',
        padding: '38px',
        boxShadow: '0 8px 32px rgba(47, 65, 86, 0.22)'
      }}>
        <div style={{
          position: 'absolute',
          top: '-70px',
          right: '-50px',
          width: '340px',
          height: '340px',
          background: 'radial-gradient(circle, rgba(200, 217, 230, 0.25) 0%, transparent 70%)',
          borderRadius: '50%',
          pointerEvents: 'none'
        }} />

        <div style={{ 
          display: 'inline-flex', 
          alignItems: 'center', 
          gap: '8px', 
          padding: '6px 16px', 
          borderRadius: '30px', 
          background: 'rgba(200, 217, 230, 0.18)', 
          border: '1px solid #C8D9E6', 
          color: '#FFFFFF', 
          fontSize: '0.82rem', 
          fontWeight: 700, 
          marginBottom: '18px',
          boxShadow: '0 2px 8px rgba(0, 0, 0, 0.12)'
        }}>
          <Sparkles size={14} color="#C8D9E6" />
          <span>Generative AI for Telecom Customer Intelligence</span>
        </div>

        <h1 style={{ fontSize: '2.5rem', fontWeight: 800, letterSpacing: '-0.03em', lineHeight: 1.15, marginBottom: '16px', color: '#FFFFFF' }}>
          <span style={{ color: '#C8D9E6' }}>AI-Powered Synthetic Telecom</span> Usage & Churn Generator
        </h1>

        <p style={{ color: 'rgba(245, 239, 235, 0.9)', fontSize: '1.05rem', lineHeight: 1.6, maxWidth: '850px', marginBottom: '28px' }}>
          Telecom providers constantly introduce new subscription plans, tariff structures, and bundles.
          However, real customer churn data for untested plan designs is scarce or heavily restricted by GDPR.
          <strong style={{ color: '#FFFFFF' }}> ChurnTelSynth AI</strong> synthesizes high-fidelity, causal customer records across realistic lifecycle stages, allowing data science teams to stress-test machine learning churn models before rollout.
        </p>

        <div style={{ display: 'flex', gap: '14px', flexWrap: 'wrap' }}>
          <button onClick={onNavigateToGenerator} className="btn" style={{ background: '#FFFFFF', color: '#2F4156', padding: '12px 26px', fontSize: '0.96rem', fontWeight: 700, boxShadow: '0 4px 14px rgba(0,0,0,0.15)' }}>
            <span>Configure & Generate Dataset</span>
            <ArrowRight size={18} color="#2F4156" />
          </button>
        </div>
      </div>

      {/* Feature Grid */}
      <div>
        <h2 style={{ fontSize: '1.35rem', fontWeight: 700, marginBottom: '16px', color: '#2F4156', display: 'flex', alignItems: 'center', gap: '10px' }}>
          <Sparkles size={20} color="#567C8D" />
          <span>Core Architectural Capabilities</span>
        </h2>
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
          gap: '20px'
        }}>
          {features.map((feat, idx) => {
            const Icon = feat.icon;
            return (
              <div key={idx} className="glass-card" style={{ 
                background: '#FFFFFF',
                display: 'flex', 
                flexDirection: 'column', 
                gap: '12px',
                border: '1px solid #C8D9E6'
              }}>
                <div style={{
                  width: '42px',
                  height: '42px',
                  borderRadius: '12px',
                  background: '#F5EFEB',
                  border: '1px solid #C8D9E6',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: feat.color,
                  boxShadow: '0 2px 8px rgba(47, 65, 86, 0.06)'
                }}>
                  <Icon size={22} color={feat.color} />
                </div>
                <h3 style={{ fontSize: '1.05rem', fontWeight: 700, color: '#2F4156' }}>
                  {feat.title}
                </h3>
                <p style={{ fontSize: '0.86rem', color: '#567C8D', lineHeight: 1.5 }}>
                  {feat.desc}
                </p>
              </div>
            );
          })}
        </div>
      </div>

      {/* 17 Attributes Table / Breakdown */}
      <div className="glass-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '12px' }}>
          <div>
            <h2 style={{ fontSize: '1.25rem', fontWeight: 700, color: '#2F4156' }}>
              Telecom Data Schema (17 Mandatory Attributes)
            </h2>
            <p style={{ fontSize: '0.85rem', color: '#567C8D', marginTop: '4px' }}>
              Every generated record faithfully models the interdependencies between pricing, contract friction, service tier, support calls, and customer churn.
            </p>
          </div>
          <span className="badge badge-plan-standard" style={{ fontSize: '0.8rem', padding: '6px 14px' }}>
            Full Specification Adherence
          </span>
        </div>

        <div className="data-table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Attribute Name</th>
                <th>Data Type</th>
                <th>Semantic Role in Churn Likelihood</th>
              </tr>
            </thead>
            <tbody>
              {attributesList.map((attr, idx) => (
                <tr key={idx}>
                  <td style={{ color: '#2F4156', fontWeight: 700 }}>{idx + 1}</td>
                  <td style={{ fontWeight: 700, color: '#2F4156' }}>{attr.name}</td>
                  <td>
                    <span style={{
                      fontFamily: 'var(--font-mono)',
                      fontSize: '0.78rem',
                      background: '#F5EFEB',
                      border: '1px solid #C8D9E6',
                      padding: '3px 10px',
                      borderRadius: '4px',
                      color: '#2F4156',
                      fontWeight: 600
                    }}>
                      {attr.type}
                    </span>
                  </td>
                  <td style={{ color: '#567C8D' }}>{attr.role}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Workflow Steps */}
      <div className="glass-card">
        <h2 style={{ fontSize: '1.25rem', fontWeight: 700, marginBottom: '20px', color: '#2F4156' }}>
          End-to-End Operational Workflow
        </h2>
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
          gap: '16px'
        }}>
          {[
            { step: '1', title: 'Select Scenario', desc: 'Pick High Churn, Low Churn, Premium VIP, or New Launch.' },
            { step: '2', title: 'Tune Parameters', desc: 'Customize record volume, tenure ranges, and plan distributions.' },
            { step: '3', title: 'AI Generation', desc: 'Engine computes non-linear logit probabilities and balanced labels.' },
            { step: '4', title: 'Visual Analytics', desc: 'Inspect distributions, tenure curves, and churn correlations.' },
            { step: '5', title: 'Train ML Models', desc: 'Evaluate Random Forest, Logistic Regression, and GBM in real time.' },
            { step: '6', title: 'Export Data', desc: 'Download CSV or Excel files ready for enterprise pipelines.' },
          ].map((item, idx) => (
            <div key={idx} style={{
              background: '#FFFFFF',
              border: '1px solid #C8D9E6',
              borderRadius: '12px',
              padding: '18px',
              transition: 'all 0.2s ease',
              boxShadow: '0 2px 10px rgba(47, 65, 86, 0.05)'
            }}>
              <div style={{
                width: '32px',
                height: '32px',
                borderRadius: '50%',
                background: 'linear-gradient(135deg, #2F4156, #567C8D)',
                color: '#FFFFFF',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontWeight: 800,
                fontSize: '0.88rem',
                marginBottom: '12px',
                boxShadow: '0 3px 10px rgba(47, 65, 86, 0.2)'
              }}>
                {item.step}
              </div>
              <div style={{ fontWeight: 700, fontSize: '0.95rem', color: '#2F4156', marginBottom: '6px' }}>
                {item.title}
              </div>
              <div style={{ fontSize: '0.8rem', color: '#567C8D', lineHeight: 1.4 }}>
                {item.desc}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
