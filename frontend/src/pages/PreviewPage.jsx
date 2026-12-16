import React, { useState, useEffect } from 'react';
import { 
  Table, 
  Search, 
  Download, 
  FileSpreadsheet, 
  ChevronLeft, 
  ChevronRight, 
  ArrowUpDown, 
  RefreshCw,
  Eye,
  CheckCircle,
  XCircle
} from 'lucide-react';
import { fetchDatasetPreview, getExportCsvUrl, getExportExcelUrl, downloadDatasetCsv, downloadDatasetExcel } from '../services/api';

export default function PreviewPage({
  activeRecords,
  datasetId = null,
  datasetHistory = [],
  onSelectDataset,
  onNavigateToGenerator,
}) {
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(false);
  const [emptyState, setEmptyState] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [totalPages, setTotalPages] = useState(1);
  const [totalRecords, setTotalRecords] = useState(0);

  // Filters & Search
  const [search, setSearch] = useState('');
  const [churnFilter, setChurnFilter] = useState('All');
  const [planFilter, setPlanFilter] = useState('All');
  const [contractFilter, setContractFilter] = useState('All');
  const [sortBy, setSortBy] = useState('Customer_ID');
  const [sortAsc, setSortAsc] = useState(true);

  // Modal inspection of single customer record
  const [selectedCustomer, setSelectedCustomer] = useState(null);

  const loadData = async () => {
    setLoading(true);
    setEmptyState(false);
    try {
      const data = await fetchDatasetPreview({
        datasetId,
        page,
        pageSize,
        search,
        churnFilter,
        planFilter,
        contractFilter,
        sortBy,
        sortAsc
      });
      setRecords(data.records || []);
      setTotalRecords(data.total_records || 0);
      setTotalPages(data.total_pages || 1);
    } catch (err) {
      if (err?.status === 404) {
        setEmptyState(true);
        setRecords([]);
        setTotalRecords(0);
      } else {
        console.error('Error fetching preview data:', err);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [datasetId, page, pageSize, churnFilter, planFilter, contractFilter, sortBy, sortAsc]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setPage(1);
    loadData();
  };

  const handleSort = (column) => {
    if (sortBy === column) {
      setSortAsc(!sortAsc);
    } else {
      setSortBy(column);
      setSortAsc(true);
    }
  };

  const getPlanBadgeClass = (plan) => {
    if (plan === 'Premium') return 'badge badge-plan-premium';
    if (plan === 'Standard') return 'badge badge-plan-standard';
    return 'badge badge-plan-basic';
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '16px' }}>
        <div>
          <h1 className="page-title">
            <Table color="#2F4156" />
            <span>Dataset Preview & Explorer</span>
          </h1>
          <p className="page-description">
            Inspect all 17 generated customer attributes, filter by churn status or subscription tier, and export full datasets to CSV and Excel (.xlsx).
          </p>
        </div>

        <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', alignItems: 'center' }}>
          {datasetHistory.length > 0 && onSelectDataset && (
            <select
              value={datasetId || ''}
              onChange={(e) => {
                setPage(1);
                onSelectDataset(Number(e.target.value));
              }}
              className="form-control"
              style={{ width: 'auto', minWidth: '210px', padding: '8px 12px', fontSize: '0.82rem' }}
              title="Switch between your generated datasets"
            >
              {datasetHistory.map((item) => (
                <option key={item.dataset_id} value={item.dataset_id}>
                  #{item.dataset_id} • {item.scenario.replace('_', ' ')} ({item.record_count} rows)
                </option>
              ))}
            </select>
          )}
          <a 
            href={getExportCsvUrl(datasetId)} 
            download={`churn_synthetic_data_${activeRecords || totalRecords || 500}_records.csv`} 
            onClick={(e) => { e.preventDefault(); if (!emptyState) downloadDatasetCsv(activeRecords || totalRecords || 500, datasetId); }}
            className="btn btn-secondary"
            style={{ opacity: emptyState ? 0.5 : 1, pointerEvents: emptyState ? 'none' : 'auto' }}
            title="Download synthetic dataset as standard CSV (.csv)"
          >
            <Download size={16} color="#567C8D" />
            <span>Export CSV</span>
          </a>
          <a 
            href={getExportExcelUrl(datasetId)} 
            download={`churn_synthetic_data_${activeRecords || totalRecords || 500}_records.xlsx`} 
            onClick={(e) => { e.preventDefault(); if (!emptyState) downloadDatasetExcel(activeRecords || totalRecords || 500, datasetId); }}
            className="btn btn-primary"
            style={{ opacity: emptyState ? 0.5 : 1, pointerEvents: emptyState ? 'none' : 'auto' }}
            title="Download synthetic dataset as Excel spreadsheet (.xlsx)"
          >
            <FileSpreadsheet size={16} color="#FFFFFF" />
            <span>Export Excel</span>
          </a>
        </div>
      </div>

      {emptyState ? (
        <div className="glass-card" style={{ textAlign: 'center', padding: '48px 24px', color: '#2F4156' }}>
          <h3 style={{ fontSize: '1.15rem', fontWeight: 700, marginBottom: '8px' }}>
            No Synthetic Dataset Yet
          </h3>
          <p style={{ fontSize: '0.9rem', color: '#567C8D', marginBottom: '20px' }}>
            Your account does not have any generated datasets yet. Generate one to preview records and export CSV/Excel files.
          </p>
          {onNavigateToGenerator && (
            <button onClick={onNavigateToGenerator} className="btn btn-primary">
              Go to Generate Dataset
            </button>
          )}
        </div>
      ) : (
        <>

      {/* Filter and Search Bar */}
      <div className="glass-card" style={{ padding: '18px 24px' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '14px', alignItems: 'center', justifyContent: 'space-between' }}>
          {/* Search */}
          <form onSubmit={handleSearchSubmit} style={{ display: 'flex', gap: '8px', flex: '1', minWidth: '260px' }}>
            <div style={{ position: 'relative', width: '100%' }}>
              <Search size={16} style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)', color: '#567C8D' }} />
              <input
                type="text"
                placeholder="Search Customer ID or State..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="form-control"
                style={{ paddingLeft: '36px' }}
              />
            </div>
            <button type="submit" className="btn btn-secondary" style={{ padding: '8px 16px' }}>
              Search
            </button>
          </form>

          {/* Dropdown Filters */}
          <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap', alignItems: 'center' }}>
            {/* Churn Filter */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <span style={{ fontSize: '0.8rem', color: '#2F4156', fontWeight: 600 }}>Churn:</span>
              <select
                value={churnFilter}
                onChange={(e) => { setChurnFilter(e.target.value); setPage(1); }}
                className="form-control"
                style={{ width: '110px', padding: '6px 10px', fontSize: '0.82rem' }}
              >
                <option value="All">All Status</option>
                <option value="Yes">Churn: Yes</option>
                <option value="No">Churn: No</option>
              </select>
            </div>

            {/* Plan Filter */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <span style={{ fontSize: '0.8rem', color: '#2F4156', fontWeight: 600 }}>Plan:</span>
              <select
                value={planFilter}
                onChange={(e) => { setPlanFilter(e.target.value); setPage(1); }}
                className="form-control"
                style={{ width: '120px', padding: '6px 10px', fontSize: '0.82rem' }}
              >
                <option value="All">All Plans</option>
                <option value="Basic">Basic</option>
                <option value="Standard">Standard</option>
                <option value="Premium">Premium</option>
              </select>
            </div>

            {/* Contract Filter */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <span style={{ fontSize: '0.8rem', color: '#2F4156', fontWeight: 600 }}>Contract:</span>
              <select
                value={contractFilter}
                onChange={(e) => { setContractFilter(e.target.value); setPage(1); }}
                className="form-control"
                style={{ width: '140px', padding: '6px 10px', fontSize: '0.82rem' }}
              >
                <option value="All">All Contracts</option>
                <option value="Month-to-month">Month-to-month</option>
                <option value="One year">One year</option>
                <option value="Two year">Two year</option>
              </select>
            </div>

            {/* Refresh */}
            <button onClick={loadData} className="btn btn-secondary" style={{ padding: '8px 12px' }} title="Reload Table">
              <RefreshCw size={15} color="#567C8D" className={loading ? 'spin-animation' : ''} />
            </button>
          </div>
        </div>
      </div>

      {/* Main Table */}
      <div className="glass-card" style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{
          padding: '14px 20px',
          borderBottom: '1px solid #C8D9E6',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          fontSize: '0.82rem',
          color: '#2F4156',
          background: '#F5EFEB'
        }}>
          <div>
            Showing <strong style={{ color: '#2F4156' }}>{records.length}</strong> of <strong style={{ color: '#567C8D' }}>{totalRecords.toLocaleString()}</strong> filtered records
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span>Rows per page:</span>
            <select
              value={pageSize}
              onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1); }}
              className="form-control"
              style={{ width: '70px', padding: '4px 8px', fontSize: '0.8rem' }}
            >
              <option value="15">15</option>
              <option value="25">25</option>
              <option value="50">50</option>
              <option value="100">100</option>
            </select>
          </div>
        </div>

        <div className="data-table-container" style={{ border: 'none', borderRadius: 0 }}>
          <table className="data-table">
            <thead>
              <tr>
                <th onClick={() => handleSort('Customer_ID')} style={{ cursor: 'pointer' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <span>Customer ID</span>
                    <ArrowUpDown size={12} color="#C8D9E6" />
                  </div>
                </th>
                <th onClick={() => handleSort('Churn')} style={{ cursor: 'pointer' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <span>Churn</span>
                    <ArrowUpDown size={12} color="#C8D9E6" />
                  </div>
                </th>
                <th onClick={() => handleSort('Subscription_Plan')} style={{ cursor: 'pointer' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <span>Plan</span>
                    <ArrowUpDown size={12} color="#C8D9E6" />
                  </div>
                </th>
                <th onClick={() => handleSort('Contract_Type')} style={{ cursor: 'pointer' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <span>Contract</span>
                    <ArrowUpDown size={12} color="#C8D9E6" />
                  </div>
                </th>
                <th onClick={() => handleSort('Tenure')} style={{ cursor: 'pointer' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <span>Tenure (mos)</span>
                    <ArrowUpDown size={12} color="#C8D9E6" />
                  </div>
                </th>
                <th onClick={() => handleSort('Monthly_Charges')} style={{ cursor: 'pointer' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <span>Monthly ($)</span>
                    <ArrowUpDown size={12} color="#C8D9E6" />
                  </div>
                </th>
                <th onClick={() => handleSort('Total_Charges')} style={{ cursor: 'pointer' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <span>Total ($)</span>
                    <ArrowUpDown size={12} color="#C8D9E6" />
                  </div>
                </th>
                <th onClick={() => handleSort('Data_Usage_GB')} style={{ cursor: 'pointer' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <span>Data (GB)</span>
                    <ArrowUpDown size={12} color="#C8D9E6" />
                  </div>
                </th>
                <th onClick={() => handleSort('Support_Calls')} style={{ cursor: 'pointer' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <span>Support Calls</span>
                    <ArrowUpDown size={12} color="#C8D9E6" />
                  </div>
                </th>
                <th>Delays</th>
                <th>Internet</th>
                <th>Payment Method</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan="13" style={{ textAlign: 'center', padding: '36px', color: '#2F4156' }}>
                    <RefreshCw size={22} color="#567C8D" className="spin-animation" style={{ margin: '0 auto 10px auto' }} />
                    <div>Loading customer records...</div>
                  </td>
                </tr>
              ) : records.length === 0 ? (
                <tr>
                  <td colSpan="13" style={{ textAlign: 'center', padding: '36px', color: '#567C8D' }}>
                    No records found matching current filter criteria.
                  </td>
                </tr>
              ) : (
                records.map((r, idx) => (
                  <tr key={idx}>
                    <td style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#2F4156' }}>
                      {r.Customer_ID}
                    </td>
                    <td>
                      <span className={r.Churn === 'Yes' ? 'badge badge-churn-yes' : 'badge badge-churn-no'}>
                        {r.Churn === 'Yes' ? <XCircle size={11} color="#2F4156" /> : <CheckCircle size={11} color="#567C8D" />}
                        <span>{r.Churn}</span>
                      </span>
                    </td>
                    <td>
                      <span className={getPlanBadgeClass(r.Subscription_Plan)}>
                        {r.Subscription_Plan}
                      </span>
                    </td>
                    <td style={{ color: '#2F4156' }}>{r.Contract_Type}</td>
                    <td style={{ fontWeight: 600, color: '#2F4156' }}>{r.Tenure}m</td>
                    <td style={{ color: '#2F4156', fontWeight: 600 }}>${r.Monthly_Charges?.toFixed(2)}</td>
                    <td style={{ color: '#567C8D', fontWeight: 600 }}>${r.Total_Charges?.toFixed(2)}</td>
                    <td style={{ color: '#2F4156' }}>{r.Data_Usage_GB} GB</td>
                    <td>
                      <span style={{
                        color: r.Support_Calls >= 3 ? '#2F4156' : '#567C8D',
                        fontWeight: 700
                      }}>
                        {r.Support_Calls} calls
                      </span>
                    </td>
                    <td>
                      {r.Payment_Delays > 0 ? (
                        <span style={{ color: '#2F4156', fontWeight: 700 }}>{r.Payment_Delays} mo</span>
                      ) : (
                        <span style={{ color: 'rgba(86, 124, 141, 0.45)' }}>0</span>
                      )}
                    </td>
                    <td style={{ color: '#2F4156' }}>{r.Internet_Service_Type}</td>
                    <td style={{ color: '#567C8D', fontSize: '0.78rem' }}>{r.Payment_Method}</td>
                    <td>
                      <button
                        onClick={() => setSelectedCustomer(r)}
                        className="btn btn-secondary"
                        style={{ padding: '5px 10px', fontSize: '0.75rem' }}
                        title="View Full Profile"
                      >
                        <Eye size={13} color="#2F4156" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination controls */}
        <div style={{
          padding: '14px 20px',
          borderTop: '1px solid #C8D9E6',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          background: '#F5EFEB'
        }}>
          <div style={{ fontSize: '0.82rem', color: '#2F4156' }}>
            Page {page} of {totalPages}
          </div>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              onClick={() => setPage(Math.max(1, page - 1))}
              disabled={page <= 1 || loading}
              className="btn btn-secondary"
              style={{ padding: '6px 12px', fontSize: '0.8rem' }}
            >
              <ChevronLeft size={16} />
              <span>Previous</span>
            </button>
            <button
              onClick={() => setPage(Math.min(totalPages, page + 1))}
              disabled={page >= totalPages || loading}
              className="btn btn-secondary"
              style={{ padding: '6px 12px', fontSize: '0.8rem' }}
            >
              <span>Next</span>
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      </div>

      {/* Customer Record Inspection Modal */}
      {selectedCustomer && (
        <div style={{
          position: 'fixed',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          background: 'rgba(47, 65, 86, 0.65)',
          backdropFilter: 'blur(8px)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 100,
          padding: '20px'
        }}>
          <div className="glass-card" style={{ maxWidth: '620px', width: '100%', maxHeight: '90vh', overflowY: 'auto', border: '1px solid #C8D9E6', boxShadow: '0 12px 40px rgba(47, 65, 86, 0.25)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
              <div>
                <h3 style={{ fontSize: '1.2rem', fontWeight: 800, color: '#2F4156' }}>
                  Customer Profile: <span style={{ color: '#567C8D' }}>{selectedCustomer.Customer_ID}</span>
                </h3>
                <div style={{ fontSize: '0.8rem', color: '#567C8D' }}>
                  Synthetic Telecom Persona Specification
                </div>
              </div>
              <button onClick={() => setSelectedCustomer(null)} className="btn btn-secondary" style={{ padding: '4px 10px' }}>
                ✕
              </button>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '14px', fontSize: '0.85rem' }}>
              <div style={{ background: '#F5EFEB', padding: '10px 14px', borderRadius: '8px', border: '1px solid #C8D9E6' }}>
                <span style={{ color: '#567C8D' }}>Age / Gender:</span>
                <div style={{ fontWeight: 700, color: '#2F4156' }}>{selectedCustomer.Age} yrs • {selectedCustomer.Gender}</div>
              </div>

              <div style={{ background: '#F5EFEB', padding: '10px 14px', borderRadius: '8px', border: '1px solid #C8D9E6' }}>
                <span style={{ color: '#567C8D' }}>Location Market:</span>
                <div style={{ fontWeight: 700, color: '#2F4156' }}>{selectedCustomer.Location}</div>
              </div>

              <div style={{ background: '#F5EFEB', padding: '10px 14px', borderRadius: '8px', border: '1px solid #C8D9E6' }}>
                <span style={{ color: '#567C8D' }}>Subscription Plan:</span>
                <div><span className={getPlanBadgeClass(selectedCustomer.Subscription_Plan)}>{selectedCustomer.Subscription_Plan}</span></div>
              </div>

              <div style={{ background: '#F5EFEB', padding: '10px 14px', borderRadius: '8px', border: '1px solid #C8D9E6' }}>
                <span style={{ color: '#567C8D' }}>Tenure:</span>
                <div style={{ fontWeight: 700, color: '#2F4156' }}>{selectedCustomer.Tenure} Months</div>
              </div>

              <div style={{ background: '#F5EFEB', padding: '10px 14px', borderRadius: '8px', border: '1px solid #C8D9E6' }}>
                <span style={{ color: '#567C8D' }}>Monthly Charges:</span>
                <div style={{ fontWeight: 700, color: '#2F4156' }}>${selectedCustomer.Monthly_Charges?.toFixed(2)}</div>
              </div>

              <div style={{ background: '#F5EFEB', padding: '10px 14px', borderRadius: '8px', border: '1px solid #C8D9E6' }}>
                <span style={{ color: '#567C8D' }}>Total Lifetime Billing:</span>
                <div style={{ fontWeight: 700, color: '#567C8D' }}>${selectedCustomer.Total_Charges?.toFixed(2)}</div>
              </div>

              <div style={{ background: '#F5EFEB', padding: '10px 14px', borderRadius: '8px', border: '1px solid #C8D9E6' }}>
                <span style={{ color: '#567C8D' }}>Data Consumption:</span>
                <div style={{ fontWeight: 700, color: '#2F4156' }}>{selectedCustomer.Data_Usage_GB} GB</div>
              </div>

              <div style={{ background: '#F5EFEB', padding: '10px 14px', borderRadius: '8px', border: '1px solid #C8D9E6' }}>
                <span style={{ color: '#567C8D' }}>Call Minutes / SMS:</span>
                <div style={{ fontWeight: 700, color: '#2F4156' }}>{selectedCustomer.Call_Minutes} mins • {selectedCustomer.SMS_Count} SMS</div>
              </div>

              <div style={{ background: '#F5EFEB', padding: '10px 14px', borderRadius: '8px', border: '1px solid #C8D9E6' }}>
                <span style={{ color: '#567C8D' }}>Support Complaints:</span>
                <div style={{ fontWeight: 700, color: selectedCustomer.Support_Calls >= 3 ? '#2F4156' : '#567C8D' }}>
                  {selectedCustomer.Support_Calls} calls logged
                </div>
              </div>

              <div style={{ background: '#F5EFEB', padding: '10px 14px', borderRadius: '8px', border: '1px solid #C8D9E6' }}>
                <span style={{ color: '#567C8D' }}>Payment Method & Delays:</span>
                <div style={{ fontWeight: 700, color: '#2F4156' }}>{selectedCustomer.Payment_Method} ({selectedCustomer.Payment_Delays} delays)</div>
              </div>

              <div style={{ background: '#F5EFEB', padding: '10px 14px', borderRadius: '8px', border: '1px solid #C8D9E6' }}>
                <span style={{ color: '#567C8D' }}>Contract Type:</span>
                <div style={{ fontWeight: 700, color: '#2F4156' }}>{selectedCustomer.Contract_Type}</div>
              </div>

              <div style={{ background: '#F5EFEB', padding: '10px 14px', borderRadius: '8px', border: '1px solid #C8D9E6' }}>
                <span style={{ color: '#567C8D' }}>Internet Service:</span>
                <div style={{ fontWeight: 700, color: '#2F4156' }}>{selectedCustomer.Internet_Service_Type}</div>
              </div>
            </div>

            <div style={{
              marginTop: '18px',
              padding: '14px',
              borderRadius: '8px',
              background: '#F5EFEB',
              border: '1px solid #567C8D',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between'
            }}>
              <div>
                <span style={{ fontSize: '0.75rem', textTransform: 'uppercase', color: '#567C8D', fontWeight: 600 }}>Ground Truth Outcome</span>
                <div style={{ fontSize: '1.1rem', fontWeight: 800, color: '#2F4156' }}>
                  Customer Churn: {selectedCustomer.Churn === 'Yes' ? 'YES (Cancelled)' : 'NO (Retained)'}
                </div>
              </div>
              <button onClick={() => setSelectedCustomer(null)} className="btn btn-secondary">
                Close
              </button>
            </div>
          </div>
        </div>
      )}
        </>
      )}
    </div>
  );
}
