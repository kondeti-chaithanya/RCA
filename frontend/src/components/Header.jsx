import React from 'react';
import { Search, ChevronDown } from 'lucide-react';
import './Header.css';

import { LogOut, User } from 'lucide-react';

const Header = ({ onActionClick, view, user, isAuthenticated, onLogout }) => {
  return (
    <header className="main-header">
      <div className="header-left">
        <div className="logo-placeholder"></div>
        <span className="brand-name"></span>
      </div>
      <div className="header-right">
        {isAuthenticated ? (
          <div className="user-nav">
            <div className="user-info">
              <User size={18} />
              <span className="user-name">{user?.firstName}</span>
              <span className={`role-text ${user?.role}`}>{user?.role?.toUpperCase()}</span>
            </div>
            <button className="logout-btn" onClick={onLogout} title="Log out">
              <LogOut size={18} />
              <span>Logout</span>
            </button>
          </div>
        ) : (
          <button className="login-btn" onClick={onActionClick}>
            {view === 'signup' ? 'Log in' : 'Sign up'}
          </button>
        )}
      </div>
    </header>
  );
};

export default Header;
