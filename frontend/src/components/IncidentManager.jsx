import React, { useState, useEffect } from 'react';
import {
    AlertCircle,
    Search,
    Filter,
    Calendar,
    ChevronRight,
    ArrowUpRight,
    CheckCircle2,
    Clock,
    Shield,
    Activity,
    BarChart3,
    MoreHorizontal,
    Download,
    RefreshCw
} from 'lucide-react';
import './IncidentManager.css';

import { BACKEND_URL } from '../constants';

const IncidentManager = ({ user, onLogout, onViewChange }) => {
    const isAdmin = user?.role === 'admin';
    const [incidents, setIncidents] = useState([]);
    const [loading, setLoading] = useState(true);
    const [processingId, setProcessingId] = useState(null);
    const [filters, setFilters] = useState({
        status: 'open',
        time: 'all',
        priority: '',
        search: ''
    });

    const [stats, setStats] = useState({
        total: 0,
        open: 0,
        critical: 0,
        avg_confidence: 0
    });
    const [notification, setNotification] = useState(null);

    useEffect(() => {
        fetchIncidents();
    }, [filters.status, filters.time, filters.priority]);

    const fetchIncidents = async () => {
        if (!user?.access_token) {
            console.warn("No token for incidents fetch");
            setLoading(false);
            return;
        }
        setLoading(true);
        try {
            const query = new URLSearchParams({
                status: filters.status,
                time: filters.time,
                priority: filters.priority,
                _cb: Date.now() // Cache buster
            }).toString();

            // 1. Fetch filtered list for the table
            const res = await fetch(`${BACKEND_URL}/api/incidents?${query}`, {
                headers: { 'Authorization': `Bearer ${user.access_token}` }
            });
            const data = await res.json();

            // 2. Fetch stats from dedicated endpoint
            const statsRes = await fetch(`${BACKEND_URL}/api/stats?filter=${filters.time}`, {
                headers: { 'Authorization': `Bearer ${user.access_token}` }
            });
            const statsData = await statsRes.json();

            if (Array.isArray(data)) {
                setIncidents(data);
                setStats({
                    open: statsData.open,
                    closed: statsData.total - statsData.open,
                    critical: statsData.critical || 0,
                    avg_confidence: statsData.avg_confidence || 0
                });
            } else {
                setIncidents([]);
            }
        } catch (error) {
            console.error("Failed to fetch incidents:", error);
        }
        setLoading(false);
    };

    const handleUpdateStatus = async (id, newStatus) => {
        setProcessingId(id);
        try {
            const res = await fetch(`${BACKEND_URL}/api/incidents/${id}/status`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${user.access_token}`
                },
                body: JSON.stringify({ status: newStatus, user: `${user.firstName} ${user.lastName}` })
            });
            if (res.ok) {
                // 1. Optimistic UI: Immediately hide from list for zero-latency
                if (newStatus === 'closed') {
                    setIncidents(prev => prev.filter(inc => inc.id !== id));
                    setNotification({
                        type: 'success',
                        message: `Incident ${id.split('-')[0]} has been closed successfully!`
                    });
                    setTimeout(() => setNotification(null), 3000); // Auto dismiss
                } else {
                    setIncidents(prev => prev.map(inc =>
                        inc.id === id ? { ...inc, status: newStatus } : inc
                    ));
                }

                // 2. Refresh everything after a tiny window to ensure backend persistence
                setTimeout(fetchIncidents, 150);
            }
        } catch (error) {
            console.error(`Failed to update incident to ${newStatus}:`, error);
        } finally {
            setProcessingId(null);
        }
    };

    const getPriorityClass = (p) => {
        switch (p) {
            case 'P0': return 'p0-critical';
            case 'P1': return 'p1-high';
            case 'P2': return 'p2-moderate';
            case 'P3': return 'p3-low';
            default: return 'p2-moderate';
        }
    };

    const filteredIncidents = incidents.filter(inc => {
        const matchesSearch = (inc.alert_name?.toLowerCase().includes(filters.search.toLowerCase()) ||
            inc.service?.toLowerCase().includes(filters.search.toLowerCase()) ||
            inc.id?.toLowerCase().includes(filters.search.toLowerCase()));
        const matchesStatus = filters.status === '' || inc.status === filters.status;
        return matchesSearch && matchesStatus;
    });

    return (
        <div className="incident-manager-view animate-fade-in">
            {notification && (
                <div className={`notification-card-premium ${notification.type} animate-slide-down`}>
                    <div className="noti-icon-bg">
                        <CheckCircle2 size={20} />
                    </div>
                    <div className="noti-content">
                        <strong>Action Successful</strong>
                        <span>{notification.message}</span>
                    </div>
                    <button className="noti-close" onClick={() => setNotification(null)}>×</button>
                </div>
            )}
            <header className="view-header-premium">
                <div className="header-left">
                    <h1>Incident Intelligence</h1>
                    <p>Manage and track AI-driven investigations across your fleet</p>
                </div>
                <div className="header-actions">
                    <button className="refresh-btn" onClick={fetchIncidents}>
                        <RefreshCw size={18} className={loading ? 'spin' : ''} />
                    </button>
                    <button className="export-btn">
                        <Download size={18} />
                        <span>Export CSV</span>
                    </button>
                    <button className="primary-btn-premium">
                        <Activity size={18} />
                        <span>New Investigation</span>
                    </button>
                </div>
            </header>

            {/* Quick Stats Grid */}
            <div className="stats-strip">
                <div className="quick-stat-card">
                    <div className="stat-icon-bg open"><Clock size={20} /></div>
                    <div className="stat-info">
                        <span className="label">Open Issues</span>
                        <span className="value">{stats.open}</span>
                    </div>
                </div>
                <div className="quick-stat-card">
                    <div className="stat-icon-bg closed"><CheckCircle2 size={20} /></div>
                    <div className="stat-info">
                        <span className="label">Closed Issues</span>
                        <span className="value">{stats.closed}</span>
                    </div>
                </div>
                <div className="quick-stat-card">
                    <div className="stat-icon-bg critical"><Shield size={20} /></div>
                    <div className="stat-info">
                        <span className="label">Critical Issues</span>
                        <span className="value urgent">{stats.critical}</span>
                    </div>
                </div>
                <div className="quick-stat-card">
                    <div className="stat-icon-bg confidence"><BarChart3 size={20} /></div>
                    <div className="stat-info">
                        <span className="label">Avg Confidence</span>
                        <span className="value premium">{(stats.avg_confidence * 100).toFixed(0)}%</span>
                    </div>
                </div>
            </div>

            {/* Filters Bar */}
            <div className="filters-bar-premium">
                <div className="search-input-wrapper">
                    <Search size={18} />
                    <input
                        type="text"
                        placeholder="Search by alert, service, or ID..."
                        value={filters.search}
                        onChange={(e) => setFilters({ ...filters, search: e.target.value })}
                    />
                </div>

                <div className="filter-select-group">
                    <div className="filter-select-wrapper">
                        <Filter size={16} />
                        <select
                            value={filters.status}
                            onChange={(e) => setFilters({ ...filters, status: e.target.value })}
                        >
                            <option value="">All Statuses</option>
                            <option value="open">Open</option>
                            <option value="closed">Closed</option>
                        </select>
                    </div>

                    <div className="filter-select-wrapper">
                        <Calendar size={16} />
                        <select
                            value={filters.time}
                            onChange={(e) => setFilters({ ...filters, time: e.target.value })}
                        >
                            <option value="all">All Time</option>
                            <option value="day">Past 24 Hours</option>
                            <option value="week">Past Week</option>
                            <option value="month">Past Month</option>
                            <option value="quarter">Past Quarter</option>
                        </select>
                    </div>

                    <div className="filter-select-wrapper">
                        <Shield size={16} />
                        <select
                            value={filters.priority}
                            onChange={(e) => setFilters({ ...filters, priority: e.target.value })}
                        >
                            <option value="">All Priorities</option>
                            <option value="P0">P0 - Critical</option>
                            <option value="P1">P1 - High</option>
                            <option value="P2">P2 - Moderate</option>
                            <option value="P3">P3 - Low</option>
                        </select>
                    </div>
                </div>
            </div>

            {/* List Table */}
            <div className="incidents-container-premium">
                {loading ? (
                    <div className="loading-container">
                        <RefreshCw size={40} className="spin" />
                        <p>Syncing with AI Agent memory...</p>
                    </div>
                ) : filteredIncidents.length === 0 ? (
                    <div className="empty-state">
                        <AlertCircle size={48} />
                        <h3>No incidents found</h3>
                        <p>Try adjusting your filters or search query.</p>
                    </div>
                ) : (
                    <table className="incidents-table">
                        <thead>
                            <tr>
                                <th>Incident ID</th>
                                <th>Alert & Service</th>
                                <th>Priority</th>
                                <th>AI Confidence</th>
                                <th>Status</th>
                                <th>Timestamp</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            {filteredIncidents.map(inc => (
                                <tr key={inc.id} className="incident-row-premium">
                                    <td className="id-cell">
                                        <code>{inc.id.substring(0, 8)}...</code>
                                    </td>
                                    <td className="main-cell">
                                        <div className="alert-name">{inc.alert_name}</div>
                                        <div className="service-name">{inc.service}</div>
                                    </td>
                                    <td>
                                        <span className={`priority-badge ${getPriorityClass(inc.priority)}`}>
                                            {inc.priority} - {inc.severity || 'Moderate'}
                                        </span>
                                    </td>
                                    <td>
                                        <div className="confidence-cell">
                                            <div className="confidence-track">
                                                <div
                                                    className="confidence-progress"
                                                    style={{
                                                        width: `${(inc.confidence_score || 0) * 100}%`,
                                                        backgroundColor: (inc.confidence_score || 0) * 100 > 70 ? 'var(--accent-green)' : 'var(--accent-red)',
                                                        background: (inc.confidence_score || 0) * 100 > 70 ? 'var(--accent-green)' : 'var(--accent-red)'
                                                    }}
                                                ></div>
                                            </div>
                                            <span
                                                className="confidence-text"
                                                style={{ color: (inc.confidence_score || 0) * 100 > 70 ? 'var(--accent-green)' : 'var(--accent-red)' }}
                                            >
                                                {((inc.confidence_score || 0) * 100).toFixed(0)}%
                                            </span>
                                        </div>
                                    </td>
                                    <td>
                                        <span className={`status-badge-premium ${inc.status}`}>
                                            {inc.status?.toUpperCase()}
                                        </span>
                                    </td>
                                    <td className="time-cell">
                                        {new Date(inc.timestamp).toLocaleString([], {
                                            month: 'short',
                                            day: 'numeric',
                                            hour: '2-digit',
                                            minute: '2-digit'
                                        })}
                                    </td>
                                    <td className="actions-cell">
                                        <div className="action-buttons">
                                            <button
                                                className="action-pill view"
                                                title="View RCA Report"
                                                onClick={() => onViewChange('reports')}
                                            >
                                                <ArrowUpRight size={14} />
                                                <span>View RCA</span>
                                            </button>
                                            {(inc.status === 'open' || inc.status === 'resolved') && (
                                                <button
                                                    className={`action-pill close ${processingId === inc.id ? 'processing' : ''}`}
                                                    title="Final Close"
                                                    disabled={processingId !== null}
                                                    onClick={() => handleUpdateStatus(inc.id, 'closed')}
                                                >
                                                    {processingId === inc.id ? <RefreshCw size={14} className="spin" /> : <CheckCircle2 size={14} />}
                                                    <span>{processingId === inc.id ? 'Closing...' : 'Close'}</span>
                                                </button>
                                            )}
                                        </div>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}
            </div>
        </div>
    );
};

export default IncidentManager;
