import React, { useState, useEffect } from 'react';
import { jsPDF } from 'jspdf';
import {
    AlertCircle,
    TrendingUp,
    Shield,
    Trash2,
    Layout,
    Activity,
    Calendar,
    CheckCircle2,
    Clock,
    Search,
    ChevronRight,
    Filter,
    ArrowUpRight,
    Settings,
    FileText,
    LogOut,
    Server,
    Zap,
    BarChart3
} from 'lucide-react';
import './Dashboard.css';

import { BACKEND_URL } from '../constants';

const Dashboard = ({ user, onSettingsClick, onLogout, isEmbedded = false }) => {
    const isAdmin = user?.role === 'admin';
    const [timeFilter, setTimeFilter] = useState('month');
    const [stats, setStats] = useState({
        total: 0,
        open: 0,
        avg_confidence: 0,
        trend: 0,
        accuracy: 0,
        uptime: 0,
        status: 'healthy'
    });
    const [incidents, setIncidents] = useState([]);
    const [serviceHealth, setServiceHealth] = useState([]);
    const [loading, setLoading] = useState(true);
    const [searchTerm, setSearchTerm] = useState('');
    const [notification, setNotification] = useState(null);

    useEffect(() => {
        fetchDashboardData();
    }, [timeFilter]);

    const fetchDashboardData = async () => {
        if (!user?.access_token) {
            console.warn("No access token available for dashboard fetch");
            setLoading(false);
            return;
        }
        try {
            setLoading(true);
            const [statsRes, incidentsRes, healthRes] = await Promise.all([
                fetch(`${BACKEND_URL}/api/stats?filter=${timeFilter}`, {
                    headers: { 'Authorization': `Bearer ${user.access_token}` }
                }),
                fetch(`${BACKEND_URL}/api/incidents?time=${timeFilter}`, {
                    headers: { 'Authorization': `Bearer ${user.access_token}` }
                }),
                fetch(`${BACKEND_URL}/api/health/services`, {
                    headers: { 'Authorization': `Bearer ${user.access_token}` }
                })
            ]);

            const statsData = await statsRes.json();
            const incidentsData = await incidentsRes.json();
            const healthData = await healthRes.json();

            setStats(statsData);
            setIncidents(incidentsData);
            setServiceHealth(healthData);
            setLoading(false);
        } catch (error) {
            console.error("Error fetching dashboard data:", error);
            setLoading(false);
        }
    };

    const handleResolve = async (id) => {
        try {
            const res = await fetch(`${BACKEND_URL}/api/incidents/${id}/status`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${user.access_token}`
                },
                body: JSON.stringify({
                    status: 'closed',
                    user: `${user.firstName} ${user.lastName}`
                })
            });
            if (res.ok) {
                // Optimistic UI: Hide from stream immediately
                setIncidents(prev => prev.filter(inc => inc.id !== id));
                // Reload stats and confirm persistence
                setTimeout(fetchDashboardData, 150);
            }
        } catch (error) {
            console.error("Failed to resolve incident from dashboard:", error);
        }
    };

    const handleResolveAll = async () => {
        if (!window.confirm("Are you sure you want to resolve all active alerts? This action cannot be undone.")) return;

        try {
            const res = await fetch(`${BACKEND_URL}/api/incidents/resolve-all`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${user.access_token}`
                },
                body: JSON.stringify({
                    user: `${user.firstName} ${user.lastName}`
                })
            });
            const data = await res.json();
            if (res.ok) {
                showNotification('Success', `Resolved ${data.count} alerts successfully`, 'success');
                fetchDashboardData();
            } else {
                showNotification('Error', data.error || 'Failed to resolve alerts', 'error');
            }
        } catch (error) {
            showNotification('Error', 'Connection failure', 'error');
        }
    };

    const handleGeneratePerformanceReport = () => {
        try {
            const doc = new jsPDF();
            const now = new Date();

            // Header
            doc.setFillColor(255, 59, 48); // Red
            doc.rect(0, 0, 210, 40, 'F');
            doc.setTextColor(255, 255, 255);
            doc.setFontSize(22);
            doc.setFont("helvetica", "bold");
            doc.text("AI AGENT PERFORMANCE REPORT", 20, 25);

            // Metadata
            doc.setTextColor(50, 50, 50);
            doc.setFontSize(10);
            doc.setFont("helvetica", "normal");
            doc.text(`Generated By: ${user.firstName} ${user.lastName}`, 20, 55);
            doc.text(`Date: ${now.toLocaleString()}`, 20, 62);
            doc.text(`Time Filter: ${timeFilter.toUpperCase()}`, 20, 69);

            // Stats Section
            doc.setDrawColor(200, 200, 200);
            doc.line(20, 75, 190, 75);

            doc.setFontSize(14);
            doc.setFont("helvetica", "bold");
            doc.text("PERFORMANCE METRICS", 20, 90);

            doc.setFontSize(12);
            doc.setFont("helvetica", "normal");
            doc.text(`Total Incidents Processed: ${stats.total}`, 25, 105);
            doc.text(`Open Incidents: ${stats.open}`, 25, 115);
            doc.text(`Closed Incidents: ${stats.total - stats.open}`, 25, 125);
            doc.text(`Average AI Confidence: ${(stats.avg_confidence * 100).toFixed(1)}%`, 25, 135);
            doc.text(`Agent Accuracy Score: ${stats.accuracy}%`, 25, 145);
            doc.text(`System Uptime: ${stats.uptime}%`, 25, 155);

            // Recent Resolutions
            const resolved = incidents.filter(i => i.status === 'closed').slice(0, 10);
            if (resolved.length > 0) {
                doc.setFontSize(14);
                doc.setFont("helvetica", "bold");
                doc.text("RECENT RESOLUTIONS", 20, 175);

                let y = 185;
                doc.setFontSize(10);
                doc.setFont("helvetica", "normal");
                resolved.forEach((inc, idx) => {
                    if (y > 270) return;
                    doc.text(`${idx + 1}. ${inc.alert_name} (${inc.service})`, 25, y);
                    y += 10;
                });
            }

            // Footer
            doc.setFontSize(9);
            doc.setTextColor(150, 150, 150);
            doc.text("ROOT CAUSE ANALYZER - PROPRIETARY AI PERFORMANCE DATA", 105, 285, { align: "center" });

            doc.save(`AI-Performance-Report-${now.getTime()}.pdf`);
            showNotification('Success', 'Performance report generated and downloaded', 'success');
        } catch (error) {
            console.error("PDF generation failed:", error);
            showNotification('Error', 'Failed to generate report', 'error');
        }
    };

    const showNotification = (title, message, type) => {
        setNotification({ title, message, type });
        setTimeout(() => setNotification(null), 3500);
    };

    const Sparkline = ({ data, color }) => {
        if (!data || data.length === 0) return null;
        const max = Math.max(...data, 1);
        const width = 200;
        const height = 50;
        const pts = data.map((val, i) => {
            const x = (i / (data.length - 1)) * width;
            const y = height - (val / max) * height;
            return `${x},${y}`;
        }).join(' ');

        return (
            <div className="sparkline-container">
                <svg viewBox={`0 0 ${width} ${height}`} className="sparkline-svg" preserveAspectRatio="none">
                    <polyline
                        points={pts}
                        className="sparkline-path sparkline-glow"
                        stroke={color}
                    />
                    <polyline
                        points={pts}
                        className="sparkline-path"
                        stroke={color}
                    />
                </svg>
            </div>
        );
    };

    const SeverityTrendCard = ({ title, trends }) => (
        <div className="trend-card-premium">
            <div className="trend-card-header">
                <h3>{title}</h3>
                <div className="trend-legend">
                    {trends.map(t => (
                        <div key={t.label} className="legend-item">
                            <div className="legend-dot" style={{ backgroundColor: t.color }}></div>
                            <span>{t.label}</span>
                        </div>
                    ))}
                </div>
            </div>
            <div className="sparkline-stack" style={{ position: 'relative', height: '80px' }}>
                {trends.map(t => (
                    <div key={t.label} style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '100%', opacity: 0.8 }}>
                        <Sparkline data={t.data} color={t.color} />
                    </div>
                ))}
            </div>
        </div>
    );

    return (
        <div className={`dashboard-layout ${isEmbedded ? 'embedded' : ''}`}>
            {!isEmbedded && (
                <aside className="dashboard-sidebar">
                    <div className="sidebar-logo">
                        <div className="logo-hex">R</div>
                        <span className="brand-name">RCA AI</span>
                    </div>

                    <nav className="sidebar-nav">
                        <button className="nav-item active">
                            <Layout size={20} />
                            <span>Dashboards</span>
                        </button>
                        <button className="nav-item" onClick={() => onSettingsClick('incidents')}>
                            <AlertCircle size={20} />
                            <span>Incidents Panel</span>
                        </button>
                        <button className="nav-item" onClick={() => onSettingsClick('reports')}>
                            <FileText size={20} />
                            <span>Reports Panel</span>
                        </button>
                        <button
                            className="nav-item"
                            onClick={() => onSettingsClick(isAdmin ? 'security' : 'integrations')}
                        >
                            <Settings size={20} />
                            <span>System Settings</span>
                        </button>
                    </nav>

                    <div className="sidebar-footer">
                        <div className="user-pill clickable" onClick={() => onSettingsClick('integrations')} title="Account Settings">
                            <div className="user-avatar">
                                {user?.firstName?.[0] || 'U'}
                            </div>
                            <div className="user-meta">
                                <span className="name">{user?.firstName}</span>
                                <span className="role">{user?.role?.toUpperCase()}</span>
                            </div>
                        </div>
                        <button className="sidebar-logout" onClick={onLogout} title="Log out">
                            <LogOut size={18} />
                        </button>
                    </div>
                </aside>
            )}

            <main className="dashboard-main">
                <header className="content-header">
                    <div className="header-title">
                        <h1>Analysis Center</h1>
                        <p>Real-time AI Investigation Engine</p>
                    </div>

                    <div className="header-actions">
                        <div className="search-bar">
                            <Search size={18} />
                            <input
                                type="text"
                                placeholder="Search incidents..."
                                value={searchTerm}
                                onChange={(e) => setSearchTerm(e.target.value)}
                            />
                        </div>

                        <div className="premium-filter-box">
                            <Calendar size={18} />
                            <select
                                value={timeFilter}
                                onChange={(e) => setTimeFilter(e.target.value)}
                            >
                                <option value="hour">Last Hour</option>
                                <option value="day">Last 24 Hours</option>
                                <option value="week">Last 7 Days</option>
                                <option value="month">Last 30 Days</option>
                                <option value="all">All Time</option>
                            </select>
                        </div>
                    </div>
                </header>

                <div className="scroll-content" style={{ flex: 1, overflowY: 'auto', padding: '0 40px 40px 40px' }}>
                    {/* Stats Grid */}
                    <div className="stats-grid">
                        <div className="stat-card total">
                            <div className="stat-icon">
                                <Activity size={24} />
                            </div>
                            <div className="stat-content">
                                <span className="stat-label">Total Incidents</span>
                                <div className="stat-value-row">
                                    <h2 className="stat-value">{stats.total}</h2>
                                    <span className={`stat-trend ${stats.trend >= 0 ? 'up' : 'down'}`}>
                                        <TrendingUp size={14} /> +{stats.trend}%
                                    </span>
                                </div>
                            </div>
                            <div className="geometric-bg"></div>
                        </div>

                        <div
                            className="stat-card open clickable"
                            onClick={() => onSettingsClick('incidents')}
                        >
                            <div className="stat-icon red-glow">
                                <Clock size={24} />
                            </div>
                            <div className="stat-content">
                                <span className="stat-label">Open Issues</span>
                                <div className="stat-value-row">
                                    <h2 className="stat-value">{stats.open}</h2>
                                    <span className="stat-tag high-priority">Active Investigation</span>
                                </div>
                            </div>
                            <div className="geometric-bg"></div>
                        </div>

                        <div className="stat-card confidence">
                            <div className="stat-icon pink">
                                <Shield size={24} />
                            </div>
                            <div className="stat-content">
                                <span className="stat-label">Avg. Confidence</span>
                                <div className="stat-value-row">
                                    <h2
                                        className="stat-value"
                                        style={{ color: stats.avg_confidence * 100 > 70 ? 'var(--accent-green)' : 'var(--accent-red)' }}
                                    >
                                        {(stats.avg_confidence * 100).toFixed(0)}%
                                    </h2>
                                    <div className="confidence-meter">
                                        <div
                                            className="confidence-fill"
                                            style={{
                                                width: `${stats.avg_confidence * 100}%`,
                                                background: stats.avg_confidence * 100 > 70 ? 'var(--accent-green)' : 'var(--accent-red)'
                                            }}
                                        ></div>
                                    </div>
                                </div>
                            </div>
                            <div className="geometric-bg"></div>
                        </div>
                    </div>

                    <div className="production-grid">
                        <div className="content-panel main-panel">
                            <div className="panel-header">
                                <h3>Investigation Stream</h3>
                                <button
                                    className="view-all"
                                    onClick={() => onSettingsClick('incidents')}
                                >
                                    See All <ArrowUpRight size={14} />
                                </button>
                            </div>

                            <div className="incident-stream">
                                {loading ? (
                                    <div className="loading-state">Analyzing system signals...</div>
                                ) : incidents
                                    .filter(inc => inc.status !== 'closed')
                                    .filter(inc =>
                                        inc.alert_name?.toLowerCase().includes(searchTerm.toLowerCase()) ||
                                        inc.service?.toLowerCase().includes(searchTerm.toLowerCase()) ||
                                        inc.id?.toLowerCase().includes(searchTerm.toLowerCase())
                                    )
                                    .map(incident => (
                                        <div key={incident.id} className="incident-item-row">
                                            <div className={`status-dot ${incident.status}`}></div>
                                            <div className="item-main">
                                                <div className="item-header">
                                                    <h4>{incident.alert_name}</h4>
                                                    <span className="timestamp">{new Date(incident.timestamp).toLocaleTimeString()}</span>
                                                </div>
                                                <div className="item-meta">
                                                    <span className="service-tag">{incident.service}</span>
                                                    <span
                                                        className="confidence-pill"
                                                        style={{ color: incident.confidence_score * 100 > 70 ? 'var(--accent-green)' : 'var(--accent-red)' }}
                                                    >
                                                        AI Confidence: {(incident.confidence_score * 100).toFixed(0)}%
                                                    </span>
                                                </div>
                                            </div>
                                            <div className="item-actions">
                                                <button
                                                    className="primary-btn sm"
                                                    onClick={() => onSettingsClick('reports', incident.id)}
                                                >
                                                    View RCA
                                                </button>
                                                {isAdmin && (
                                                    <button
                                                        className="icon-btn delete"
                                                        title="Resolve Alert"
                                                        onClick={() => handleResolve(incident.id)}
                                                    >
                                                        <CheckCircle2 size={18} />
                                                    </button>
                                                )}
                                            </div>
                                        </div>
                                    ))}
                            </div>
                        </div>

                        <div className="side-container">
                            <div className="content-panel admin-mini-panel">
                                {isAdmin ? (
                                    <div className="admin-special">
                                        <div className="panel-header">
                                            <h3>AI Agent Performance</h3>
                                            <BarChart3 size={20} />
                                        </div>

                                        <div className="health-grid">
                                            <div className="health-stat">
                                                <span className="label">Agent Accuracy</span>
                                                <span className="value accuracy">{stats.accuracy}%</span>
                                            </div>
                                            <div className="health-stat">
                                                <span className="label">Uptime</span>
                                                <span className="value">{stats.uptime}%</span>
                                            </div>
                                        </div>

                                        <div className="bulk-actions">
                                            <button
                                                className="bulk-btn"
                                                onClick={handleResolveAll}
                                            >
                                                Resolve All Alerts
                                            </button>
                                            <button
                                                className="bulk-btn secondary"
                                                onClick={handleGeneratePerformanceReport}
                                            >
                                                Generate Report
                                            </button>
                                        </div>
                                    </div>
                                ) : (
                                    <div className="viewer-tips">
                                        <div className="panel-header">
                                            <h3>AI Platform Insights</h3>
                                            <Zap size={20} className="zap-icon" />
                                        </div>
                                        <div className="insight-card">
                                            <div className="insight-icon"><AlertCircle size={20} /></div>
                                            <p>AI suggests checking <strong>{incidents[0]?.service || 'system logs'}</strong> for any anomalies.</p>
                                        </div>
                                    </div>
                                )}
                            </div>

                            <div className="content-panel dynamic-events">
                                <div className="panel-header">
                                    <h3>Recently Resolved</h3>
                                    <div className="live-tag">LATEST</div>
                                </div>
                                <div className="event-list">
                                    {incidents.filter(i => i.status === 'closed').slice(0, 3).map(inc => (
                                        <div key={inc.id} className="event-item resolved">
                                            <span className="time">{new Date(inc.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                                            <p><strong>{inc.alert_name}</strong> - Closed successfully</p>
                                        </div>
                                    ))}
                                    {incidents.filter(i => i.status === 'closed').length === 0 && (
                                        <div className="empty-events">No incidents recently closed.</div>
                                    )}
                                </div>
                            </div>
                        </div>
                    </div>

                    <div className="severity-trends-container">
                        <SeverityTrendCard
                            title="Critical & High Visibility"
                            trends={[
                                { label: 'Critical', color: '#FF3B30', data: stats.severity_trends?.critical },
                                { label: 'High', color: '#FF9500', data: stats.severity_trends?.high }
                            ]}
                        />
                        <SeverityTrendCard
                            title="Moderate & Low Impact"
                            trends={[
                                { label: 'Moderate', color: '#FFCC00', data: stats.severity_trends?.moderate },
                                { label: 'Low', color: '#34C759', data: stats.severity_trends?.low }
                            ]}
                        />
                    </div>
                </div>
            </main>

            {notification && (
                <div className={`notification ${notification.type}`}>
                    <div className="notif-content">
                        <strong>{notification.title}:</strong> {notification.message}
                    </div>
                </div>
            )}
        </div>
    );
};

export default Dashboard;
