import React, { useState, useEffect } from 'react';
import { 
  BarChart3, 
  PieChart as PieIcon, 
  TrendingDown, 
  Activity, 
  Users, 
  DollarSign, 
  Calendar, 
  Percent, 
  UserCheck, 
  UserX,
  RefreshCw,
  Layers,
  PhoneCall
} from 'lucide-react';
import { Doughnut, Bar, Line } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Title,
  Tooltip,
  Legend,
  Filler,
} from 'chart.js';
import { fetchDatasetSummary } from '../services/api';

// Register Chart.js components
ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

export default function AnalyticsPage({ datasetId = null, onNavigateToGenerator }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [emptyState, setEmptyState] = useState(false);

  const loadSummary = async () => {
    setLoading(true);
    setEmptyState(false);
    try {
      const res = await fetchDatasetSummary(datasetId);
      setData(res.summary);
    } catch (err) {
      if (err?.status === 404) {
        setEmptyState(true);
        setData(null);
      } else {
        console.error('Error loading analytics:', err);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSummary();
  }, [datasetId]);

  if (emptyState) {
    return (
      <div className="glass-card" style={{ textAlign: 'center', padding: '56px 24px', color: '#2F4156' }}>
        <BarChart3 size={34} color="#567C8D" style={{ margin: '0 auto 12px auto' }} />
        <h3 style={{ fontSize: '1.2rem', fontWeight: 700, marginBottom: '8px' }}>
          No Analytics Available Yet
        </h3>
        <p style={{ fontSize: '0.9rem', color: '#567C8D', marginBottom: '20px' }}>
          Generate your own synthetic telecom dataset to explore churn distributions, tenure curves, and revenue insights.
        </p>
        {onNavigateToGenerator && (
          <button onClick={onNavigateToGenerator} className="btn btn-primary">
            Go to Generate Dataset
          </button>
        )}
      </div>
    );
  }

  if (loading || !data) {
    return (
      <div style={{ textAlign: 'center', padding: '60px 20px', color: '#2F4156' }}>
        <RefreshCw size={28} color="#567C8D" className="spin-animation" style={{ margin: '0 auto 12px auto' }} />
        <div style={{ fontSize: '1.1rem', fontWeight: 600 }}>Loading telecom analytics telemetry...</div>
      </div>
    );
  }

  // 1. Subscription Plan Doughnut Chart
  const planChartData = {
    labels: Object.keys(data.plan_distribution || {}),
    datasets: [
      {
        data: Object.values(data.plan_distribution || {}),
        backgroundColor: ['#2F4156', '#567C8D', '#C8D9E6'],
        borderColor: '#FFFFFF',
        borderWidth: 2,
      },
    ],
  };

  // 2. Churn by Plan Bar Chart
  const planNames = ['Basic', 'Standard', 'Premium'];
  const churnByPlanData = {
    labels: planNames,
    datasets: [
      {
        label: 'Churn Rate (%)',
        data: planNames.map(p => data.churn_by_plan?.[p]?.churn_rate || 0),
        backgroundColor: [
          '#2F4156',
          '#567C8D',
          '#2F4156'
        ],
        borderColor: '#2F4156',
        borderWidth: 1,
        borderRadius: 6,
      },
    ],
  };

  // 3. Churn by Contract Type Bar Chart
  const contractNames = ['Month-to-month', 'One year', 'Two year'];
  const churnByContractData = {
    labels: contractNames,
    datasets: [
      {
        label: 'Churn Rate (%)',
        data: contractNames.map(c => data.churn_by_contract?.[c]?.churn_rate || 0),
        backgroundColor: [
          '#2F4156',
          '#567C8D',
          '#C8D9E6',
        ],
        borderColor: '#567C8D',
        borderWidth: 1,
        borderRadius: 6,
      },
    ],
  };

  // 4. Tenure vs Churn Line Chart
  const tenureGroups = data.tenure_vs_churn || [];
  const tenureChartData = {
    labels: tenureGroups.map(t => t.group),
    datasets: [
      {
        label: 'Churn Rate (%)',
        data: tenureGroups.map(t => t.churn_rate),
        fill: true,
        borderColor: '#2F4156',
        backgroundColor: 'rgba(200, 217, 230, 0.45)',
        tension: 0.35,
        pointBackgroundColor: '#567C8D',
        pointRadius: 4,
      },
    ],
  };

  // 5. Monthly Charges Histogram
  const chargeBins = data.monthly_charges_histogram || [];
  const chargeHistData = {
    labels: chargeBins.map(b => b.range),
    datasets: [
      {
        label: 'Customer Count',
        data: chargeBins.map(b => b.count),
        backgroundColor: 'rgba(86, 124, 141, 0.85)',
        borderColor: '#567C8D',
        borderWidth: 1,
        borderRadius: 6,
      },
    ],
  };

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        labels: {
          color: '#2F4156',
          font: { family: 'Plus Jakarta Sans', size: 12 },
        },
      },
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
      },
      y: {
        grid: { color: 'rgba(200, 217, 230, 0.45)' },
        ticks: { color: '#2F4156' },
      },
    },
  };

  const doughnutOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        position: 'bottom',
        labels: {
          color: '#2F4156',
          font: { family: 'Plus Jakarta Sans', size: 12 },
          boxWidth: 12,
        },
      },
    },
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '28px' }}>
      {/* Page Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '16px' }}>
        <div>
          <h1 className="page-title">
            <BarChart3 color="#2F4156" />
            <span>Data Visualization & Telecom Analytics</span>
          </h1>
          <p className="page-description">
            Comprehensive exploratory telemetry showcasing subscriber distribution, churn curves across contract and tenure tiers, and billing dynamics.
          </p>
        </div>

        <button onClick={loadSummary} className="btn btn-secondary">
          <RefreshCw size={15} color="#567C8D" />
          <span>Refresh Charts</span>
        </button>
      </div>

      {/* KPI Cards Grid */}
      <div className="stat-grid">
        {/* Total Customers */}
        <div className="stat-card">
          <div className="stat-title">
            <span>Total Customers</span>
            <Users size={16} color="#2F4156" />
          </div>
          <div className="stat-value">{data.total_customers.toLocaleString()}</div>
          <div className="stat-subtext">
            <span>100% synthetic personas</span>
          </div>
        </div>

        {/* Churn Rate % */}
        <div className="stat-card">
          <div className="stat-title">
            <span>Churn Rate</span>
            <Percent size={16} color="#567C8D" />
          </div>
          <div className="stat-value">
            {data.churn_percentage}%
          </div>
          <div className="stat-subtext">
            <span>Realized cancellation rate</span>
          </div>
        </div>

        {/* Churned Customers */}
        <div className="stat-card">
          <div className="stat-title">
            <span>Likely to Churn</span>
            <UserX size={16} color="#2F4156" />
          </div>
          <div className="stat-value">
            {data.churn_yes.toLocaleString()}
          </div>
          <div className="stat-subtext">
            <span>Class: Churn = Yes</span>
          </div>
        </div>

        {/* Retained Customers */}
        <div className="stat-card">
          <div className="stat-title">
            <span>Likely to Stay</span>
            <UserCheck size={16} color="#567C8D" />
          </div>
          <div className="stat-value">
            {data.churn_no.toLocaleString()}
          </div>
          <div className="stat-subtext">
            <span>Class: Churn = No</span>
          </div>
        </div>

        {/* Avg Monthly Charges */}
        <div className="stat-card">
          <div className="stat-title">
            <span>Avg Monthly Charge</span>
            <DollarSign size={16} color="#2F4156" />
          </div>
          <div className="stat-value">${data.numeric_averages?.avg_monthly_charges}</div>
          <div className="stat-subtext">
            <span>Total avg: ${data.numeric_averages?.avg_total_charges}</span>
          </div>
        </div>

        {/* Avg Tenure */}
        <div className="stat-card">
          <div className="stat-title">
            <span>Average Tenure</span>
            <Calendar size={16} color="#567C8D" />
          </div>
          <div className="stat-value">{data.numeric_averages?.avg_tenure} mo</div>
          <div className="stat-subtext">
            <span>Avg age: {data.numeric_averages?.avg_age} yrs</span>
          </div>
        </div>
      </div>

      {/* Row 1: Charts (Plan Doughnut + Churn by Plan Bar) */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '20px' }}>
        {/* Subscription Plan Distribution */}
        <div className="glass-card" style={{ height: '350px', display: 'flex', flexDirection: 'column' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
            <h3 style={{ fontSize: '1rem', fontWeight: 700, color: '#2F4156', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <PieIcon size={16} color="#2F4156" />
              <span>Subscription Plan Distribution</span>
            </h3>
            <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>Basic vs Standard vs Premium</span>
          </div>
          <div style={{ flex: 1, position: 'relative' }}>
            <Doughnut data={planChartData} options={doughnutOptions} />
          </div>
        </div>

        {/* Churn Rate by Plan */}
        <div className="glass-card" style={{ height: '350px', display: 'flex', flexDirection: 'column' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
            <h3 style={{ fontSize: '1rem', fontWeight: 700, color: '#2F4156', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <TrendingDown size={16} color="#567C8D" />
              <span>Churn Rate by Subscription Plan (%)</span>
            </h3>
            <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>Risk exposure per tier</span>
          </div>
          <div style={{ flex: 1, position: 'relative' }}>
            <Bar data={churnByPlanData} options={chartOptions} />
          </div>
        </div>
      </div>

      {/* Row 2: Charts (Tenure vs Churn Curve + Churn by Contract) */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '20px' }}>
        {/* Tenure vs Churn */}
        <div className="glass-card" style={{ height: '350px', display: 'flex', flexDirection: 'column' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
            <h3 style={{ fontSize: '1rem', fontWeight: 700, color: '#2F4156', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Activity size={16} color="#2F4156" />
              <span>Relationship: Customer Tenure vs Churn</span>
            </h3>
            <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>Longer tenure lowers churn</span>
          </div>
          <div style={{ flex: 1, position: 'relative' }}>
            <Line data={tenureChartData} options={chartOptions} />
          </div>
        </div>

        {/* Churn by Contract Type */}
        <div className="glass-card" style={{ height: '350px', display: 'flex', flexDirection: 'column' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
            <h3 style={{ fontSize: '1rem', fontWeight: 700, color: '#2F4156', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Layers size={16} color="#567C8D" />
              <span>Churn by Contract Type (%)</span>
            </h3>
            <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>Month-to-month vs 1/2 Year</span>
          </div>
          <div style={{ flex: 1, position: 'relative' }}>
            <Bar data={churnByContractData} options={chartOptions} />
          </div>
        </div>
      </div>

      {/* Row 3: Monthly Charges Distribution + Usage Pattern Averages */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '20px' }}>
        {/* Monthly Charges Histogram */}
        <div className="glass-card" style={{ height: '350px', display: 'flex', flexDirection: 'column' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
            <h3 style={{ fontSize: '1rem', fontWeight: 700, color: '#2F4156', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <DollarSign size={16} color="#2F4156" />
              <span>Monthly Charges Distribution</span>
            </h3>
            <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>Billing range breakdown</span>
          </div>
          <div style={{ flex: 1, position: 'relative' }}>
            <Bar data={chargeHistData} options={chartOptions} />
          </div>
        </div>

        {/* Customer Usage & Friction Averages Card */}
        <div className="glass-card" style={{ height: '350px', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <h3 style={{ fontSize: '1rem', fontWeight: 700, color: '#2F4156', display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '6px' }}>
              <PhoneCall size={16} color="#2F4156" />
              <span>Telecom Usage & Behavioral Telemetry</span>
            </h3>
            <p style={{ fontSize: '0.78rem', color: '#567C8D' }}>
              Cohort-wide average consumption metrics and friction indicators.
            </p>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '14px', marginTop: '12px' }}>
            <div style={{ background: '#F5EFEB', padding: '12px', borderRadius: '12px', border: '1px solid #C8D9E6' }}>
              <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>Avg Data Usage</span>
              <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#2F4156' }}>
                {data.numeric_averages?.avg_data_usage_gb} GB
              </div>
            </div>

            <div style={{ background: '#F5EFEB', padding: '12px', borderRadius: '12px', border: '1px solid #C8D9E6' }}>
              <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>Avg Voice Call</span>
              <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#567C8D' }}>
                {data.numeric_averages?.avg_call_minutes} mins
              </div>
            </div>

            <div style={{ background: '#F5EFEB', padding: '12px', borderRadius: '12px', border: '1px solid #C8D9E6' }}>
              <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>Avg SMS Messages</span>
              <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#2F4156' }}>
                {data.numeric_averages?.avg_sms_count} texts
              </div>
            </div>

            <div style={{ background: '#F5EFEB', padding: '12px', borderRadius: '12px', border: '1px solid #C8D9E6' }}>
              <span style={{ fontSize: '0.75rem', color: '#567C8D' }}>Avg Support Complaints</span>
              <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#567C8D' }}>
                {data.numeric_averages?.avg_support_calls} calls
              </div>
            </div>
          </div>

          <div style={{
            background: '#F5EFEB',
            border: '1px solid #C8D9E6',
            borderRadius: '10px',
            padding: '10px 14px',
            fontSize: '0.78rem',
            color: '#2F4156',
            marginTop: '10px'
          }}>
            Average Payment Billing Delays: <strong style={{ color: '#2F4156' }}>{data.numeric_averages?.avg_payment_delays} periods</strong>
          </div>
        </div>
      </div>
    </div>
  );
}
