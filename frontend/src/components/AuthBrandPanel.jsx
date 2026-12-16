import React from 'react';
import { Radio, ShieldCheck, Cpu, BarChart3, BrainCircuit } from 'lucide-react';

export default function AuthBrandPanel() {
  const highlights = [
    {
      icon: Cpu,
      title: 'Calibrated Telecom Synthesis',
      desc: 'Generate 17 correlated customer usage, contract, and churn attributes.',
    },
    {
      icon: BarChart3,
      title: 'Interactive Churn Analytics',
      desc: 'Explore plan distributions, tenure curves, and revenue drivers.',
    },
    {
      icon: BrainCircuit,
      title: 'Leak-Proof ML Benchmarking',
      desc: 'Evaluate Random Forest, Logistic Regression, and Gradient Boosting.',
    },
  ];

  return (
    <div className="auth-brand-panel">
      <div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '22px' }}>
          <div style={{
            background: 'rgba(200, 217, 230, 0.2)',
            border: '1px solid rgba(200, 217, 230, 0.35)',
            padding: '10px',
            borderRadius: '12px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}>
            <Radio size={24} color="#FFFFFF" />
          </div>
          <div>
            <div style={{ fontSize: '1.25rem', fontWeight: 800, letterSpacing: '-0.02em' }}>
              ChurnTelSynth AI
            </div>
            <div style={{
              fontSize: '0.72rem',
              color: '#C8D9E6',
              fontWeight: 700,
              textTransform: 'uppercase',
              letterSpacing: '0.08em',
            }}>
              AI Telecom GenLab
            </div>
          </div>
        </div>

        <h2 style={{ fontSize: '1.45rem', fontWeight: 800, lineHeight: 1.3, marginBottom: '10px' }}>
          Synthetic Telecom Usage &amp; Churn Intelligence
        </h2>
        <p style={{ fontSize: '0.88rem', color: '#C8D9E6', lineHeight: 1.55, margin: 0 }}>
          Sign in to configure realistic telecom customer cohorts, test churn prediction models, and export ML-ready datasets.
        </p>
      </div>

      <div className="auth-brand-highlights" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
        {highlights.map((item) => {
          const Icon = item.icon;
          return (
            <div
              key={item.title}
              style={{
                display: 'flex',
                alignItems: 'flex-start',
                gap: '12px',
                padding: '12px 14px',
                borderRadius: '12px',
                background: 'rgba(255, 255, 255, 0.08)',
                border: '1px solid rgba(200, 217, 230, 0.2)',
              }}
            >
              <Icon size={18} color="#C8D9E6" style={{ flexShrink: 0, marginTop: '2px' }} />
              <div>
                <div style={{ fontSize: '0.86rem', fontWeight: 700, color: '#FFFFFF' }}>
                  {item.title}
                </div>
                <div style={{ fontSize: '0.78rem', color: '#C8D9E6', lineHeight: 1.4, marginTop: '2px' }}>
                  {item.desc}
                </div>
              </div>
            </div>
          );
        })}
      </div>

      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '8px',
        fontSize: '0.76rem',
        color: '#C8D9E6',
        paddingTop: '12px',
        borderTop: '1px solid rgba(200, 217, 230, 0.2)',
      }}>
        <ShieldCheck size={16} color="#C8D9E6" />
        <span>Protected by Argon2id hashing &amp; HttpOnly JWT sessions</span>
      </div>
    </div>
  );
}
