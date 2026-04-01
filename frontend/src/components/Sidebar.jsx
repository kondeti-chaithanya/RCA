import React from 'react';
import {
    Layout,
    AlertCircle,
    FileText,
    Settings,
    Bell,
    LogOut,
    Shield
} from 'lucide-react';

const Sidebar = ({ user, activeView, settingsTab, onViewChange, onLogout }) => {
    const isAdmin = user?.role === 'admin';

    return (
        <aside className="dashboard-sidebar">
            <div className="sidebar-logo">
                <div className="logo-hex">R</div>
                <span className="brand-name">ROOT CAUSE ANALYZER</span>
            </div>

            <nav className="sidebar-nav">
                <button
                    className={`nav-item ${activeView === 'dashboard' ? 'active' : ''}`}
                    onClick={() => onViewChange('dashboard')}
                >
                    <Layout size={20} />
                    <span>Dashboards</span>
                </button>
                <button
                    className={`nav-item ${activeView === 'incidents' ? 'active' : ''}`}
                    onClick={() => onViewChange('incidents')}
                >
                    <AlertCircle size={20} />
                    <span>Incidents Panel</span>
                </button>
                <button
                    className={`nav-item ${activeView === 'reports' ? 'active' : ''}`}
                    onClick={() => onViewChange('reports')}
                >
                    <FileText size={20} />
                    <span>Reports Panel</span>
                </button>
                {isAdmin && (
                    <button
                        className={`nav-item ${activeView === 'admin' ? 'active' : ''}`}
                        onClick={() => onViewChange('admin')}
                    >
                        <Shield size={20} />
                        <span>Organization Pool</span>
                    </button>
                )}
            </nav>

            <div className="sidebar-footer">
                <div className="user-pill clickable" onClick={() => onViewChange('settings', 'integrations')} title="Account Settings">
                    <div className="user-avatar">
                        {user?.firstName?.[0] || 'U'}
                    </div>
                    <div className="user-meta">
                        <span className="name">{user?.firstName} {user?.lastName}</span>
                        <span className="role">{user?.role?.toUpperCase()}</span>
                    </div>
                </div>
                <button className="sidebar-logout" onClick={onLogout} title="Log out">
                    <LogOut size={18} />
                </button>
            </div>
        </aside>
    );
};

export default Sidebar;
