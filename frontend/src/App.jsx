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
import './App.css';


const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';

function App() {
  const [view, setView] = useState(() => localStorage.getItem('rca_view') || 'signup');
  const [settingsTab, setSettingsTab] = useState('integrations');
  const [selectedRcaId, setSelectedRcaId] = useState(null);
  const [user, setUser] = useState(() => {
    const savedUser = localStorage.getItem('rca_user');
    return savedUser ? JSON.parse(savedUser) : null;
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
      const response = await fetch('http://localhost:8000/auth/google', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(googleData)
      });
      const data = await response.json();
      if (data.error) {
        alert(data.message || data.error);
        return { error: true };
      }
      setUser(data);
      setIsAuthenticated(true);
      localStorage.setItem('rca_user', JSON.stringify(data));
      setView('dashboard');
      return { success: true };
    } catch (error) {
      console.error("Social Auth failed:", error);
      alert("System connection error. Please try again later.");
      return { error: true };
    }
  };

  const handleSignup = async (userData) => {
    if (userData.isGoogleLogin) {
      return await handleSocialAuth(userData);
    }
    try {
      const response = await fetch('http://localhost:8000/signup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(userData)
      });
      const data = await response.json();
      if (data.error) {
        alert(data.message || data.error);
        return;
      }
      setUser(data);
      setIsAuthenticated(true);
      localStorage.setItem('rca_user', JSON.stringify(data));
      setView('dashboard');
    } catch (error) {
      console.error("Signup failed:", error);
      alert("System connection error. Please try again later.");
    }
  };

  const handleLogin = async (loginData) => {
    if (loginData.isGoogleLogin) {
      return await handleSocialAuth(loginData);
    }
    try {
      const response = await fetch('http://localhost:8000/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(loginData)
      });
      const data = await response.json();
      if (data.status === 'mfa_required') {
        return data;
      }
      if (data.error) {
        alert(data.message || data.error);
        return { error: true };
      }
      setUser(data);
      setIsAuthenticated(true);
      localStorage.setItem('rca_user', JSON.stringify(data));
      setView('dashboard');
      return { success: true };
    } catch (error) {
      console.error("Login failed:", error);
      alert("System connection error. Please try again later.");
      return { error: true };
    }
  };

  const handleMfaLogin = async (mfaData) => {
    try {
      const response = await fetch('http://localhost:8000/login/mfa', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(mfaData)
      });
      const data = await response.json();
      if (data.error) {
        alert(data.message || data.error);
        return { error: true };
      }
      setUser(data);
      setIsAuthenticated(true);
      localStorage.setItem('rca_user', JSON.stringify(data));
      setView('dashboard');
      return { success: true };
    } catch (error) {
      console.error("MFA Login failed:", error);
      alert("System connection error. Please try again later.");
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
          view === 'settings' ? (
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
                <p>Turn Alerts into Answers with AI Root Cause Analysis</p>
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
              <LoginForm
                onSignupClick={showSignup}
                onLogin={handleLogin}
                onMfaLogin={handleMfaLogin}
              />
            </section>
            <LoginHero />
          </>
        )}
      </main>
    </div>
  );
}

export default App;
