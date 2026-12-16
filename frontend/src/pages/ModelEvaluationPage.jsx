import React, { useState, useEffect } from 'react';
import { 
  BrainCircuit, 
  Play, 
  CheckCircle2, 
  AlertCircle, 
  RefreshCw, 
  Award, 
  Target, 
  Activity, 
  Zap,
  TrendingUp
} from 'lucide-react';
import { Line, Bar } from 'react-chartjs-2';
import { trainModel } from '../services/api';

export default function ModelEvaluationPage({ activeRecords, datasetId = null, onNavigateToGenerator }) {
  const [selectedModel, setSelectedModel] = useState('random_forest');
  const [testSplit, setTestSplit] = useState(0.20);
  const [loading, setLoading] = useState(false);
  const [evaluation, setEvaluation] = useState(null);
  const [error, setError] = useState(null);
  const [emptyState, setEmptyState] = useState(false);
  
  // History comparison table of evaluated models
  const [comparisonHistory, setComparisonHistory] = useState([]);

  const modelOptions = [
    {
      id: 'random_forest',
      name: 'Random Forest Classifier',
      desc: 'Ensemble of balanced decision trees with feature importance calculation and non-linear split handling.',
      tag: 'Best Overall',
    },
    {
      id: 'logistic_regression',
      name: 'Logistic Regression',
      desc: 'Linear probabilistic classifier estimating log-odds of customer churn with balanced class weights.',
      tag: 'Fast & Explainable',
    },
    {
      id: 'gradient_boosting',
      name: 'Gradient Boosting (GBM)',
      desc: 'Sequential gradient boosted decision stumps optimizing pseudo-residuals for high predictive accuracy.',
      tag: 'High Precision',
    }
  ];

  const handleTrain = async (modelToTrain = selectedModel) => {
    setLoading(true);
    setError(null);
    setEmptyState(false);
    try {
      const res = await trainModel({
        model_name: modelToTrain,
        test_size: testSplit,
        random_state: 42,
        dataset_id: datasetId || undefined,
      });

      setEvaluation(res.evaluation);

      // Add to comparison history if not duplicate
      setComparisonHistory(prev => {
        const filtered = prev.filter(m => m.model_name !== res.evaluation.model_name);
        return [res.evaluation, ...filtered];
      });
    } catch (err) {
      if (err?.status === 404) {
        setEmptyState(true);
        setEvaluation(null);
      } else {
        setError(err.message || 'Model training failed.');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setComparisonHistory([]);
    setEvaluation(null);
    if (activeRecords > 0 || datasetId) {
      handleTrain('random_forest');
    } else {
      setEmptyState(true);
    }
  }, [datasetId, activeRecords]);

  // Feature Importance Bar Chart Data
  const fiList = evaluation?.feature_importance || [];
  const fiChartData = {
    labels: fiList.map(f => f.feature),
    datasets: [
      {
        label: 'Feature Importance (%)',
        data: fiList.map(f => f.importance),
        backgroundColor: fiList.map((_, i) => i % 2 === 0 ? '#2F4156' : '#567C8D'),
        borderColor: '#C8D9E6',
        borderWidth: 1,
        borderRadius: 6,
      },
    ],
  };

  const fiChartOptions = {
    indexAxis: 'y',
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: '#2F4156',
        titleColor: '#FFFFFF',
        bodyColor: '#F5EFEB',
        borderColor: '#C8D9E6',
        borderWidth: 1,
      },
    },
    scales: {
      x: {
        grid: { color: 'rgba(200, 217, 230, 0.45)' },
        ticks: { color: '#2F4156' },
        title: { display: true, text: 'Contribution %', color: '#567C8D' }
      },
      y: {
        grid: { color: 'rgba(200, 217, 230, 0.45)' },
        ticks: { color: '#2F4156', font: { weight: '600' } },
      },
    },
  };

  // ROC Curve Data
  const rocPoints = evaluation?.roc_curve || [];
  const rocChartData = {
    labels: rocPoints.map(p => p.fpr),
    datasets: [
      {
        label: `ROC Curve (AUC = ${evaluation?.metrics?.roc_auc})`,
        data: rocPoints.map(p => p.tpr),
        borderColor: '#2F4156',
        backgroundColor: 'rgba(200, 217, 230, 0.45)',
        fill: true,
        tension: 0.2,
        pointRadius: 2,
        pointBackgroundColor: '#567C8D',
      },
      {
        label: 'Random Guess (AUC = 0.50)',
        data: [0, 0.2, 0.4, 0.6, 0.8, 1.0],
        borderColor: 'rgba(86, 124, 141, 0.5)',
        borderDash: [5, 5],
        pointRadius: 0,
        fill: false,
      }
    ],
  };

  const rocChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        labels: { color: '#2F4156' }
      },
      tooltip: {
        backgroundColor: '#2F4156',
        titleColor: '#FFFFFF',
        bodyColor: '#F5EFEB',
        borderColor: '#C8D9E6',
        borderWidth: 1,
      }
    },
    scales: {
      x: {
        grid: { color: 'rgba(200, 217, 230, 0.45)' },
        ticks: { color: '#2F4156' },
        title: { display: true, text: 'False Positive Rate (FPR)', color: '#567C8D' }
      },
      y: {
        grid: { color: 'rgba(200, 217, 230, 0.45)' },
        ticks: { color: '#2F4156' },
        title: { display: true, text: 'True Positive Rate (Recall)', color: '#567C8D' }
      },
    },
  };

  const cm = evaluation?.confusion_matrix;

  if (emptyState) {
    return (
      <div className="glass-card" style={{ textAlign: 'center', padding: '56px 24px', color: '#2F4156' }}>
        <BrainCircuit size={34} color="#567C8D" style={{ margin: '0 auto 12px auto' }} />
        <h3 style={{ fontSize: '1.2rem', fontWeight: 700, marginBottom: '8px' }}>
          No Dataset Available for ML Training
        </h3>
        <p style={{ fontSize: '0.9rem', color: '#567C8D', marginBottom: '20px' }}>
          Generate a synthetic telecom dataset first to train and evaluate Random Forest, Logistic Regression, and Gradient Boosting models.
        </p>
        {onNavigateToGenerator && (
          <button onClick={onNavigateToGenerator} className="btn btn-primary">
            Go to Generate Dataset
          </button>
        )}
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '28px' }}>
      {/* Page Header */}
      <div>
        <h1 className="page-title">
          <BrainCircuit color="#2F4156" />
          <span>Machine Learning Churn Prediction Testing</span>
        </h1>
        <p className="page-description">
          Validate how effectively classification algorithms learn customer churn patterns from the generated synthetic telecom data. Evaluates accuracy, precision, recall, F1, ROC-AUC, and feature drivers.
        </p>
      </div>

      {/* Model Selection Tabs */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
        gap: '16px'
      }}>
        {modelOptions.map((m) => {
          const isSelected = selectedModel === m.id;
          return (
            <div
              key={m.id}
              onClick={() => { setSelectedModel(m.id); handleTrain(m.id); }}
              style={{
                background: '#FFFFFF',
                border: isSelected ? '2px solid #2F4156' : '1px solid #C8D9E6',
                borderRadius: '14px',
                padding: '18px',
                cursor: 'pointer',
                transition: 'all 0.25s ease',
                display: 'flex',
                flexDirection: 'column',
                gap: '8px',
                boxShadow: isSelected ? '0 6px 20px rgba(47, 65, 86, 0.14)' : '0 2px 8px rgba(47, 65, 86, 0.05)'
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontWeight: 800, fontSize: '1.05rem', color: isSelected ? '#2F4156' : '#2F4156' }}>{m.name}</span>
                <span style={{
                  fontSize: '0.72rem',
                  fontWeight: 700,
                  padding: '3px 10px',
                  borderRadius: '12px',
                  background: isSelected ? '#2F4156' : '#F5EFEB',
                  color: isSelected ? '#FFFFFF' : '#567C8D',
                  border: isSelected ? 'none' : '1px solid #C8D9E6'
                }}>
                  {m.tag}
                </span>
              </div>
              <p style={{ fontSize: '0.8rem', color: '#567C8D', lineHeight: 1.4, flex: 1 }}>
                {m.desc}
              </p>
              {isSelected && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.75rem', color: '#2F4156', fontWeight: 700 }}>
                  <CheckCircle2 size={14} color="#2F4156" />
                  <span>Active Evaluation Model</span>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Controls Bar */}
      <div className="glass-card" style={{ padding: '16px 22px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '16px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
            <span style={{ fontSize: '0.85rem', fontWeight: 600, color: '#2F4156' }}>Test Split Ratio:</span>
            {[0.15, 0.20, 0.25, 0.30].map(split => (
              <button
                key={split}
                onClick={() => setTestSplit(split)}
                className={`btn ${testSplit === split ? 'btn-primary' : 'btn-secondary'}`}
                style={{ padding: '6px 12px', fontSize: '0.78rem' }}
              >
                {Math.round(split * 100)}% Test / {Math.round((1 - split) * 100)}% Train
              </button>
            ))}
          </div>

          <button
            onClick={() => handleTrain(selectedModel)}
            disabled={loading}
            className="btn btn-primary"
            style={{ padding: '10px 22px' }}
          >
            {loading ? (
              <>
                <RefreshCw size={16} className="spin-animation" color="#FFFFFF" />
                <span>Training Model...</span>
              </>
            ) : (
              <>
                <Play size={16} color="#FFFFFF" />
                <span>Re-train Model</span>
              </>
            )}
          </button>
        </div>
      </div>

      {error && (
        <div style={{
          padding: '16px 20px',
          borderRadius: '12px',
          background: '#F5EFEB',
          border: '1px solid #2F4156',
          color: '#2F4156',
          display: 'flex',
          alignItems: 'center',
          gap: '12px'
        }}>
          <AlertCircle size={20} color="#2F4156" />
          <span>{error}</span>
        </div>
      )}

      {/* Evaluation Results */}
      {evaluation && (
        <>
          {/* Metrics Cards */}
          <div className="stat-grid">
            <div className="stat-card">
              <div className="stat-title">
                <span>Accuracy</span>
                <Award size={16} color="#2F4156" />
              </div>
              <div className="stat-value">{evaluation.metrics.accuracy}%</div>
              <div className="stat-subtext">Overall correct classifications</div>
            </div>

            <div className="stat-card">
              <div className="stat-title">
                <span>Precision</span>
                <Target size={16} color="#567C8D" />
              </div>
              <div className="stat-value">{evaluation.metrics.precision}%</div>
              <div className="stat-subtext">TP / (TP + FP)</div>
            </div>

            <div className="stat-card">
              <div className="stat-title">
                <span>Recall (Sensitivity)</span>
                <Activity size={16} color="#2F4156" />
              </div>
              <div className="stat-value">{evaluation.metrics.recall}%</div>
              <div className="stat-subtext">TP / (TP + FN)</div>
            </div>

            <div className="stat-card">
              <div className="stat-title">
                <span>F1-Score</span>
                <TrendingUp size={16} color="#567C8D" />
              </div>
              <div className="stat-value">{evaluation.metrics.f1_score}%</div>
              <div className="stat-subtext">Harmonic mean of Prec & Rec</div>
            </div>

            <div className="stat-card">
              <div className="stat-title">
                <span>ROC-AUC</span>
                <Zap size={16} color="#2F4156" />
              </div>
              <div className="stat-value">{evaluation.metrics.roc_auc}</div>
              <div className="stat-subtext">Area Under ROC Curve</div>
            </div>
          </div>

          {/* Row: Confusion Matrix + ROC Curve */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '20px' }}>
            {/* Confusion Matrix Card */}
            <div className="glass-card" style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <h3 style={{ fontSize: '1.05rem', fontWeight: 700, color: '#2F4156' }}>
                  Confusion Matrix ({evaluation.test_samples} Test Customers)
                </h3>
                <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>Classified vs Actual</span>
              </div>

              {cm && (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '12px', flex: 1 }}>
                  {/* True Negative */}
                  <div style={{
                    background: '#FFFFFF',
                    border: '1px solid #567C8D',
                    borderRadius: '12px',
                    padding: '16px',
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'center',
                    alignItems: 'center'
                  }}>
                    <span style={{ fontSize: '0.75rem', color: '#567C8D', textTransform: 'uppercase', fontWeight: 700 }}>
                      True Negative (TN)
                    </span>
                    <div style={{ fontSize: '2rem', fontWeight: 800, color: '#2F4156', margin: '4px 0' }}>
                      {cm.true_negative}
                    </div>
                    <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>
                      Correctly Stayed
                    </span>
                  </div>

                  {/* False Positive */}
                  <div style={{
                    background: '#F5EFEB',
                    border: '1px solid #C8D9E6',
                    borderRadius: '12px',
                    padding: '16px',
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'center',
                    alignItems: 'center'
                  }}>
                    <span style={{ fontSize: '0.75rem', color: '#567C8D', textTransform: 'uppercase', fontWeight: 700 }}>
                      False Positive (FP)
                    </span>
                    <div style={{ fontSize: '2rem', fontWeight: 800, color: '#567C8D', margin: '4px 0' }}>
                      {cm.false_positive}
                    </div>
                    <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>
                      Type I Error (False Alarm)
                    </span>
                  </div>

                  {/* False Negative */}
                  <div style={{
                    background: '#F5EFEB',
                    border: '1px solid #C8D9E6',
                    borderRadius: '12px',
                    padding: '16px',
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'center',
                    alignItems: 'center'
                  }}>
                    <span style={{ fontSize: '0.75rem', color: '#567C8D', textTransform: 'uppercase', fontWeight: 700 }}>
                      False Negative (FN)
                    </span>
                    <div style={{ fontSize: '2rem', fontWeight: 800, color: '#567C8D', margin: '4px 0' }}>
                      {cm.false_negative}
                    </div>
                    <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>
                      Type II Error (Missed Churn)
                    </span>
                  </div>

                  {/* True Positive */}
                  <div style={{
                    background: 'linear-gradient(135deg, rgba(86, 124, 141, 0.12), rgba(200, 217, 230, 0.45))',
                    border: '1px solid #2F4156',
                    borderRadius: '12px',
                    padding: '16px',
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'center',
                    alignItems: 'center'
                  }}>
                    <span style={{ fontSize: '0.75rem', color: '#2F4156', textTransform: 'uppercase', fontWeight: 700 }}>
                      True Positive (TP)
                    </span>
                    <div style={{ fontSize: '2rem', fontWeight: 800, color: '#2F4156', margin: '4px 0' }}>
                      {cm.true_positive}
                    </div>
                    <span style={{ fontSize: '0.75rem', color: '#2F4156' }}>
                      Correctly Identified Churn
                    </span>
                  </div>
                </div>
              )}
            </div>

            {/* ROC Curve Card */}
            <div className="glass-card" style={{ height: '380px', display: 'flex', flexDirection: 'column' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
                <h3 style={{ fontSize: '1.05rem', fontWeight: 700, color: '#2F4156' }}>
                  Receiver Operating Characteristic (ROC)
                </h3>
                <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>AUC: {evaluation.metrics.roc_auc}</span>
              </div>
              <div style={{ flex: 1, position: 'relative' }}>
                <Line data={rocChartData} options={rocChartOptions} />
              </div>
            </div>
          </div>

          {/* Feature Importance Bar Chart */}
          <div className="glass-card" style={{ height: '420px', display: 'flex', flexDirection: 'column' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
              <div>
                <h3 style={{ fontSize: '1.1rem', fontWeight: 700, color: '#2F4156' }}>
                  Top Churn Predictive Drivers (Feature Importance)
                </h3>
                <p style={{ fontSize: '0.8rem', color: '#567C8D' }}>
                  Quantifies which synthetic attributes contribute most heavily to the model's churn classification decision.
                </p>
              </div>
              <span className="badge badge-plan-standard">
                Model Explainability
              </span>
            </div>
            <div style={{ flex: 1, position: 'relative' }}>
              <Bar data={fiChartData} options={fiChartOptions} />
            </div>
          </div>

          {/* Model Comparison Table */}
          {comparisonHistory.length > 1 && (
            <div className="glass-card">
              <h3 style={{ fontSize: '1.1rem', fontWeight: 700, color: '#2F4156', marginBottom: '14px' }}>
                Comparative Model Leaderboard
              </h3>
              <div className="data-table-container">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Model Architecture</th>
                      <th>Accuracy</th>
                      <th>Precision</th>
                      <th>Recall</th>
                      <th>F1-Score</th>
                      <th>ROC-AUC</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparisonHistory.map((m, idx) => (
                      <tr key={idx}>
                        <td style={{ fontWeight: 700, color: '#2F4156' }}>{m.display_name}</td>
                        <td style={{ fontWeight: 600, color: '#2F4156' }}>{m.metrics.accuracy}%</td>
                        <td style={{ color: '#567C8D' }}>{m.metrics.precision}%</td>
                        <td style={{ color: '#567C8D' }}>{m.metrics.recall}%</td>
                        <td style={{ color: '#567C8D' }}>{m.metrics.f1_score}%</td>
                        <td style={{ fontWeight: 700, color: '#567C8D' }}>{m.metrics.roc_auc}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
