import React from 'react';
import './GeometricGraphic.css';

const GeometricGraphic = () => {
    return (
        <div className="graphic-container">
            <svg width="400" height="400" viewBox="0 0 400 400" fill="none" xmlns="http://www.w3.org/2000/svg">
                {/* Main large triangle */}
                <path d="M50 300L200 50L350 300H50Z" stroke="white" strokeWidth="2" />

                {/* Internal lines */}
                <line x1="80" y1="230" x2="250" y2="340" stroke="white" strokeWidth="2" />
                <line x1="120" y1="350" x2="220" y2="150" stroke="white" strokeWidth="2" />
                <line x1="50" y1="300" x2="250" y2="340" stroke="white" strokeWidth="2" />

                {/* Abstract shapes from Figma */}
                <path d="M100 200L50 330L150 370L100 200Z" stroke="white" strokeWidth="2" />
                <path d="M220 150L250 340L350 350L220 150Z" stroke="white" strokeWidth="2" />

                {/* Floating Circle at Top Left */}
                <circle cx="150" cy="80" r="15" stroke="white" strokeWidth="2" />

                {/* Floating Circle at Bottom Right */}
                <circle cx="340" cy="380" r="18" stroke="white" strokeWidth="2" />

                {/* Small squares at bottom left */}
                <rect x="40" y="380" width="12" height="12" fill="white" />
                <rect x="62" y="380" width="12" height="12" fill="white" />
                <rect x="84" y="380" width="12" height="12" fill="white" />
                <rect x="106" y="380" width="12" height="12" fill="white" />

                {/* Dots cluster */}
                {[0, 1, 2].map(i => (
                    <circle key={`dot-h-${i}`} cx={250 + i * 20} cy={310} r="1.5" fill="white" />
                ))}
                {[0, 1, 2].map(i => (
                    <circle key={`dot-v-${i}`} cx={250} cy={250 + i * 20} r="1.5" fill="white" />
                ))}
            </svg>
        </div>
    );
};

export default GeometricGraphic;
