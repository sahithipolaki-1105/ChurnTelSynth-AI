import React from 'react';
import { 
  Home, 
  Cpu, 
  Table, 
  BarChart3, 
  BrainCircuit, 
  Radio, 
  Database,
  Sparkles
} from 'lucide-react';

export default function Sidebar({ activeTab, setActiveTab, activeRecords, currentScenario }) {
  const navItems = [
    { id: 'home', label: 'Overview & Guide', icon: Home, badge: null },
    { id: 'generator', label: 'Generate Dataset', icon: Cpu, badge: 'AI Engine' },
    { id: 'preview', label: 'Dataset Preview', icon: Table, badge: activeRecords ? `${activeRecords}` : null },
    { id: 'analytics', label: 'Analytics Dashboard', icon: BarChart3, badge: null },
    { id: 'model', label: 'Model Evaluation', icon: BrainCircuit, badge: 'ML Lab' },
  ];

  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <div className="brand-badge">
          <Radio size={22} color="#FFFFFF" />
        </div>
        <div>
          <div className="brand-title">ChurnTelSynth</div>
          <div className="brand-subtitle">AI Telecom GenLab</div>
        </div>
      </div>

      <div style={{ padding: '16px 20px 0 20px' }}>
        <div style={{
          background: 'rgba(86, 124, 141, 0.25)',
          border: '1px solid rgba(200, 217, 230, 0.3)',
          borderRadius: '12px',
          padding: '10px 14px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          boxShadow: '0 2px 8px rgba(0, 0, 0, 0.15)'
        }}>
          <div>
            <div style={{ fontSize: '0.72rem', color: '#C8D9E6', textTransform: 'uppercase', letterSpacing: '0.05em', fontWeight: 700 }}>Active Profile</div>
            <div style={{ fontSize: '0.86rem', fontWeight: 700, color: '#FFFFFF', textTransform: 'capitalize' }}>
              {currentScenario ? currentScenario.replace('_', ' ') : 'Mixed Usage'}
            </div>
          </div>
          <Sparkles size={16} color="#C8D9E6" />
        </div>
      </div>

      <ul className="nav-list">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <li
              key={item.id}
              className={`nav-item ${isActive ? 'active' : ''}`}
              onClick={() => setActiveTab(item.id)}
            >
              <Icon size={18} className="nav-icon" color={isActive ? '#C8D9E6' : '#C8D9E6'} />
              <span style={{ flex: 1, color: isActive ? '#FFFFFF' : '#C8D9E6' }}>{item.label}</span>
              {item.badge && (
                <span style={{
                  fontSize: '0.7rem',
                  padding: '2px 8px',
                  borderRadius: '20px',
                  background: isActive ? '#C8D9E6' : 'rgba(34, 48, 64, 0.8)',
                  color: isActive ? '#2F4156' : '#C8D9E6',
                  fontWeight: 700,
                  border: isActive ? 'none' : '1px solid rgba(200, 217, 230, 0.25)'
                }}>
                  {item.badge}
                </span>
              )}
            </li>
          );
        })}
      </ul>

      <div className="sidebar-footer">
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontWeight: 600, color: '#FFFFFF' }}>
          <Database size={14} color="#C8D9E6" />
          <span>Synthetic Engine v1.0</span>
        </div>
        <div style={{ color: 'rgba(200, 217, 230, 0.75)' }}>17 Calibrated Telecom Features</div>
        <div style={{ color: '#C8D9E6', fontSize: '0.68rem', marginTop: '4px' }}>
          ML-Ready • Anti-Leakage Split
        </div>
      </div>
    </aside>
  );
}
