import React, { useState } from 'react';
import Header from './components/Header';
import GeometricGraphic from './components/GeometricGraphic';
import SignupForm from './components/SignupForm';
import LoginForm from './components/LoginForm';
import LoginHero from './components/LoginHero';
import Dashboard from './components/Dashboard';
import SystemSettings from './components/SystemSettings';
import Sidebar from './components/Sidebar';
import IncidentManager from './components/IncidentManager';
import ReportsManager from './components/ReportsManager';
import AdminDashboard from './components/AdminDashboard';
import ChangePassword from './components/ChangePassword';
import './App.css';

import { BACKEND_URL } from './constants';

function App() {
  const [view, setView] = useState(() => localStorage.getItem('rca_view') || 'signup');
  const [settingsTab, setSettingsTab] = useState('integrations');
  const [selectedRcaId, setSelectedRcaId] = useState(null);
  const [user, setUser] = useState(() => {
    const savedUser = localStorage.getItem('rca_user');
    if (!savedUser) return null;
    const parsed = JSON.parse(savedUser);
    // Safety check for legacy sessions or malformed data
    if (!parsed.access_token && !parsed.is_temporary_password) {
      localStorage.removeItem('rca_user');
      return null;
    }
    return parsed;
  });
  const [isAuthenticated, setIsAuthenticated] = useState(() => !!localStorage.getItem('rca_user'));

  // Persist view changes
  React.useEffect(() => {
    localStorage.setItem('rca_view', view);
  }, [view]);

  const showLogin = () => setView('login');
  const showSignup = () => setView('signup');

  const handleSettingsClick = (tab = 'integrations', data = null) => {
    if (tab === 'incidents') {
      setView('incidents');
    } else if (tab === 'reports') {
      setSelectedRcaId(data);
      setView('reports');
    } else {
      setSettingsTab(tab);
      setView('settings');
    }
  };

  const handleSocialAuth = async (googleData) => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/auth/google`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(googleData)
      });
      const data = await response.json();
      if (data.error) {
        alert(data.message || data.error);
        return { error: true };
      }
      const completeUser = { ...data.user, access_token: data.access_token };
      setUser(completeUser);
      setIsAuthenticated(true);
      localStorage.setItem('rca_user', JSON.stringify(completeUser));
      setView('dashboard');
      return { success: true };
    } catch (error) {
      console.error("Social Auth failed:", error);
      alert("System connection error.");
      return { error: true };
    }
  };

  const handleSignup = async (userData) => {
    if (userData.isGoogleLogin) {
      return await handleSocialAuth(userData);
    }
    try {
      const response = await fetch(`${BACKEND_URL}/api/auth/signup`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(userData)
      });
      const data = await response.json();
      if (data.error) {
        alert(data.message || data.error);
        return;
      }
      // Signup returns {message, access_token, user}
      const completeUser = { ...data.user, access_token: data.access_token };
      setUser(completeUser);
      setIsAuthenticated(true);
      localStorage.setItem('rca_user', JSON.stringify(completeUser));
      setView('dashboard');
    } catch (error) {
      console.error("Signup failed:", error);
      alert("System connection error.");
    }
  };

  const handleLogin = async (loginData) => {
    if (loginData.isGoogleLogin) {
      return await handleSocialAuth(loginData);
    }
    try {
      const response = await fetch(`${BACKEND_URL}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(loginData)
      });
      const data = await response.json();
      if (data.error) {
        alert(data.message || data.error);
        return { error: true };
      }

      const completeUser = { ...data.user, access_token: data.access_token };
      setUser(completeUser);
      setIsAuthenticated(true);
      localStorage.setItem('rca_user', JSON.stringify(completeUser));

      // FORCED PASSWORD RESET logic
      if (completeUser.is_temporary_password) {
        setView('change-password');
      } else {
        setView('dashboard');
      }
      return { success: true };
    } catch (error) {
      console.error("Login failed:", error);
      alert("System connection error.");
      return { error: true };
    }
  };

  const handleLogout = () => {
    setUser(null);
    setIsAuthenticated(false);
    localStorage.removeItem('rca_user');
    localStorage.setItem('rca_view', 'login');
    setView('login');
  };

  const handlePasswordSuccess = (updatedUser) => {
    setUser(updatedUser);
    setView('dashboard');
  };

  // RBAC & INTERCEPTOR: If user is logged in but hasn't changed temp password, force it.
  if (isAuthenticated && user?.is_temporary_password && view !== 'change-password') {
    setView('change-password');
  }

  return (
    <div className={`app-container ${view}-view`}>
      {!isAuthenticated && (
        <Header
          onActionClick={view === 'signup' ? showLogin : showSignup}
          view={view}
          user={user}
          isAuthenticated={isAuthenticated}
          onLogout={handleLogout}
        />
      )}
      <main className={`main-content ${isAuthenticated ? 'full-screen' : ''}`}>
        {isAuthenticated ? (
          view === 'change-password' ? (
            <ChangePassword
              user={user}
              onSuccess={handlePasswordSuccess}
              onLogout={handleLogout}
            />
          ) : view === 'settings' ? (
            <SystemSettings
              user={user}
              initialTab={settingsTab}
              onBack={() => setView('dashboard')}
              onLogout={handleLogout}
              isEmbedded={false}
            />
          ) : (
            <div className="dashboard-layout">
              <Sidebar
                user={user}
                activeView={view}
                settingsTab={settingsTab}
                onViewChange={(newView, tab) => {
                  if (tab) setSettingsTab(tab);
                  if (newView !== 'reports') setSelectedRcaId(null);
                  setView(newView);
                }}
                onLogout={handleLogout}
              />
              <div className="dashboard-main-container">
                {view === 'incidents' ? (
                  <IncidentManager
                    user={user}
                    onLogout={handleLogout}
                    onViewChange={setView}
                  />
                ) : view === 'reports' ? (
                  <ReportsManager user={user} initialIncidentId={selectedRcaId} />
                ) : view === 'admin' ? (
                  <AdminDashboard user={user} onLogout={handleLogout} />
                ) : (
                  <Dashboard
                    user={user}
                    onSettingsClick={handleSettingsClick}
                    onLogout={handleLogout}
                    isEmbedded={true}
                  />
                )}
              </div>
            </div>
          )
        ) : view === 'signup' ? (
          <>
            <section className="hero-section">
              <div className="hero-text">
                <h1>ROOT CAUSE ANALYZER</h1>
                <p>Enterprise AIOps Platform</p>
              </div>
              <GeometricGraphic />
            </section>
            <section className="form-section">
              <SignupForm onLoginClick={showLogin} onSignup={handleSignup} />
            </section>
          </>
        ) : (
          <>
            <section className="form-section">
              <LoginForm onSignupClick={showSignup} onLogin={handleLogin} />
            </section>
            <LoginHero />
          </>
        )}
      </main>
    </div>
  );
}

export default App;
