import React, { useState, useEffect, useRef } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { auth, googleProvider } from '../firebase';
import { signInWithPopup } from 'firebase/auth';

const NeuralCanvas = () => {
    const ref = useRef(null);
    useEffect(() => {
        const canvas = ref.current;
        const ctx = canvas.getContext('2d');
        let W = canvas.width = window.innerWidth;
        let H = canvas.height = window.innerHeight;
        const onResize = () => { W = canvas.width = window.innerWidth; H = canvas.height = window.innerHeight; };
        window.addEventListener('resize', onResize);
        const NODE_COUNT = 55;
        const nodes = Array.from({ length: NODE_COUNT }, () => ({
            x: Math.random() * W, y: Math.random() * H,
            vx: (Math.random() - 0.5) * 0.35, vy: (Math.random() - 0.5) * 0.35,
            r: Math.random() * 2 + 1,
        }));
        let raf;
        const draw = () => {
            ctx.clearRect(0, 0, W, H);
            for (let i = 0; i < nodes.length; i++) {
                for (let j = i + 1; j < nodes.length; j++) {
                    const dx = nodes[i].x - nodes[j].x;
                    const dy = nodes[i].y - nodes[j].y;
                    const d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 140) {
                        ctx.beginPath();
                        ctx.moveTo(nodes[i].x, nodes[i].y);
                        ctx.lineTo(nodes[j].x, nodes[j].y);
                        ctx.strokeStyle = `rgba(99,102,241,${0.18 * (1 - d / 140)})`;
                        ctx.lineWidth = 0.8;
                        ctx.stroke();
                    }
                }
            }
            nodes.forEach(n => {
                ctx.beginPath();
                ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
                ctx.fillStyle = 'rgba(139,92,246,0.55)';
                ctx.fill();
                n.x += n.vx; n.y += n.vy;
                if (n.x < 0 || n.x > W) n.vx *= -1;
                if (n.y < 0 || n.y > H) n.vy *= -1;
            });
            raf = requestAnimationFrame(draw);
        };
        draw();
        return () => { cancelAnimationFrame(raf); window.removeEventListener('resize', onResize); };
    }, []);
    return React.createElement('canvas', { ref, style: { position: 'absolute', inset: 0, width: '100%', height: '100%' } });
};

const LoginForm = ({ onSignupClick, onLogin }) => {
    const [showPassword, setShowPassword] = useState(false);
    const [formData, setFormData] = useState({ email: '', password: '' });
    const [isMfaRequired, setIsMfaRequired] = useState(false);
    const [mfaCode, setMfaCode] = useState('');
    const [mfaEmail, setMfaEmail] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const [mounted, setMounted] = useState(false);

    useEffect(() => { setTimeout(() => setMounted(true), 80); }, []);

    const handleChange = (e) => setFormData(prev => ({ ...prev, [e.target.name]: e.target.value }));

    const handleSubmit = async (e) => {
        e.preventDefault();
        setIsLoading(true);
        const result = await onLogin(formData);
        setIsLoading(false);
        if (result?.status === 'mfa_required') { setIsMfaRequired(true); setMfaEmail(result.email); }
    };

    const handleMfaSubmit = async (e) => {
        e.preventDefault();
        setIsLoading(true);
        await onLogin({ email: mfaEmail, code: mfaCode });
        setIsLoading(false);
    };

    const handleGoogleSignIn = async () => {
        setIsLoading(true);
        try {
            const result = await signInWithPopup(auth, googleProvider);
            const user = result.user;
            await onLogin({
                email: user.email,
                firstName: user.displayName?.split(' ')[0] || 'User',
                lastName: user.displayName?.split(' ').slice(1).join(' ') || '',
                idToken: await user.getIdToken(),
                isGoogleLogin: true,
            });
        } catch (err) { alert('Google Sign-In failed: ' + err.message); }
        finally { setIsLoading(false); }
    };

    const S = {
        root: { position: 'fixed', inset: 0, display: 'flex', alignItems: 'stretch', fontFamily: "'Sora', 'Helvetica Neue', sans-serif", overflow: 'hidden' },
        bgGradient: { position: 'absolute', inset: 0, background: 'linear-gradient(135deg, #060818 0%, #0d1030 40%, #0a0f28 70%, #070c1f 100%)', zIndex: 0 },
        orb1: { position: 'absolute', width: 500, height: 500, top: '-10%', left: '20%', background: 'rgba(99,102,241,0.12)', borderRadius: '50%', filter: 'blur(80px)', zIndex: 0, pointerEvents: 'none' },
        orb2: { position: 'absolute', width: 400, height: 400, bottom: '-5%', right: '5%', background: 'rgba(139,92,246,0.1)', borderRadius: '50%', filter: 'blur(80px)', zIndex: 0, pointerEvents: 'none' },
        brandPanel: { flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', padding: '60px 64px', position: 'relative', zIndex: 1, opacity: mounted ? 1 : 0, transform: mounted ? 'none' : 'translateX(-24px)', transition: 'all 0.7s cubic-bezier(.4,0,.2,1)' },
        logoMark: { width: 44, height: 44, borderRadius: 12, background: 'linear-gradient(135deg, #6366f1, #8b5cf6)', display: 'flex', alignItems: 'center', justifyContent: 'center', marginBottom: 48, boxShadow: '0 8px 32px rgba(99,102,241,0.35)' },
        brandTag: { fontSize: 11, fontWeight: 600, letterSpacing: '0.14em', color: '#6366f1', marginBottom: 16, background: 'rgba(99,102,241,0.1)', border: '1px solid rgba(99,102,241,0.2)', display: 'inline-block', padding: '4px 12px', borderRadius: 99 },
        brandTitle: { fontSize: 52, fontWeight: 800, lineHeight: 1.1, color: '#f1f5f9', margin: '0 0 20px', letterSpacing: '-1.5px' },
        brandAccent: { background: 'linear-gradient(90deg, #6366f1, #a78bfa)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' },
        brandDesc: { fontSize: 16, color: '#64748b', lineHeight: 1.7, margin: '0 0 48px', fontWeight: 400 },
        statRow: { display: 'flex', gap: 32 },
        stat: { display: 'flex', flexDirection: 'column', gap: 4 },
        statVal: { fontSize: 22, fontWeight: 700, color: '#e2e8f0', letterSpacing: '-0.5px' },
        statLabel: { fontSize: 11, color: '#475569', fontWeight: 500 },
        floatCard: { position: 'absolute', bottom: 48, left: 64, background: 'rgba(15,20,40,0.85)', backdropFilter: 'blur(16px)', border: '1px solid rgba(99,102,241,0.2)', borderRadius: 16, padding: '14px 18px', display: 'flex', alignItems: 'center', gap: 12, boxShadow: '0 8px 40px rgba(0,0,0,0.4)', maxWidth: 340, animation: 'floatAnim 4s ease-in-out infinite' },
        floatCardDot: { width: 8, height: 8, borderRadius: '50%', background: '#4ade80', flexShrink: 0, boxShadow: '0 0 8px #4ade80' },
        floatCardTitle: { fontSize: 12, fontWeight: 600, color: '#e2e8f0', marginBottom: 3 },
        floatCardSub: { fontSize: 11, color: '#64748b' },
        formPanel: { width: 460, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '40px 40px 40px 20px', position: 'relative', zIndex: 1, flexShrink: 0, opacity: mounted ? 1 : 0, transform: mounted ? 'none' : 'translateY(24px)', transition: 'all 0.7s cubic-bezier(.4,0,.2,1) 0.1s' },
        card: { width: '100%', background: 'rgba(13,17,35,0.85)', backdropFilter: 'blur(24px)', border: '1px solid rgba(255,255,255,0.07)', borderRadius: 24, padding: '36px 32px', boxShadow: '0 24px 80px rgba(0,0,0,0.5)' },
        cardTitle: { fontSize: 24, fontWeight: 700, color: '#f1f5f9', margin: '0 0 6px', letterSpacing: '-0.5px' },
        cardSub: { fontSize: 13, color: '#475569', margin: '0 0 24px' },
        googleBtn: { width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10, padding: '12px', borderRadius: 12, background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)', color: '#cbd5e1', fontSize: 14, fontWeight: 500, cursor: 'pointer', marginBottom: 20, fontFamily: "'Sora', sans-serif" },
        divider: { display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 },
        dividerLine: { flex: 1, height: 1, background: 'rgba(255,255,255,0.06)' },
        dividerText: { fontSize: 12, color: '#334155', fontWeight: 500 },
        form: { display: 'flex', flexDirection: 'column', gap: 16 },
        fieldGroup: { display: 'flex', flexDirection: 'column', gap: 7 },
        label: { fontSize: 12, fontWeight: 500, color: '#64748b', letterSpacing: '0.02em' },
        input: { width: '100%', padding: '11px 14px', background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, fontSize: 14, color: '#e2e8f0', outline: 'none', boxSizing: 'border-box', fontFamily: "'Sora', sans-serif" },
        eyeBtn: { position: 'absolute', right: 12, top: '50%', transform: 'translateY(-50%)', background: 'none', border: 'none', color: '#475569', cursor: 'pointer', display: 'flex', padding: 4 },
        forgotLink: { fontSize: 12, color: '#6366f1', textDecoration: 'none', fontWeight: 500 },
        submitBtn: { width: '100%', padding: '13px', background: 'linear-gradient(135deg, #6366f1, #8b5cf6)', border: 'none', borderRadius: 12, color: '#fff', fontSize: 14, fontWeight: 600, cursor: 'pointer', marginTop: 4, boxShadow: '0 4px 20px rgba(99,102,241,0.4)', fontFamily: "'Sora', sans-serif" },
        btnDisabled: { opacity: 0.6, cursor: 'not-allowed' },
        textBtn: { background: 'none', border: 'none', color: '#6366f1', fontSize: 13, fontWeight: 600, cursor: 'pointer', textAlign: 'center', textDecoration: 'underline', fontFamily: "'Sora', sans-serif" },
        signupPrompt: { textAlign: 'center', fontSize: 13, color: '#475569', margin: '4px 0 0' },
        signupLink: { color: '#818cf8', fontWeight: 600, textDecoration: 'none' },
    };

    return (
        <div style={S.root}>
            <style>{`
                @import url('https://fonts.googleapis.com/css2?family=Sora:wght@400;500;600;700;800&display=swap');
                @keyframes floatAnim { 0%,100%{transform:translateY(0)} 50%{transform:translateY(-10px)} }
                @keyframes spin { to{transform:rotate(360deg)} }
            `}</style>
            <div style={S.bgGradient} />
            <NeuralCanvas />
            <div style={S.orb1} />
            <div style={S.orb2} />

            {/* Left brand panel */}
            <div style={S.brandPanel}>
                <div style={S.logoMark}>
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
                        <path d="M12 2L2 7l10 5 10-5-10-5z" stroke="#fff" strokeWidth="1.5" strokeLinejoin="round"/>
                        <path d="M2 17l10 5 10-5" stroke="#fff" strokeWidth="1.5" strokeLinejoin="round"/>
                        <path d="M2 12l10 5 10-5" stroke="#fff" strokeWidth="1.5" strokeLinejoin="round"/>
                    </svg>
                </div>
                <div style={{ maxWidth: 480 }}>
                    <div style={S.brandTag}>AI-POWERED AIOPS</div>
                    <h1 style={S.brandTitle}>Root Cause<br /><span style={S.brandAccent}>Analyzer</span></h1>
                    <p style={S.brandDesc}>Pinpoint system failures in seconds.<br />From alert to answer — fully automated.</p>
                    <div style={S.statRow}>
                        {[['< 60s','Mean Time to Diagnose'],['8','Specialized AI Agents'],['99.9%','Uptime Monitored']].map(([val, label]) => (
                            <div key={label} style={S.stat}>
                                <span style={S.statVal}>{val}</span>
                                <span style={S.statLabel}>{label}</span>
                            </div>
                        ))}
                    </div>
                </div>
                <div style={S.floatCard}>
                    <div style={S.floatCardDot} />
                    <div>
                        <div style={S.floatCardTitle}>High Memory Usage · payment-service</div>
                        <div style={S.floatCardSub}>Root cause identified · AI Confidence 94%</div>
                    </div>
                </div>
            </div>

            {/* Right form panel */}
            <div style={S.formPanel}>
                <div style={S.card}>
                    <h2 style={S.cardTitle}>{isMfaRequired ? 'Two-Factor Auth' : 'Welcome back'}</h2>
                    <p style={S.cardSub}>{isMfaRequired ? 'Enter the code from your authenticator' : 'Sign in to your workspace'}</p>

                    {!isMfaRequired && (
                        <>
                            <button style={S.googleBtn} onClick={handleGoogleSignIn} disabled={isLoading}>
                                <svg width="18" height="18" viewBox="0 0 24 24"><path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4"/><path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/><path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05"/><path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/></svg>
                                {isLoading ? 'Connecting…' : 'Continue with Google'}
                            </button>
                            <div style={S.divider}>
                                <div style={S.dividerLine} /><span style={S.dividerText}>or</span><div style={S.dividerLine} />
                            </div>
                        </>
                    )}

                    {isMfaRequired ? (
                        <form onSubmit={handleMfaSubmit} style={S.form}>
                            <p style={{ color: '#94a3b8', fontSize: 13, textAlign: 'center', lineHeight: 1.6 }}>Enter the 6-digit code from your authenticator app.</p>
                            <input type="text" placeholder="000 000" value={mfaCode} onChange={e => setMfaCode(e.target.value.replace(/\D/g, ''))} maxLength="6" autoFocus style={{ ...S.input, fontSize: 28, letterSpacing: 16, textAlign: 'center', fontFamily: 'monospace' }} />
                            <button type="submit" style={{ ...S.submitBtn, ...(isLoading || mfaCode.length !== 6 ? S.btnDisabled : {}) }} disabled={isLoading || mfaCode.length !== 6}>{isLoading ? 'Verifying…' : 'Verify & Sign in'}</button>
                            <button type="button" style={S.textBtn} onClick={() => setIsMfaRequired(false)}>← Back to Login</button>
                        </form>
                    ) : (
                        <form onSubmit={handleSubmit} style={S.form}>
                            <div style={S.fieldGroup}>
                                <label style={S.label}>Email address</label>
                                <input type="email" name="email" value={formData.email} onChange={handleChange} required style={S.input} placeholder="you@company.com" autoComplete="email" />
                            </div>
                            <div style={S.fieldGroup}>
                                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                    <label style={S.label}>Password</label>
                                    <a href="#" style={S.forgotLink}>Forgot password?</a>
                                </div>
                                <div style={{ position: 'relative' }}>
                                    <input type={showPassword ? 'text' : 'password'} name="password" value={formData.password} onChange={handleChange} required style={{ ...S.input, paddingRight: 44 }} placeholder="••••••••" autoComplete="current-password" />
                                    <button type="button" onClick={() => setShowPassword(!showPassword)} style={S.eyeBtn}>{showPassword ? <EyeOff size={16} /> : <Eye size={16} />}</button>
                                </div>
                            </div>
                            <button type="submit" style={{ ...S.submitBtn, ...(isLoading ? S.btnDisabled : {}) }} disabled={isLoading}>
                                {isLoading ? <span style={{ display: 'flex', alignItems: 'center', gap: 8, justifyContent: 'center' }}><span style={{ display: 'inline-block', width: 14, height: 14, border: '2px solid rgba(255,255,255,0.3)', borderTopColor: '#fff', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} /> Signing in…</span> : 'Sign in'}
                            </button>
                            <p style={S.signupPrompt}>Don't have an account? <a href="#" style={S.signupLink} onClick={e => { e.preventDefault(); onSignupClick(); }}>Create one free</a></p>
                        </form>
                    )}
                </div>
            </div>
        </div>
    );
};

export default LoginForm;