import React, { useState, useEffect } from 'react';
import { jsPDF } from 'jspdf';
import {
    FileText,
    Send,
    Download,
    X,
    AlertTriangle,
    CheckCircle,
    Clock,
    ChevronRight,
    Search,
    Filter,
    Shield,
    Calendar
} from 'lucide-react';
import './ReportsManager.css';
import { BACKEND_URL } from '../constants';

const ReportsManager = ({ user, initialIncidentId }) => {
    const [incidents, setIncidents] = useState([]);
    const [loading, setLoading] = useState(true);
    const [selectedIncident, setSelectedIncident] = useState(null);
    const [searchTerm, setSearchTerm] = useState('');
    const [statusFilter, setStatusFilter] = useState('all');
    const [timeFilter, setTimeFilter] = useState('all');
    const [notification, setNotification] = useState(null);

    const isAdmin = user?.role === 'admin';

    useEffect(() => {
        fetchIncidents();
    }, [timeFilter]);

    const fetchIncidents = async () => {
        if (!user?.access_token) return;
        try {
            setLoading(true);
            const response = await fetch(`${BACKEND_URL}/api/incidents?time=${timeFilter}`, {
                headers: { 'Authorization': `Bearer ${user.access_token}` }
            });
            const data = await response.json();
            setIncidents(data);
        } catch (error) {
            console.error('Error fetching incidents:', error);
            showNotification('Error', 'Failed to load report data', 'error');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        if (initialIncidentId && incidents.length > 0) {
            const incident = incidents.find(i => i.id === initialIncidentId);
            if (incident) {
                setSelectedIncident(incident);
            }
        }
    }, [initialIncidentId, incidents]);

    const handleSendAlert = async (e, incidentId) => {
        e.stopPropagation();
        try {
            const response = await fetch(`${BACKEND_URL}/api/incidents/${incidentId}/send-alert`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${user.access_token}`
                },
                body: JSON.stringify({ user: `${user.firstName} ${user.lastName}` })
            });
            const data = await response.json();
            if (data.status === 'success') {
                showNotification('Success', 'Alert broadcasted to all channels', 'success');
            } else {
                showNotification('Error', data.error || 'Failed to send alert', 'error');
            }
        } catch (error) {
            showNotification('Error', 'Communication failure', 'error');
        }
    };

    const handleDownloadReport = async (incidentId) => {
        try {
            const response = await fetch(`${BACKEND_URL}/api/incidents/${incidentId}/report`, {
                headers: { 'Authorization': `Bearer ${user.access_token}` }
            });
            const data = await response.json();
            if (data.status === 'success') {
                const doc = new jsPDF({ unit: 'mm', format: 'a4' });
                const incident = incidents.find(i => i.id === incidentId) || selectedIncident;
                const pageWidth = doc.internal.pageSize.getWidth();
                const pageHeight = doc.internal.pageSize.getHeight();
                const margin = 16;
                const contentWidth = pageWidth - margin * 2;
                let y = 18;

                const safeText = (val, fallback = 'N/A') => {
                    if (val === null || val === undefined) return fallback;
                    const str = String(val).trim();
                    return str.length ? str : fallback;
                };

                const addPageIfNeeded = (neededHeight) => {
                    if (y + neededHeight > pageHeight - margin) {
                        doc.addPage();
                        y = margin;
                    }
                };

                const addSectionTitle = (title) => {
                    addPageIfNeeded(12);
                    doc.setFont('helvetica', 'bold');
                    doc.setFontSize(12);
                    doc.setTextColor(30, 30, 30);
                    doc.text(title, margin, y);
                    y += 6;
                    doc.setDrawColor(220, 220, 220);
                    doc.line(margin, y, pageWidth - margin, y);
                    y += 6;
                };

                const addParagraph = (text, fontSize = 10) => {
                    const normalized = safeText(text, '');
                    if (!normalized) return;
                    doc.setFont('helvetica', 'normal');
                    doc.setFontSize(fontSize);
                    doc.setTextColor(60, 60, 60);
                    const lines = doc.splitTextToSize(normalized, contentWidth);
                    addPageIfNeeded(lines.length * 5 + 4);
                    doc.text(lines, margin, y);
                    y += lines.length * 5 + 4;
                };

                const addKeyValueRows = (rows) => {
                    rows.forEach(([label, value]) => {
                        const text = `${label}: ${safeText(value)}`;
                        const lines = doc.splitTextToSize(text, contentWidth);
                        addPageIfNeeded(lines.length * 5 + 2);
                        doc.setFont('helvetica', 'normal');
                        doc.setFontSize(10);
                        doc.setTextColor(60, 60, 60);
                        doc.text(lines, margin, y);
                        y += lines.length * 5 + 2;
                    });
                    y += 2;
                };

                const addBulletList = (items) => {
                    if (!items || items.length === 0) return;
                    doc.setFont('helvetica', 'normal');
                    doc.setFontSize(10);
                    doc.setTextColor(60, 60, 60);
                    items.forEach((item) => {
                        const line = `- ${safeText(item, '')}`;
                        const lines = doc.splitTextToSize(line, contentWidth);
                        addPageIfNeeded(lines.length * 5 + 2);
                        doc.text(lines, margin, y);
                        y += lines.length * 5 + 2;
                    });
                    y += 2;
                };

                const addBadge = (label, x, yPos, bg, fg = [255, 255, 255]) => {
                    const text = safeText(label, 'N/A').toUpperCase();
                    doc.setFont('helvetica', 'bold');
                    doc.setFontSize(9);
                    const paddingX = 2;
                    const height = 6;
                    const width = doc.getTextWidth(text) + paddingX * 2;
                    doc.setFillColor(bg[0], bg[1], bg[2]);
                    doc.rect(x, yPos - height + 2, width, height, 'F');
                    doc.setTextColor(fg[0], fg[1], fg[2]);
                    doc.text(text, x + paddingX, yPos);
                };

                const addMetricCards = (cards) => {
                    const gap = 4;
                    const cardWidth = (contentWidth - gap * 2) / 3;
                    const cardHeight = 16;
                    addPageIfNeeded(cardHeight + 6);
                    let x = margin;
                    cards.forEach((card) => {
                        doc.setFillColor(245, 247, 250);
                        doc.setDrawColor(225, 228, 234);
                        doc.rect(x, y, cardWidth, cardHeight, 'F');
                        doc.rect(x, y, cardWidth, cardHeight);
                        doc.setFont('helvetica', 'normal');
                        doc.setFontSize(8);
                        doc.setTextColor(100, 100, 100);
                        doc.text(card.label, x + 4, y + 6);
                        doc.setFont('helvetica', 'bold');
                        doc.setFontSize(12);
                        doc.setTextColor(25, 30, 40);
                        doc.text(card.value, x + 4, y + 13);
                        x += cardWidth + gap;
                    });
                    y += cardHeight + 8;
                };

                const parseRcaResult = (value) => {
                    if (!value) return { raw: '' };
                    if (typeof value === 'object') return { parsed: value, raw: JSON.stringify(value) };
                    const text = String(value).trim();
                    if (text.startsWith('{') && text.endsWith('}')) {
                        try {
                            const parsed = JSON.parse(text);
                            return { parsed, raw: text };
                        } catch {
                            return { raw: text };
                        }
                    }
                    return { raw: text };
                };

                const normalizeList = (value) => {
                    if (!value) return [];
                    if (Array.isArray(value)) return value.map(v => safeText(v, '')).filter(Boolean);
                    if (typeof value === 'string') {
                        return value
                            .split(/\n|•|-\s+/)
                            .map(v => v.trim())
                            .filter(Boolean);
                    }
                    if (typeof value === 'object') {
                        return Object.entries(value).map(([k, v]) => `${k}: ${safeText(v, '')}`);
                    }
                    return [safeText(value, '')];
                };

                const rca = parseRcaResult(incident?.rca_result);
                const parsed = rca.parsed || {};
                const summaryText =
                    parsed.executive_summary ||
                    parsed.summary ||
                    parsed.root_cause ||
                    parsed.analysis ||
                    parsed.findings ||
                    rca.raw;

                const actions = normalizeList(
                    parsed.suggested_actions ||
                    parsed.recommendations ||
                    parsed.next_steps ||
                    parsed.remediation
                );

                const evidence = parsed.evidence || {};
                const evidenceLines = normalizeList(evidence);

                // Header
                doc.setFillColor(25, 33, 55);
                doc.rect(0, 0, pageWidth, 28, 'F');

                doc.setTextColor(255, 255, 255);
                doc.setFontSize(17);
                doc.setFont("helvetica", "bold");
                doc.text("INCIDENT ANALYSIS BRIEF", margin, 18);
                doc.setFontSize(9);
                doc.setFont("helvetica", "normal");
                doc.text("Automated triage summary — not a definitive RCA", margin, 24);

                const status = safeText(incident?.status, 'open').toUpperCase();
                const statusColor = status === 'CLOSED' ? [34, 197, 94] : [234, 88, 12];
                addBadge(status, pageWidth - margin - 28, 18, statusColor);

                y = 38;
                addMetricCards([
                    { label: 'AI Confidence', value: incident?.confidence_score ? `${Math.round(incident.confidence_score * 100)}%` : 'N/A' },
                    { label: 'Priority', value: safeText(incident?.priority, 'P2') },
                    { label: 'Severity', value: safeText(incident?.severity, 'Moderate') }
                ]);

                addSectionTitle("Incident Snapshot");
                addKeyValueRows([
                    ["Incident ID", incident?.id],
                    ["Status", incident?.status],
                    ["Service", incident?.service],
                    ["Alert", incident?.alert_name],
                    ["Detected At", incident?.timestamp ? new Date(incident.timestamp).toLocaleString() : ''],
                    ["Closed At", incident?.closed_at ? new Date(incident.closed_at).toLocaleString() : '']
                ]);

                addSectionTitle("Alert Context");
                const alertPayload = incident?.alert_payload || {};
                const labels = alertPayload.labels || {};
                const annotations = alertPayload.annotations || {};
                addKeyValueRows([
                    ["Summary", annotations.summary],
                    ["Description", annotations.description],
                    ["Region", labels.region],
                    ["Account", labels.account],
                    ["Cluster", labels.cluster],
                    ["Resource", labels.resource]
                ]);

                addSectionTitle("Automated Findings");
                addParagraph(summaryText);

                if (evidenceLines.length > 0) {
                    addSectionTitle("Evidence Highlights");
                    addBulletList(evidenceLines.slice(0, 8));
                }

                if (actions.length > 0) {
                    addSectionTitle("Recommended Actions");
                    addBulletList(actions.slice(0, 10));
                } else {
                    addSectionTitle("Recommended Actions");
                    addBulletList([
                        "Verify alert conditions and current service health.",
                        "Review recent deployments or configuration changes.",
                        "Inspect CloudWatch logs for the impacted ECS service.",
                        "Confirm downstream dependencies and resource saturation."
                    ]);
                }

                addSectionTitle("Notes & Assumptions");
                addParagraph(
                    "This report is generated automatically based on the alert payload and available telemetry. " +
                    "It is intended for triage and may not represent the final root cause."
                );

                const pageCount = doc.getNumberOfPages();
                for (let i = 1; i <= pageCount; i++) {
                    doc.setPage(i);
                    doc.setFontSize(8);
                    doc.setTextColor(140, 140, 140);
                    doc.text(
                        `Generated by RCA AI Platform | Page ${i} of ${pageCount}`,
                        pageWidth - margin,
                        pageHeight - 8,
                        { align: 'right' }
                    );
                }

                doc.save(`Incident-Brief-${incidentId}.pdf`);
                showNotification('Download Started', 'Incident analysis brief generated', 'success');
            }
        } catch (error) {
            console.error('PDF generation failed:', error);
            showNotification('Error', 'Failed to generate PDF report', 'error');
        }
    };

    const showNotification = (title, message, type) => {
        setNotification({ title, message, type });
        setTimeout(() => setNotification(null), 3000);
    };

    const filteredIncidents = incidents.filter(inc => {
        const matchesSearch = inc.alert_name?.toLowerCase().includes(searchTerm.toLowerCase()) ||
            inc.id?.toLowerCase().includes(searchTerm.toLowerCase());
        const matchesStatus = statusFilter === 'all' || inc.status === statusFilter;
        return matchesSearch && matchesStatus;
    });

    const getStatusIcon = (status) => {
        switch (status?.toLowerCase()) {
            case 'open': return <Clock size={16} className="status-icon open" />;
            case 'closed': return <CheckCircle size={16} className="status-icon closed" />;
            default: return <AlertTriangle size={16} className="status-icon" />;
        }
    };

    const stats = {
        open: incidents.filter(i => i.status === 'open').length,
        closed: incidents.filter(i => i.status === 'closed').length,
        critical: incidents.filter(i => i.priority === 'P0' || i.priority === 'critical').length,
        avgConfidence: incidents.length > 0
            ? Math.round((incidents.reduce((acc, curr) => acc + (curr.confidence_score || 0), 0) / incidents.length) * 100)
            : 0
    };

    return (
        <div className="reports-manager">
            <header className="reports-header">
                <div className="header-title">
                    <FileText className="header-icon" />
                    <h1>Incident Reports Center</h1>
                </div>
                <div className="header-controls">
                    <div className="search-box">
                        <Search size={18} />
                        <input
                            type="text"
                            placeholder="Search by ID or Name..."
                            value={searchTerm}
                            onChange={(e) => setSearchTerm(e.target.value)}
                        />
                    </div>
                    <div className="premium-filter-group">
                        <div className="premium-filter-box">
                            <Filter size={18} />
                            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
                                <option value="all">All Status</option>
                                <option value="open">Open</option>
                                <option value="closed">Closed</option>
                            </select>
                        </div>
                        <div className="premium-filter-box">
                            <Calendar size={18} />
                            <select value={timeFilter} onChange={(e) => setTimeFilter(e.target.value)}>
                                <option value="all">All Time</option>
                                <option value="hour">Last Hour</option>
                                <option value="day">Last 24 Hours</option>
                                <option value="week">Last 7 Days</option>
                                <option value="month">Last 30 Days</option>
                            </select>
                        </div>
                    </div>
                </div>
            </header>

            {loading ? (
                <div className="reports-loading">
                    <div className="spinner"></div>
                    <p>Fetching AI generated reports...</p>
                </div>
            ) : (
                <div className="reports-grid">
                    {filteredIncidents.map(inc => (
                        <div
                            key={inc.id}
                            className={`report-card ${selectedIncident?.id === inc.id ? 'active' : ''}`}
                            onClick={() => setSelectedIncident(inc)}
                        >
                            <div className="card-top">
                                <div className="card-id" title={inc.id}>#{inc.id}</div>
                                <div className={`card-status ${inc.status}`}>
                                    {getStatusIcon(inc.status)}
                                    {inc.status}
                                </div>
                            </div>
                            <h3 className="card-name">{inc.alert_name}</h3>
                            <div className="card-footer">
                                <div className="confidence-score">
                                    <Shield size={14} />
                                    <span>
                                        {inc.confidence_score > 0
                                            ? `AI Confidence: ${Math.round(inc.confidence_score * 100)}%`
                                            : "AI Analysis Failed"}
                                    </span>
                                </div>
                                <ChevronRight size={20} className="card-arrow" />
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {selectedIncident && (
                <div className="report-detail-overlay" onClick={() => setSelectedIncident(null)}>
                    <div className="report-detail-modal" onClick={e => e.stopPropagation()}>
                        <button className="close-modal" onClick={() => setSelectedIncident(null)}>
                            <X size={24} />
                        </button>

                        <div className="modal-header">
                            <div className="modal-badge">Incident Analysis View</div>
                            <h2>{selectedIncident.alert_name}</h2>
                            <p className="modal-incident-id">Incident Reference: {selectedIncident.id}</p>
                        </div>

                        <div className="modal-body">
                            <div className="info-grid">
                                <div className="info-item">
                                    <label>Current Status</label>
                                    <div className={`status-pill ${selectedIncident.status}`}>
                                        {getStatusIcon(selectedIncident.status)}
                                        {selectedIncident.status?.toUpperCase()}
                                    </div>
                                </div>
                                <div className="info-item">
                                    <label>AI Engine Confidence</label>
                                    <div className="confidence-track-modal">
                                        <div className="confidence-track-modal-bg">
                                            <div
                                                className="confidence-fill-modal"
                                                style={{
                                                    width: `${(selectedIncident.confidence_score || 0) * 100}%`,
                                                    backgroundColor: (selectedIncident.confidence_score || 0) * 100 > 70 ? 'var(--accent-green)' : 'var(--accent-red)',
                                                    background: (selectedIncident.confidence_score || 0) * 100 > 70 ? 'var(--accent-green)' : 'var(--accent-red)'
                                                }}
                                            ></div>
                                        </div>
                                        <span
                                            style={{ color: (selectedIncident.confidence_score || 0) * 100 > 70 ? 'var(--accent-green)' : 'var(--accent-red)' }}
                                        >
                                            {(selectedIncident.confidence_score || 0) > 0
                                                ? `${Math.round(selectedIncident.confidence_score * 100)}%`
                                                : "N/A (AI Failure)"}
                                        </span>
                                    </div>
                                </div>
                                <div className="info-item">
                                    <label>Service Impacted</label>
                                    <div className="service-name">{selectedIncident.service}</div>
                                </div>
                                <div className="info-item">
                                    <label>Detected At</label>
                                    <div className="timestamp">{new Date(selectedIncident.timestamp).toLocaleString()}</div>
                                </div>
                            </div>

                            <div className="rca-summary">
                                <h3>Root Cause Analysis Findings</h3>
                                <p>{selectedIncident.rca_result}</p>
                            </div>
                        </div>

                        <div className="modal-actions">
                            {isAdmin && (
                                <button className="action-btn alert" onClick={(e) => handleSendAlert(e, selectedIncident.id)}>
                                    <Send size={18} />
                                    Send Alert
                                </button>
                            )}
                            <button className="action-btn download" onClick={() => handleDownloadReport(selectedIncident.id)}>
                                <Download size={18} />
                                Download Incident Report
                            </button>
                        </div>
                    </div>
                </div>
            )}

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

export default ReportsManager;
