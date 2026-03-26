import React from 'react';
import GeometricGraphic from './GeometricGraphic';
import './LoginHero.css';

const LoginHero = () => {
    return (
        <section className="hero-section login-hero-section">
            <div className="hero-text">
                <h1>ROOT CAUSE ANALYZER</h1>
                <p>
                    Turn Alerts into Answers with AI Root Cause Analysis
                </p>
            </div>
            <GeometricGraphic />
        </section>
    );
};

export default LoginHero;
