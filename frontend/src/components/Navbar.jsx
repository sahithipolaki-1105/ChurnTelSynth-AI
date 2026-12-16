import React, { useState } from 'react';
import { Download, FileSpreadsheet, PlusCircle, CheckCircle, UserCheck, LogOut } from 'lucide-react';
import { getExportCsvUrl, getExportExcelUrl, downloadDatasetCsv, downloadDatasetExcel } from '../services/api';

export default function Navbar({ activeRecords, currentScenario, onGenerateNew, metadata, user, onLogout }) {
  const [loggingOut, setLoggingOut] = useState(false);

  const handleDownloadCsv = (e) => {
    e.preventDefault();
    downloadDatasetCsv(activeRecords || 500);
  };

  const handleDownloadExcel = (e) => {
    e.preventDefault();
    downloadDatasetExcel(activeRecords || 500);
  };

  const handleLogoutClick = async () => {
    if (loggingOut || !onLogout) return;
    setLoggingOut(true);
    try {
      await onLogout();
    } finally {
      setLoggingOut(false);
    }
  };

  return (
    <header style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      flexWrap: 'wrap',
      gap: '12px',
      paddingBottom: '24px',
      marginBottom: '24px',
      borderBottom: '1px solid #C8D9E6'
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
        <div style={{
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
          background: '#FFFFFF',
          border: '1px solid #C8D9E6',
          padding: '7px 16px',
          borderRadius: '20px',
          fontSize: '0.82rem',
          color: '#2F4156',
          fontWeight: 600,
          boxShadow: '0 2px 8px rgba(47, 65, 86, 0.06)'
        }}>
          <CheckCircle size={15} color="#567C8D" />
          <span>Active Dataset: <strong style={{ color: '#2F4156' }}>{activeRecords.toLocaleString()} Records</strong></span>
        </div>

        {metadata?.churn_rate !== undefined && (
          <div style={{
            background: '#FFFFFF',
            border: '1px solid #C8D9E6',
            padding: '7px 16px',
            borderRadius: '20px',
            fontSize: '0.82rem',
            color: '#2F4156',
            fontWeight: 600,
            boxShadow: '0 2px 8px rgba(47, 65, 86, 0.06)'
          }}>
            Realized Churn: <strong style={{ color: '#567C8D' }}>{metadata.churn_rate}%</strong>
          </div>
        )}
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
        <a 
          href={getExportCsvUrl()} 
          download={`churn_synthetic_data_${activeRecords || 500}_records.csv`}
          onClick={handleDownloadCsv}
          className="btn btn-secondary"
          style={{ textDecoration: 'none' }}
          title="Download synthetic dataset as standard CSV (.csv)"
        >
          <Download size={16} color="#567C8D" />
          <span>Export CSV</span>
        </a>

        <a 
          href={getExportExcelUrl()} 
          download={`churn_synthetic_data_${activeRecords || 500}_records.xlsx`}
          onClick={handleDownloadExcel}
          className="btn btn-secondary"
          style={{ textDecoration: 'none' }}
          title="Download synthetic dataset as Excel spreadsheet (.xlsx)"
        >
          <FileSpreadsheet size={16} color="#2F4156" />
          <span>Export Excel</span>
        </a>

        <button 
          onClick={onGenerateNew}
          className="btn btn-primary"
        >
          <PlusCircle size={16} color="#FFFFFF" />
          <span>Generate New</span>
        </button>

        {user && (
          <div style={{
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            paddingLeft: '8px',
            marginLeft: '4px',
            borderLeft: '1px solid #C8D9E6'
          }}>
            <div
              title={user.email}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
                background: '#FFFFFF',
                border: '1px solid #C8D9E6',
                padding: '7px 14px',
                borderRadius: '20px',
                fontSize: '0.82rem',
                color: '#2F4156',
                fontWeight: 600,
                boxShadow: '0 2px 8px rgba(47, 65, 86, 0.06)'
              }}
            >
              <UserCheck size={15} color="#567C8D" />
              <span>{user.full_name || user.email}</span>
            </div>

            <button
              type="button"
              onClick={handleLogoutClick}
              disabled={loggingOut}
              className="btn btn-secondary"
              title="Sign out of your session"
              style={{ padding: '8px 14px' }}
            >
              <LogOut size={15} color="#2F4156" />
              <span>{loggingOut ? 'Signing Out...' : 'Logout'}</span>
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
