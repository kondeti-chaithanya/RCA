import React, { useState, useEffect } from 'react';
import {
    Settings,
    User,
    ChevronRight,
    ExternalLink,
    LogOut,
    ArrowLeft,
    Box,
    Globe,
    Shield,
    Terminal,
    Cpu,
    Database,
    Cloud,
    CheckCircle2,
    AlertCircle,
    Loader2,
    Zap,
    Key,
    Activity,
    Server,
    Bell,
    Copy,
    Check,
    Lock,
    Download,
    ShieldAlert,
    ChevronLeft,
    Mail,
    MessageSquare,
    Slack,
    Trash2,
    X
} from 'lucide-react';
import { QRCodeSVG } from 'qrcode.react';

import './SystemSettings.css';
import { BACKEND_URL } from '../constants';

const INTEGRATION_TOOLS = [
    {
        id: 'newrelic',
        name: 'New Relic',
        icon: <Activity />,
        color: '#1CE783',
        category: 'Observability',
        fields: ['Account ID', 'User API Key'],
        guide: "Connect your New Relic account to allow the AI to pull metrics, traces, and entities for root cause analysis."
    },
    {
        id: 'aws',
        name: 'AWS CloudWatch',
        icon: <Cloud />,
        color: '#FF9900',
        category: 'Cloud',
        fields: ['Access Key ID', 'Secret Access Key', 'Region'],
        guide: "Grant the AI access to your AWS CloudWatch logs and metrics to analyze failures in your EC2 or Lambda environments."
    },
    {
        id: 'datadog',
        name: 'Datadog',
        icon: <Database />,
        color: '#632CA6',
        category: 'Observability',
        fields: ['API Key', 'App Key'],
        guide: "Integrate with Datadog to leverage its powerful dashboard metrics and distributed tracing during AI investigation."
    },
    {
        id: 'webhook',
        name: 'Generic Webhook',
        icon: <Zap />,
        color: '#7C3AED',
        category: 'Custom',
        fields: ['Webhook Name'],
        guide: "Generate a unique endpoint URL that you can use with any monitoring tool (New Relic, AWS, Datadog, etc.) that supports webhooks."
    },
    {
        id: 'custom_api',
        name: 'Custom API',
        icon: <Terminal />,
        color: '#3B82F6',
        category: 'Custom',
        fields: ['Tool Name', 'Base URL', 'Auth Header', 'API Key', 'Auth Prefix'],
        guide: "Connect to any internal or external API by providing the base URL and authentication details. The AI will use these to fetch evidence."
    }
];


const TeamsLogo = ({ size = 20, className = "" }) => (
    <svg
        width={size}
        height={size}
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className={className}
    >
        {/* Background Purple Square */}
        <rect x="2" y="4" width="16" height="16" rx="3" fill="#4B53BC" />
        {/* Foreground Light Purple Square */}
        <rect x="10" y="8" width="12" height="12" rx="2" fill="#6264A7" />
        {/* Stylized 'T' */}
        <path d="M14 11h4M16 11v6" stroke="white" strokeWidth="2" strokeLinecap="round" />
    </svg>
);

const SystemSettings = ({ user, initialTab = 'integrations', onBack, onLogout, isEmbedded = false }) => {
    const isAdmin = user?.role === 'admin';
    const [activeTab, setActiveTab] = useState(initialTab); // integrations, security, notifications

    useEffect(() => {
        const targetTab = (initialTab === 'security' && !isAdmin) ? 'integrations' : initialTab;
        if (targetTab) {
            setActiveTab(targetTab);
        }
    }, [initialTab, isAdmin]);
    const [step, setStep] = useState('selection'); // selection, config, testing, success
    const [selectedTool, setSelectedTool] = useState(null);
    const [configData, setConfigData] = useState({});
    const [testStatus, setTestStatus] = useState('idle'); // idle, loading, success, error
    const [generatedWebhook, setGeneratedWebhook] = useState(null);
    const [copied, setCopied] = useState(false);

    // Security & API States
    const [securitySettings, setSecuritySettings] = useState({
        mfa_enabled: false,
        ip_whitelist_enabled: false,
        session_timeout: '8 Hours'
    });
    const [auditLogs, setAuditLogs] = useState([]);
    const [apiKeys, setApiKeys] = useState([]);
    const [notificationChannels, setNotificationChannels] = useState([]);
    const [isSecurityLoading, setIsSecurityLoading] = useState(false);

    // MFA Setup States
    const [showMfaSetup, setShowMfaSetup] = useState(false);
    const [mfaSetupData, setMfaSetupData] = useState(null);
    const [mfaVerifyCode, setMfaVerifyCode] = useState('');
    const [mfaError, setMfaError] = useState('');
    const [showMfaSuccess, setShowMfaSuccess] = useState(false);

    // API Key Generation States
    const [showKeyGenForm, setShowKeyGenForm] = useState(false);
    const [newKeyName, setNewKeyName] = useState('New API Key');
    const [revokingKeyId, setRevokingKeyId] = useState(null);

    // Notification states
    const [showChannelForm, setShowChannelForm] = useState(null); // 'email', 'teams', 'slack', or null
    const [editingChannel, setEditingChannel] = useState(null);
    const [formData, setFormData] = useState({});
    const [localIpWhitelist, setLocalIpWhitelist] = useState('');
    const [isIpUpdating, setIsIpUpdating] = useState(false);

    // Sync local IP whitelist when data is fetched, but only if not busy
    useEffect(() => {
        if (!isIpUpdating) {
            setLocalIpWhitelist(securitySettings.ip_whitelist || '');
        }
    }, [securitySettings.ip_whitelist, isIpUpdating]);

    // Fetch Security Data
    const fetchSecurityData = async () => {
        setIsSecurityLoading(true);
        try {
            const [keysRes, settingsRes, logsRes] = await Promise.all([
                fetch(`${BACKEND_URL}/api/security/keys`, { headers: { 'Authorization': `Bearer ${user.access_token}` } }),
                fetch(`${BACKEND_URL}/api/security/settings`, { headers: { 'Authorization': `Bearer ${user.access_token}` } }),
                fetch(`${BACKEND_URL}/api/security/logs`, { headers: { 'Authorization': `Bearer ${user.access_token}` } })
            ]);

            if (keysRes.ok) setApiKeys(await keysRes.json());
            if (settingsRes.ok) setSecuritySettings(await settingsRes.json());
            if (logsRes.ok) setAuditLogs(await logsRes.json());
        } catch (error) {
            console.error("Failed to fetch security data", error);
        } finally {
            setIsSecurityLoading(false);
        }
    };

    useEffect(() => {
        if (activeTab === 'security') {
            fetchSecurityData();
        } else if (activeTab === 'notifications') {
            fetchNotificationChannels();
        }
    }, [activeTab]);

    const fetchNotificationChannels = async () => {
        try {
            const response = await fetch(`${BACKEND_URL}/api/notifications/channels`, {
                headers: { 'Authorization': `Bearer ${user.access_token}` }
            });
            const data = await response.json();
            setNotificationChannels(data);
        } catch (error) {
            console.error("Failed to fetch notification channels", error);
        }
    };

    const handleSaveChannel = async (e) => {
        e.preventDefault();
        try {
            const response = await fetch(`${BACKEND_URL}/api/notifications/channels/save`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${user.access_token}`
                },
                body: JSON.stringify({
                    ...editingChannel,
                    type: showChannelForm,
                    config: formData,
                    email: user.email
                })
            });
            if (response.ok) {
                setShowChannelForm(null);
                setEditingChannel(null);
                setFormData({});
                fetchNotificationChannels();
            }
        } catch (error) {
            console.error("Failed to save channel", error);
        }
    };

    const handleDeleteChannel = async (id) => {
        try {
            const response = await fetch(`${BACKEND_URL}/api/security/notifications/${id}`, {
                method: 'DELETE',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email: user.email })
            });
            if (response.ok) {
                fetchNotificationChannels();
            }
        } catch (error) {
            console.error("Failed to delete channel", error);
        }
    };

    const handleUpdateSettings = async (updates) => {
        try {
            const response = await fetch(`${BACKEND_URL}/api/security/settings/update`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${user.access_token}`
                },
                body: JSON.stringify({
                    ...updates,
                    email: user.email
                })
            });
            if (response.ok) {
                const updated = await response.json();
                setSecuritySettings(updated);
            }
        } catch (error) {
            console.error("Failed to update security settings", error);
        }
    };

    const handleToggleChannel = async (id, active) => {
        try {
            const response = await fetch(`${BACKEND_URL}/api/security/notifications/${id}/toggle`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ active, email: user.email })
            });
            if (response.ok) {
                fetchNotificationChannels();
            }
        } catch (error) {
            console.error("Failed to toggle channel", error);
        }
    };

    const handleTestChannel = async () => {
        try {
            const res = await fetch(`${BACKEND_URL}/api/security/notifications/test`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    type: showChannelForm,
                    config: formData,
                    email: user.email
                })
            });
            const result = await res.json();
            if (res.ok) {
                alert("Test notification sent successfully! Please check your " + showChannelForm + ".");
            } else {
                alert("Error: " + (result.error || "Failed to send test notification."));
            }
        } catch (error) {
            console.error("Failed to test channel", error);
            alert("Error: Internal system failure while testing connection.");
        }
    };

    const formatTimestamp = (ts) => {
        if (!ts) return 'N/A';
        try {
            // Check if it's already a formatted string (old format) or ISO
            const date = new Date(ts);
            if (isNaN(date.getTime())) return ts; // Return as is if not a valid date string

            return new Intl.DateTimeFormat('en-US', {
                month: 'short',
                day: '2-digit',
                year: 'numeric',
                hour: '2-digit',
                minute: '2-digit',
                hour12: true
            }).format(date);
        } catch (e) {
            return ts;
        }
    };

    const handleGenerateKey = () => {
        setNewKeyName('New API Key');
        setShowKeyGenForm(true);
    };

    const submitGenerateKey = async () => {
        try {
            const res = await fetch(`${BACKEND_URL}/api/security/keys/generate`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${user.access_token}`
                },
                body: JSON.stringify({
                    name: newKeyName,
                    email: user.email,
                    user: `${user.firstName} ${user.lastName}`
                })
            });
            if (res.ok) {
                fetchSecurityData();
                setShowKeyGenForm(false);
                setNewKeyName('New API Key');
            } else {
                alert("Failed to generate API key. Please check your backend connection.");
            }
        } catch (error) {
            console.error("Failed to generate key", error);
            alert("An error occurred while connecting to the security server.");
        }
    };

    const handleRevokeKey = (keyId) => {
        setRevokingKeyId(keyId);
    };

    const confirmRevokeKey = async (keyId) => {
        try {
            const response = await fetch(`${BACKEND_URL}/api/security/keys/${keyId}`, {
                method: 'DELETE',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email: user.email })
            });
            if (response.ok) {
                setRevokingKeyId(null);
                fetchSecurityData();
            } else {
                alert("Failed to revoke API key.");
            }
        } catch (error) {
            console.error("Failed to revoke key", error);
            alert("Error connecting to the security server.");
        }
    };

    const handleStartMfaSetup = async () => {
        try {
            const response = await fetch(`${BACKEND_URL}/api/security/mfa/setup`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email: user.email })
            });
            const data = await response.json();
            if (data.status === 'success') {
                setMfaSetupData(data);
                setShowMfaSetup(true);
            }
        } catch (error) {
            console.error("Failed to start MFA setup", error);
        }
    };

    const handleVerifyMfaSetup = async () => {
        setMfaError('');
        try {
            const response = await fetch(`${BACKEND_URL}/api/security/mfa/verify`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    email: user.email,
                    code: mfaVerifyCode
                })
            });
            const data = await response.json();
            if (data.status === 'success') {
                setShowMfaSetup(false);
                setMfaSetupData(null);
                setMfaVerifyCode('');
                setShowMfaSuccess(true);

                // Auto-hide success message after 5 seconds
                setTimeout(() => setShowMfaSuccess(false), 5000);

                // After successful user enrollment, ALSO update global system policy
                await handleUpdateSettings({ mfa_enabled: true }, true);
                fetchSecurityData();
            } else {
                setMfaError(data.message || 'Verification failed');
            }
        } catch (error) {
            console.error("Failed to verify MFA setup", error);
            setMfaError('An error occurred during verification.');
        }
    };

    const handleExportLogs = () => {
        if (auditLogs.length === 0) return;

        const headers = ['Event', 'User', 'IP Address', 'Timestamp', 'Status'];
        const csvRows = [
            headers.join(','),
            ...auditLogs.map(log => [
                `"${log.event}"`,
                `"${log.user}"`,
                `"${log.ip}"`,
                `"${log.timestamp}"`,
                `"${log.status}"`
            ].join(','))
        ];

        const csvContent = csvRows.join('\n');
        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.setAttribute('href', url);
        link.setAttribute('download', `security_audit_logs_${new Date().toISOString().split('T')[0]}.csv`);
        link.style.visibility = 'hidden';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);

        // Log the export action (optional client side, but we'll do it via backend if needed)
        fetch(`${BACKEND_URL}/api/security/audit-logs/export`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${user.access_token}` }
        })
            .catch(err => console.error("Failed to log export action", err));
    };

    const copyToClipboard = async (text) => {
        try {
            if (navigator.clipboard) {
                await navigator.clipboard.writeText(text);
            } else {
                // Fallback for non-secure HTTP contexts
                const textArea = document.createElement("textarea");
                textArea.value = text;
                textArea.style.position = "fixed";  // Avoid scrolling to bottom
                document.body.appendChild(textArea);
                textArea.focus();
                textArea.select();
                try {
                    document.execCommand('copy');
                } catch (err) {
                    console.error('Fallback copy failed', err);
                }
                document.body.removeChild(textArea);
            }
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
        } catch (err) {
            console.error('Copy failed', err);
        }
    };


    const handleToolSelect = (tool) => {
        setSelectedTool(tool);
        setStep('config');
        setConfigData({});
        setGeneratedWebhook(null);
        setCopied(false);
    };


    const handleInputChange = (field, value) => {
        setConfigData(prev => ({ ...prev, [field]: value }));
    };

    const runConnectionTest = async () => {
        if (selectedTool.id === 'webhook') {
            await handleGenerateWebhook();
            return;
        }

        setTestStatus('loading');
        setStep('testing');


        // Simulate connection logic
        setTimeout(async () => {
            const isSuccess = Object.values(configData).every(v => v && v.length > 3);
            if (isSuccess) {
                try {
                    // Explicit mapping based on tool ID
                    const mappedConfig = {};
                    if (selectedTool.id === 'newrelic') {
                        mappedConfig.nrAccountId = configData['Account ID'];
                        mappedConfig.nrApiKey = configData['User API Key'];
                    } else if (selectedTool.id === 'aws') {
                        mappedConfig.awsAccessKey = configData['Access Key ID'];
                        mappedConfig.awsSecretKey = configData['Secret Access Key'];
                        mappedConfig.awsRegion = configData['Region'] || 'us-east-1';
                    } else if (selectedTool.id === 'datadog') {
                        mappedConfig.ddApiKey = configData['API Key'];
                        mappedConfig.ddAppKey = configData['App Key'];
                    } else if (selectedTool.id === 'custom_api') {
                        mappedConfig.toolName = configData['Tool Name'];
                        mappedConfig.baseUrl = configData['Base URL'];
                        mappedConfig.authHeader = configData['Auth Header'] || 'Authorization';
                        mappedConfig.apiKey = configData['API Key'];
                        mappedConfig.authPrefix = configData['Auth Prefix'] || 'Bearer';
                    } else {
                        // Fallback mapping
                        Object.entries(configData).forEach(([key, value]) => {
                            const normalizedKey = key.toLowerCase().replace(/[^a-zA-Z0-9]/g, '');
                            mappedConfig[normalizedKey] = value;
                        });
                    }

                    const response = await fetch(`${BACKEND_URL}/api/integrations/connect`, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'Authorization': `Bearer ${user.access_token}`
                        },
                        body: JSON.stringify({
                            tool_id: selectedTool.id,
                            config: mappedConfig,
                            email: user.email
                        })
                    });

                    if (!response.ok) throw new Error('Failed to save integration');

                    setTestStatus('success');
                    setTimeout(() => setStep('success'), 1500);
                } catch (error) {
                    console.error("Integration failed:", error);
                    setTestStatus('error');
                    setTimeout(() => setStep('config'), 2000);
                }
            } else {
                setTestStatus('error');
                setTimeout(() => setStep('config'), 2000);
            }
        }, 3000);
    };

    const [testPayloadStatus, setTestPayloadStatus] = useState('idle'); // idle, sending, success

    const handleGenerateWebhook = async () => {
        setTestStatus('loading');
        setStep('testing');
        try {
            const requestBody = JSON.stringify({
                name: configData['Webhook Name'] || 'Inbound Webhook',
                email: user.email
            });

            let res = null;
            let data = null;
            let lastError = null;

            // Retry transient upstream failures (e.g., 503 during backend warm-up).
            for (let attempt = 1; attempt <= 3; attempt++) {
                res = await fetch(`${BACKEND_URL}/api/integrations/webhook/generate`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': `Bearer ${user.access_token}`
                    },
                    body: requestBody
                });

                const raw = await res.text();
                try {
                    data = raw ? JSON.parse(raw) : {};
                } catch {
                    data = { error: raw || `HTTP ${res.status}` };
                }

                if (res.ok && !data.error) {
                    setGeneratedWebhook(data);
                    setTestStatus('success');
                    setTimeout(() => setStep('success'), 1200);
                    return;
                }

                lastError = data?.error || `HTTP ${res.status}`;
                if (res.status !== 503 || attempt === 3) {
                    break;
                }
                await new Promise((resolve) => setTimeout(resolve, 700 * attempt));
            }

            throw new Error(lastError || 'Webhook generation failed');
        } catch (error) {
            console.error("Webhook generation failed:", error);
            setTestStatus('error');
            setTimeout(() => setStep('config'), 2000);
        }
    };

    const sendTestPayload = async () => {
        if (!generatedWebhook || !generatedWebhook.token) return;
        setTestPayloadStatus('sending');
        try {
            // Using relative path via BACKEND_URL to avoid CORS/Mixed Content issues
            const testUrl = `${BACKEND_URL}/api/alert/${generatedWebhook.token}`;
            const response = await fetch(testUrl, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    receiver: "RCA-Integration-Tester",
                    status: "firing",
                    alerts: [{
                        status: "firing",
                        labels: {
                            alertname: "ConnectionTest",
                            severity: "info",
                            service: "webhook-tester"
                        },
                        annotations: {
                            summary: "Test payload from RCA Integration Wizard",
                            description: "If you see this, the RCA engine successfully received your signal!"
                        },
                        startsAt: new Date().toISOString()
                    }]
                })
            });
            if (response.ok) {
                setTestPayloadStatus('success');
            } else {
                setTestPayloadStatus('error');
            }
        } catch (error) {
            console.error("Test payload failed:", error);
            setTestPayloadStatus('error');
        }
    };



    return (
        <div className={`settings-layout ${isEmbedded ? 'embedded' : ''}`}>
            {!isEmbedded && (
                <aside className="settings-sidebar">
                    <button className="back-btn" onClick={onBack}>
                        <ArrowLeft size={18} />
                        <span>Back to Dashboard</span>
                    </button>

                    <div className="settings-profile">
                        <div className="profile-hero">
                            <div className="avatar-large">
                                {user?.firstName?.[0] || 'U'}
                            </div>
                            <div className="profile-info">
                                <h2>{user?.firstName} {user?.lastName}</h2>
                                <span className="role-badge">{user?.role?.toUpperCase()}</span>
                            </div>
                        </div>
                    </div>

                    <nav className="settings-nav">
                        <button
                            className={`nav-link ${activeTab === 'integrations' ? 'active' : ''}`}
                            onClick={() => { setActiveTab('integrations'); setStep('selection'); }}
                        >
                            <Zap size={20} />
                            <span>Webhook Integration</span>
                        </button>
                        <button
                            className={`nav-link ${activeTab === 'tools' ? 'active' : ''}`}
                            onClick={() => { setActiveTab('tools'); setStep('selection'); }}
                        >
                            <Cpu size={20} />
                            <span>Tools Integration</span>
                        </button>
                        {isAdmin && (
                            <button
                                className={`nav-link ${activeTab === 'security' ? 'active' : ''}`}
                                onClick={() => setActiveTab('security')}
                            >
                                <Shield size={20} />
                                <span>System Settings</span>
                            </button>
                        )}
                        <button
                            className={`nav-link ${activeTab === 'notifications' ? 'active' : ''}`}
                            onClick={() => setActiveTab('notifications')}
                        >
                            <Bell size={20} />
                            <span>Notification Integration</span>
                        </button>
                        <button className="logout-nav-btn" onClick={onLogout}>
                            <LogOut size={20} />
                            <span>Logout</span>
                        </button>
                    </nav>

                    <div className="ai-suggestion-box">
                        <div className="suggestion-header">
                            <Zap size={16} />
                            <span>AI Suggestion</span>
                        </div>
                        {activeTab === 'integrations' ? (
                            <p>Use the <strong>Unified Webhook</strong> to connect your entire stack. It's the most reliable way to feed cross-service data into our RCA agent.</p>
                        ) : (
                            <p>Connect your <strong>Observability Tools</strong> directly. This allows the AI to pull live metrics and traces, leading to 40% faster root cause detection.</p>
                        )}
                    </div>
                </aside>
            )}

            <main className="settings-content">
                {isEmbedded && (
                    <div className="embedded-profile-header animate-fade-in">
                        <div className="avatar-med">
                            {user?.firstName?.[0] || 'U'}
                        </div>
                        <div className="profile-text">
                            <h2>{user?.firstName} {user?.lastName}</h2>
                            <span className="role-tag">{user?.role?.toUpperCase()}</span>
                        </div>
                    </div>
                )}
                {activeTab === 'integrations' && (
                    <header className="view-header animate-fade-in" style={{ marginBottom: '30px' }}>
                        <h1>Webhook Alert Integration</h1>
                        <p>Generate a unique endpoint URL for your monitoring tools to push alerts directly to the AI agents.</p>
                    </header>
                )}

                {activeTab === 'tools' && (
                    <header className="view-header animate-fade-in" style={{ marginBottom: '30px' }}>
                        <h1>Direct Tools Integration</h1>
                        <p>Configure direct API access to your observability platforms, cloud services, and custom tools.</p>
                    </header>
                )}

                {(activeTab === 'integrations' || activeTab === 'tools') && (
                    <>
                        <div className="wizard-progress">
                            <div className={`progress-step ${step === 'selection' || step === 'config' || step === 'testing' || step === 'success' ? 'active' : ''} ${step !== 'selection' ? 'completed' : ''}`}>
                                <div className="step-num">{step !== 'selection' ? <Check size={16} /> : '1'}</div>
                                <span>Integration Type</span>
                            </div>
                            <div className={`progress-line ${step !== 'selection' ? 'filled' : ''}`}></div>
                            <div className={`progress-step ${step === 'config' || step === 'testing' || step === 'success' ? 'active' : ''} ${step === 'testing' || step === 'success' ? 'completed' : ''}`}>
                                <div className="step-num">{step === 'testing' || step === 'success' ? <Check size={16} /> : '2'}</div>
                                <span>Configure</span>
                            </div>
                            <div className="progress-line"></div>
                            <div className={`progress-step ${step === 'testing' || step === 'success' ? 'active' : ''} ${testPayloadStatus === 'success' ? 'completed' : ''}`}>
                                <div className="step-num">{testPayloadStatus === 'success' ? <Check size={16} /> : '3'}</div>
                                <span>Test & Verify</span>
                            </div>
                        </div>

                        {step === 'selection' && (
                            <div className="wizard-view animate-fade-in">
                                <div className="tools-grid">
                                    {INTEGRATION_TOOLS
                                        .filter(tool => activeTab === 'integrations' ? tool.id === 'webhook' : tool.id !== 'webhook')
                                        .map(tool => (
                                            <button key={tool.id} className="tool-select-card" onClick={() => handleToolSelect(tool)}>
                                                <div className="tool-icon-wrapper" style={{ backgroundColor: tool.color }}>
                                                    {tool.icon}
                                                </div>
                                                <h3>{tool.name}</h3>
                                                <span className="tool-category">{tool.category}</span>
                                            </button>
                                        ))}
                                </div>
                            </div>
                        )}

                        {step === 'config' && (
                            <div className="wizard-view animate-slide-up">
                                <button className="back-link" onClick={() => setStep('selection')}>
                                    <ArrowLeft size={16} /> Back to Integration Type
                                </button>
                                <div className="config-container">
                                    <div className="config-header">
                                        <div className="tool-brand" style={{ backgroundColor: selectedTool.color }}>
                                            {selectedTool.icon}
                                        </div>
                                        <div className="brand-text">
                                            <h2>Configure {selectedTool.name}</h2>
                                            <p>{selectedTool.guide}</p>
                                        </div>
                                    </div>

                                    <form className="config-form" onSubmit={(e) => { e.preventDefault(); runConnectionTest(); }}>
                                        {selectedTool.fields.map(field => (
                                            <div className="form-group" key={field}>
                                                <label>{field}</label>
                                                <div className="input-with-icon">
                                                    {field.includes('Key') || field.includes('Secret') || field.includes('Token') ? (
                                                        <Key size={18} className="input-icon" />
                                                    ) : (
                                                        <Activity size={18} className="input-icon" />
                                                    )}
                                                    <input
                                                        type={field.toLowerCase().includes('key') || field.toLowerCase().includes('token') || field.toLowerCase().includes('secret') ? 'password' : 'text'}
                                                        placeholder={`Enter your ${field}`}
                                                        value={configData[field] || ''}
                                                        onChange={(e) => handleInputChange(field, e.target.value)}
                                                        required
                                                    />
                                                </div>
                                            </div>
                                        ))}
                                        <div className="form-actions">
                                            <button type="submit" className="test-btn">
                                                {selectedTool.id === 'webhook' ? 'Generate Endpoint' : 'Verify & Integrate'}
                                                {testStatus === 'loading' ? <Loader2 className="animate-spin" size={18} /> : <Activity size={18} />}
                                            </button>
                                        </div>
                                    </form>

                                </div>
                            </div>
                        )}

                        {step === 'testing' && (
                            <div className="wizard-view testing-view animate-fade-in">
                                <div className="testing-visual">
                                    <div className="connection-line">
                                        <div className="node platform">RCA</div>
                                        <div className="pulse-line">
                                            <div className="bit"></div>
                                        </div>
                                        <div className="node tool" style={{ backgroundColor: selectedTool.color }}>
                                            {selectedTool.name[0]}
                                        </div>
                                    </div>
                                </div>
                                <h2>{selectedTool.id === 'webhook' ? 'Generating Secure Endpoint...' : 'Testing Handshake...'}</h2>
                                <p>{selectedTool.id === 'webhook'
                                    ? 'Our AI is provisioning a unique tokenized URL for your integration.'
                                    : `Our AI is verifying permissions with ${selectedTool.name}'s API.`}</p>
                                <div className="test-logs">
                                    {selectedTool.id === 'webhook' ? (
                                        <>
                                            <div className="log-line">→ Creating unique webhook token...</div>
                                            <div className="log-line">→ Vaulting secure credentials...</div>
                                            <div className="log-line">→ Mapping endpoint to RCA engine...</div>
                                        </>
                                    ) : (
                                        <>
                                            <div className="log-line">→ Handshaking with {selectedTool.name}...</div>
                                            <div className="log-line">→ Validating API credentials...</div>
                                            <div className="log-line">→ Checking Webhook reachability...</div>
                                        </>
                                    )}
                                </div>
                            </div>
                        )}


                        {step === 'success' && (
                            <div className="wizard-view success-view animate-pop-in">
                                <div className="success-icon">
                                    {testPayloadStatus === 'success' ? <CheckCircle2 size={80} color="#00FFCA" /> : <Zap size={80} color="#7C3AED" />}
                                </div>
                                <h1>{
                                    selectedTool.id !== 'webhook'
                                        ? 'Complete & Go to Dashboard'
                                        : testPayloadStatus === 'success'
                                            ? 'Complete & Go to Dashboard'
                                            : testPayloadStatus === 'error'
                                                ? 'Transmission Failed'
                                                : 'Step 3: Verification'
                                }</h1>
                                <p>{testPayloadStatus === 'success'
                                    ? 'Your endpoint is successfully receiving signals. You are all set!'
                                    : testPayloadStatus === 'error'
                                        ? 'Unable to reach the endpoint. Please check your network or try again.'
                                        : 'Endpoint generated. Now let\'s verify the connection by sending a test payload.'}</p>

                                {selectedTool.id === 'webhook' && (
                                    <div className="generated-webhook-box">
                                        <label className="webhook-status-label">
                                            <Zap size={12} className="pulse-icon" />
                                            {generatedWebhook ? 'Live Endpoint Ready' : 'Provisioning Endpoint...'}
                                        </label>
                                        <div className="url-container">
                                            <div className="url-display">
                                                <span className="webhook-url-text">
                                                    {generatedWebhook?.url || "Generating unique endpoint..."}
                                                </span>
                                            </div>
                                            <button
                                                className="copy-action-btn"
                                                onClick={() => copyToClipboard(generatedWebhook?.url)}
                                                disabled={!generatedWebhook}
                                                title="Copy to clipboard"
                                            >
                                                {copied ? <Check size={18} color="#00FFCA" /> : <Copy size={18} />}
                                            </button>
                                        </div>
                                    </div>
                                )}

                                <div className="verification-actions">
                                    {selectedTool.id === 'webhook' ? (
                                        testPayloadStatus !== 'success' ? (
                                            <button className={`test-payload-btn ${testPayloadStatus === 'error' ? 'retry' : ''}`} onClick={sendTestPayload} disabled={testPayloadStatus === 'sending'}>
                                                {testPayloadStatus === 'sending' ? 'Sending...' : testPayloadStatus === 'error' ? 'Retry Test Signal' : 'Send Test Alert'}
                                                {testPayloadStatus === 'sending' ? <Loader2 className="animate-spin" size={18} /> : <Activity size={18} />}
                                            </button>
                                        ) : (
                                            <button className="finish-btn" onClick={onBack}>
                                                Finish & Go to Dashboard
                                            </button>
                                        )
                                    ) : (
                                        <button className="finish-btn animate-pop-in" onClick={onBack}>
                                            Complete & Go to Dashboard
                                        </button>
                                    )}
                                </div>

                                {selectedTool.id === 'webhook' ? (
                                    <div className="next-steps-container">
                                        <h4>Complete these Final Steps:</h4>
                                        <ul>
                                            <li><strong>1. Copy</strong> the URL above and paste it into your tool (Grafana, CloudWatch, etc).</li>
                                            <li><strong>2. Test</strong> by clicking "Send Test Alert" to ensure the RCA engine is receiving signals.</li>
                                            <li><strong>3. Finish</strong> and go to the Dashboard to see real-time investigations unfold.</li>
                                        </ul>
                                    </div>
                                ) : (
                                    <div className="next-steps-container success-notice">
                                        <div className="notice-icon"><Shield size={20} /></div>
                                        <div className="notice-text">
                                            <h4>Direct Integration Active</h4>
                                            <p>The AI Agent now has direct read-access to your <strong>{selectedTool.name}</strong> telemetry. No further action is required.</p>
                                        </div>
                                    </div>
                                )}
                            </div>
                        )}
                    </>
                )}

                {activeTab === 'security' && (
                    <div className="security-center animate-fade-in">
                        <header className="view-header">
                            <h1>Security & API Center</h1>
                            <p>Manage your system access keys, audit security logs, and control authentication policies.</p>
                        </header>

                        {user?.role !== 'admin' ? (
                            <div className="access-denied-container animate-pop-in">
                                <div className="access-denied-card">
                                    <div className="denied-icon">
                                        <ShieldAlert size={48} />
                                    </div>
                                    <h2>Access Restricted</h2>
                                    <p>The Security & API Center is only available to administrators. Please contact your system administrator if you believe this is an error.</p>
                                    <div className="denied-meta">
                                        <span>Current Role: <strong>{user?.role || 'Viewer'}</strong></span>
                                        <span>Required: <strong>Admin</strong></span>
                                    </div>
                                    <button className="back-home-btn" onClick={() => setActiveTab('integrations')}>
                                        <ChevronLeft size={16} />
                                        Back to Integrations
                                    </button>
                                </div>
                            </div>
                        ) : (
                            showMfaSetup ? (
                                <div className="mfa-setup-inline-card animate-slide-up">
                                    <div className="card-header-premium">
                                        <div className="header-title">
                                            <Shield size={24} className="mfa-icon-shield" />
                                            <h2>Complete MFA Setup</h2>
                                        </div>
                                        <button className="inline-close-btn" onClick={() => setShowMfaSetup(false)}>×</button>
                                    </div>

                                    <div className="card-body-premium">
                                        <div className="mfa-onboarding-steps-inline">
                                            <div className="onboarding-step-inline">
                                                <div className="step-badge">1</div>
                                                <p>Scan this QR code or enter the secret key in your authenticator app (Google Authenticator, Authy, etc.)</p>
                                            </div>

                                            <div className="inline-qr-layout">
                                                <div className="qr-code-card-inline">
                                                    <div className="qr-scanner-wrapper">
                                                        {mfaSetupData?.provisioning_uri ? (
                                                            <QRCodeSVG
                                                                value={mfaSetupData.provisioning_uri}
                                                                size={200}
                                                                level="H"
                                                                includeMargin={true}
                                                                className="mfa-qr-svg"
                                                            />
                                                        ) : (
                                                            <div className="qr-placeholder">
                                                                <Loader2 className="animate-spin" size={32} />
                                                            </div>
                                                        )}
                                                    </div>
                                                    <div className="qr-card-footer">
                                                        <div className="status-badge-live">
                                                            <div className="pulse-dot"></div>
                                                            <span>AUTHENTICATOR READY</span>
                                                        </div>
                                                    </div>
                                                </div>

                                                <div className="setup-verification-side">
                                                    <div className="secret-premium-display-inline">
                                                        <label>Secret Configuration Key</label>
                                                        <div className="secret-row">
                                                            <div className="secret-code-box">
                                                                <code>{mfaSetupData?.secret}</code>
                                                            </div>
                                                            <button className="secret-copy-btn" onClick={() => copyToClipboard(mfaSetupData?.secret)}>
                                                                {copied ? <Check size={18} color="#A78BFA" /> : <Copy size={18} />}
                                                            </button>
                                                        </div>
                                                    </div>

                                                    <div className="verification-step-inline">
                                                        <div className="onboarding-step-inline">
                                                            <div className="step-badge">2</div>
                                                            <p>Enter 6-digit verification code</p>
                                                        </div>
                                                        <div className="mfa-verify-input-wrapper-inline">
                                                            <input
                                                                type="text"
                                                                className="premium-mfa-input-inline"
                                                                placeholder="0 0 0 | 0 0 0"
                                                                maxLength="6"
                                                                value={mfaVerifyCode}
                                                                onChange={(e) => setMfaVerifyCode(e.target.value.replace(/\D/g, ''))}
                                                                autoFocus
                                                            />
                                                        </div>
                                                        {mfaError && <span className="mfa-error-inline">{mfaError}</span>}

                                                        <div className="setup-actions-inline">
                                                            <button className="premium-cancel-btn" onClick={() => setShowMfaSetup(false)}>Cancel</button>
                                                            <button
                                                                className={`premium-enable-btn ${mfaVerifyCode.length === 6 ? 'active' : ''}`}
                                                                onClick={handleVerifyMfaSetup}
                                                                disabled={mfaVerifyCode.length !== 6}
                                                            >
                                                                Verify & Activate
                                                            </button>
                                                        </div>
                                                    </div>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            ) : (
                                <div className="security-grid">
                                    {showMfaSuccess && (
                                        <div className="mfa-success-banner animate-pop-in">
                                            <CheckCircle2 size={18} />
                                            <span>Multi-Factor Authentication enabled successfully!</span>
                                        </div>
                                    )}
                                    <div className="security-card main-card">
                                        <div className="card-header">
                                            <div className="header-text">
                                                <h3>API Access Keys</h3>
                                                <p>Use these keys to authenticate external requests to the RCA engine.</p>
                                            </div>
                                            {!showKeyGenForm && (
                                                <button className="create-key-btn" onClick={handleGenerateKey}>
                                                    <Key size={16} />
                                                    Generate New Key
                                                </button>
                                            )}
                                        </div>

                                        {showKeyGenForm && (
                                            <div className="key-gen-form-inline animate-slide-up" style={{ margin: '0 20px 20px' }}>
                                                <div className="form-info">
                                                    <h4>New API Key</h4>
                                                    <p>Give your key a descriptive name to track its usage.</p>
                                                </div>
                                                <div className="inline-form-row">
                                                    <input
                                                        type="text"
                                                        className="premium-inline-input"
                                                        placeholder="Key Name (e.g. Production CI/CD)"
                                                        value={newKeyName}
                                                        onChange={(e) => setNewKeyName(e.target.value)}
                                                        autoFocus
                                                    />
                                                    <div className="inline-form-actions">
                                                        <button
                                                            className="premium-cancel-btn-small"
                                                            onClick={() => setShowKeyGenForm(false)}
                                                        >
                                                            Cancel
                                                        </button>
                                                        <button
                                                            className={`premium-confirm-btn-small ${newKeyName.trim() ? 'active' : ''}`}
                                                            onClick={submitGenerateKey}
                                                            disabled={!newKeyName.trim()}
                                                        >
                                                            Confirm & Generate
                                                        </button>
                                                    </div>
                                                </div>
                                            </div>
                                        )}
                                        <div className="api-keys-list">
                                            {isSecurityLoading ? (
                                                <div className="loading-state">
                                                    <Loader2 className="animate-spin" />
                                                    <p>Loading API Keys...</p>
                                                </div>
                                            ) : apiKeys.length === 0 ? (
                                                <div className="empty-state">
                                                    <p>No API keys generated yet.</p>
                                                </div>
                                            ) : (
                                                apiKeys.map(key => (
                                                    <div key={key.id} className={`api-key-item animate-fade-in ${revokingKeyId === key.id ? 'revoking' : ''}`}>
                                                        {revokingKeyId === key.id ? (
                                                            <div className="revoke-confirmation-inline">
                                                                <div className="confirmation-text">
                                                                    <ShieldAlert size={20} className="warning-icon" />
                                                                    <div className="text-content">
                                                                        <strong>Revoke this key?</strong>
                                                                        <span>This will immediately disable all external access using this token.</span>
                                                                    </div>
                                                                </div>
                                                                <div className="confirmation-actions">
                                                                    <button className="cancel-revoke-btn" onClick={() => setRevokingKeyId(null)}>
                                                                        Keep Key
                                                                    </button>
                                                                    <button className="confirm-revoke-btn" onClick={() => confirmRevokeKey(key.id)}>
                                                                        Revoke Key
                                                                    </button>
                                                                </div>
                                                            </div>
                                                        ) : (
                                                            <>
                                                                <div className="key-info">
                                                                    <div className="key-name-row">
                                                                        <strong>{key.name}</strong>
                                                                        <span className="status-dot-active"></span>
                                                                        <span className="status-text">{key.status}</span>
                                                                    </div>
                                                                    <code>{key.key}</code>
                                                                    <span className="key-meta">Created {formatTimestamp(key.created)}</span>
                                                                </div>
                                                                <div className="key-actions">
                                                                    <button className="icon-btn" title="Copy Key" onClick={() => copyToClipboard(key.key)}>
                                                                        <Copy size={16} />
                                                                    </button>
                                                                    <button className="icon-btn revoke" title="Revoke Key" onClick={() => handleRevokeKey(key.id)}>
                                                                        <AlertCircle size={16} />
                                                                    </button>
                                                                </div>
                                                            </>
                                                        )}
                                                    </div>
                                                ))
                                            )}
                                        </div>
                                    </div>

                                    <div className="security-card sidebar-card">
                                        <h3>Auth Controls</h3>
                                        <div className="control-item">
                                            <div className="control-label">
                                                <div className="label-with-badge">
                                                    <span>Multi-Factor Auth</span>
                                                    {securitySettings.mfa_enabled && (
                                                        <span className="status-badge-premium">ACTIVE</span>
                                                    )}
                                                </div>
                                                <small>Require 2FA for all admins</small>
                                            </div>
                                            <div className="toggle-switch-container" onClick={() => {
                                                if (!securitySettings.mfa_enabled) {
                                                    handleStartMfaSetup();
                                                } else {
                                                    handleUpdateSettings({ mfa_enabled: false });
                                                }
                                            }}>
                                                <div className={`toggle-switch ${!securitySettings.mfa_enabled ? 'disabled' : ''}`}></div>
                                            </div>
                                        </div>
                                        <div className="control-item">
                                            <div className="control-label">
                                                <span>IP Whitelisting</span>
                                                <small>Restrict access by IP</small>
                                            </div>
                                            <div className="toggle-switch-container" onClick={() => handleUpdateSettings({ ip_whitelist_enabled: !securitySettings.ip_whitelist_enabled })}>
                                                <div className={`toggle-switch ${!securitySettings.ip_whitelist_enabled ? 'disabled' : ''}`}></div>
                                            </div>
                                        </div>
                                        {securitySettings.ip_whitelist_enabled && (
                                            <div className="control-item-complex animate-slide-down">
                                                <div className="control-label">
                                                    <span>Allowed IP Addresses</span>
                                                    <small>Comma-separated (e.g., 192.168.1.1, 10.0.0.1)</small>
                                                </div>
                                                <div className="input-with-action">
                                                    <input
                                                        type="text"
                                                        className="premium-input-small"
                                                        placeholder="8.8.8.8, 1.1.1.1"
                                                        value={localIpWhitelist}
                                                        onChange={(e) => setLocalIpWhitelist(e.target.value)}
                                                    />
                                                    <button
                                                        className="save-action-btn"
                                                        disabled={isIpUpdating || localIpWhitelist === securitySettings.ip_whitelist}
                                                        onClick={async () => {
                                                            setIsIpUpdating(true);
                                                            await handleUpdateSettings({ ip_whitelist: localIpWhitelist });
                                                            setIsIpUpdating(false);
                                                        }}
                                                    >
                                                        {isIpUpdating ? 'Saving...' : 'Save'}
                                                    </button>
                                                </div>
                                            </div>
                                        )}
                                        <div className="control-item">
                                            <div className="control-label">
                                                <span>Session Timeout</span>
                                                <small>Auto-logout inactivity</small>
                                            </div>
                                            <select
                                                className="timeout-select"
                                                value={securitySettings.session_timeout}
                                                onChange={(e) => handleUpdateSettings({ session_timeout: e.target.value })}
                                            >
                                                <option>1 Hour</option>
                                                <option>8 Hours</option>
                                                <option>24 Hours</option>
                                            </select>
                                        </div>
                                    </div>

                                    <div className="security-card full-card scroll-card">
                                        <div className="card-header">
                                            <h3>Security Audit Logs</h3>
                                            <button className="download-csv-btn" onClick={handleExportLogs}>
                                                <Download size={16} />
                                                Export Logs
                                            </button>
                                        </div>
                                        <div className="table-wrapper">
                                            <table className="audit-table">
                                                <thead>
                                                    <tr>
                                                        <th>Event</th>
                                                        <th>User</th>
                                                        <th>IP Address</th>
                                                        <th>Timestamp</th>
                                                        <th>Status</th>
                                                    </tr>
                                                </thead>
                                                <tbody>
                                                    {auditLogs.length === 0 ? (
                                                        <tr>
                                                            <td colSpan="5" style={{ textAlign: 'center', padding: '40px', color: '#666' }}>
                                                                No security events recorded yet.
                                                            </td>
                                                        </tr>
                                                    ) : (
                                                        auditLogs.map(log => (
                                                            <tr key={log.id} className="animate-fade-in">
                                                                <td>
                                                                    <div className="event-cell">
                                                                        {log.event.includes('Login') ? <Shield size={14} /> :
                                                                            log.event.includes('Key') ? <Key size={14} /> : <Settings size={14} />}
                                                                        {log.event}
                                                                    </div>
                                                                </td>
                                                                <td>{log.user}</td>
                                                                <td>{log.ip}</td>
                                                                <td>{formatTimestamp(log.timestamp)}</td>
                                                                <td><span className="badge-success">{log.status}</span></td>
                                                            </tr>
                                                        ))
                                                    )}
                                                </tbody>
                                            </table>
                                        </div>
                                    </div>
                                </div>
                            )
                        )}
                    </div>
                )}

                {activeTab === 'notifications' && (
                    <div className="settings-content-grid notifications-view animate-fade-in">
                        <div className="security-card full-card notification-center-hero">
                            <div className="hero-content">
                                <div className="hero-icon-stack">
                                    <Mail className="floating-icon mail" />
                                    <TeamsLogo size={32} className="floating-icon teams" />
                                    <Slack className="floating-icon slack" />
                                </div>
                                <h2>Notification Center</h2>
                                <p>Configure how you want to receive root cause analysis reports and critical system alerts.</p>
                            </div>
                        </div>

                        <div className="security-card main-card">
                            <h3>Add Integration</h3>
                            <div className="integration-grid-notifications">
                                <div className="integration-option" onClick={() => setShowChannelForm('email')}>
                                    <div className="option-icon email"><Mail /></div>
                                    <span>Outlook Email</span>
                                </div>
                                <div className="integration-option" onClick={() => setShowChannelForm('teams')}>
                                    <div className="option-icon teams"><TeamsLogo /></div>
                                    <span>MS Teams</span>
                                </div>
                                <div className="integration-option" onClick={() => setShowChannelForm('slack')}>
                                    <div className="option-icon slack"><Slack /></div>
                                    <span>Slack</span>
                                </div>
                            </div>

                            {showChannelForm && (
                                <div className="channel-config-form animate-slide-up">
                                    <div className="form-header">
                                        <h4>Configure {showChannelForm.toUpperCase()}</h4>
                                        <button className="close-btn" onClick={() => setShowChannelForm(null)}><X size={16} /></button>
                                    </div>
                                    <form onSubmit={handleSaveChannel}>
                                        {showChannelForm === 'email' ? (
                                            <div className="form-grid-premium">
                                                <div className="form-group">
                                                    <label>SMTP Host</label>
                                                    <div className="input-with-icon">
                                                        <Globe size={18} className="input-icon" />
                                                        <input
                                                            type="text"
                                                            placeholder="smtp.office365.com"
                                                            value={formData.smtp_host || ''}
                                                            onChange={e => setFormData({ ...formData, smtp_host: e.target.value })}
                                                            required
                                                        />
                                                    </div>
                                                </div>
                                                <div className="form-group">
                                                    <label>SMTP Port</label>
                                                    <div className="input-with-icon">
                                                        <Activity size={18} className="input-icon" />
                                                        <input
                                                            type="text"
                                                            placeholder="587"
                                                            value={formData.smtp_port || ''}
                                                            onChange={e => setFormData({ ...formData, smtp_port: e.target.value })}
                                                            required
                                                        />
                                                    </div>
                                                </div>
                                                <div className="form-group">
                                                    <label>Username</label>
                                                    <div className="input-with-icon">
                                                        <User size={18} className="input-icon" />
                                                        <input
                                                            type="email"
                                                            placeholder="user@outlook.com"
                                                            value={formData.smtp_user || ''}
                                                            onChange={e => setFormData({ ...formData, smtp_user: e.target.value })}
                                                            required
                                                        />
                                                    </div>
                                                </div>
                                                <div className="form-group">
                                                    <label>Password</label>
                                                    <div className="input-with-icon">
                                                        <Lock size={18} className="input-icon" />
                                                        <input
                                                            type="password"
                                                            placeholder="••••••••"
                                                            value={formData.smtp_pass || ''}
                                                            onChange={e => setFormData({ ...formData, smtp_pass: e.target.value })}
                                                            required
                                                        />
                                                    </div>
                                                </div>
                                                <div className="form-group full-width">
                                                    <label>Recipient Email</label>
                                                    <div className="input-with-icon">
                                                        <Mail size={18} className="input-icon" />
                                                        <input
                                                            type="email"
                                                            placeholder="alerts@company.com"
                                                            value={formData.to_email || ''}
                                                            onChange={e => setFormData({ ...formData, to_email: e.target.value })}
                                                            required
                                                        />
                                                    </div>
                                                </div>
                                            </div>
                                        ) : (
                                            <div className="form-group full-width">
                                                <label>Webhook URL</label>
                                                <div className="input-with-icon">
                                                    <Globe size={18} className="input-icon" />
                                                    <input
                                                        type="url"
                                                        placeholder="https://hooks..."
                                                        value={formData.webhook_url || ''}
                                                        onChange={e => setFormData({ ...formData, webhook_url: e.target.value })}
                                                        required
                                                    />
                                                </div>
                                                <small className="form-hint">Enter the incoming webhook URL provided by {showChannelForm === 'teams' ? 'MS Teams' : 'Slack'}.</small>
                                            </div>
                                        )}
                                        <div className="form-actions-premium">
                                            <button type="button" className="btn-secondary-premium" onClick={handleTestChannel}>Test Connection</button>
                                            <button type="submit" className="btn-primary-premium">Save Integration</button>
                                        </div>
                                    </form>
                                </div>
                            )}
                        </div>

                        <div className="security-card sidebar-card">
                            <h3>Active Channels</h3>
                            <div className="channel-list">
                                {notificationChannels.length === 0 ? (
                                    <div className="empty-channels">
                                        <p>No channels configured.</p>
                                        <small>Add an integration to start receiving alerts.</small>
                                    </div>
                                ) : (
                                    notificationChannels.map(ch => (
                                        <div key={ch.id} className="channel-item-premium">
                                            <div className="channel-info">
                                                <div className={`channel-icon-bg ${ch.type}`}>
                                                    {ch.type === 'email' ? <Mail size={16} /> :
                                                        ch.type === 'teams' ? <TeamsLogo size={16} /> : <Slack size={16} />}
                                                </div>
                                                <div className="channel-details">
                                                    <span className="channel-name">{ch.name || ch.type.toUpperCase()}</span>
                                                    <span className="channel-meta">{ch.type === 'email' ? ch.config.to_email : 'Webhook Integration'}</span>
                                                </div>
                                            </div>
                                            <div className="channel-actions">
                                                <div className="toggle-switch-container" onClick={() => handleToggleChannel(ch.id, !ch.active)}>
                                                    <div className={`toggle-switch ${!ch.active ? 'disabled' : ''}`}></div>
                                                </div>
                                                <button className="icon-btn delete" onClick={() => handleDeleteChannel(ch.id)}>
                                                    <Trash2 size={14} />
                                                </button>
                                            </div>
                                        </div>
                                    ))
                                )}
                            </div>
                        </div>
                    </div>
                )}
            </main>
        </div>
    );
};
export default SystemSettings;
