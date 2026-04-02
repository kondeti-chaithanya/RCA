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
        const nodes = Array.from({ length: 55 }, () => ({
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

const SignupForm = ({ onLoginClick, onSignup }) => {
    const [showPassword, setShowPassword] = useState(false);
    const [formData, setFormData] = useState({
        firstName: '', lastName: '', email: '', password: '',
        role: 'admin', agreeTerms: false
    });
    const [isLoading, setIsLoading] = useState(false);
    const [mounted, setMounted] = useState(false);

    useEffect(() => { setTimeout(() => setMounted(true), 80); }, []);

    const handleChange = (e) => {
        const { name, value, type, checked } = e.target;
        setFormData(prev => ({ ...prev, [name]: type === 'checkbox' ? checked : value }));
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setIsLoading(true);
        await onSignup(formData);
        setIsLoading(false);
    };

    const handleGoogleSignup = async () => {
        setIsLoading(true);
        try {
            const result = await signInWithPopup(auth, googleProvider);
            const user = result.user;
            await onSignup({
                email: user.email,
                firstName: user.displayName?.split(' ')[0] || 'User',
                lastName: user.displayName?.split(' ').slice(1).join(' ') || '',
                idToken: await user.getIdToken(),
                isGoogleLogin: true,
                role: 'admin',
            });
        } catch (err) { alert('Google Sign-Up failed: ' + err.message); }
        finally { setIsLoading(false); }
    };

    const S = {
        root: { position: 'fixed', inset: 0, display: 'flex', alignItems: 'stretch', fontFamily: "'Sora', 'Helvetica Neue', sans-serif", overflow: 'hidden' },
        bgGradient: { position: 'absolute', inset: 0, background: 'linear-gradient(135deg, #060818 0%, #0d1030 40%, #0a0f28 70%, #070c1f 100%)', zIndex: 0 },
        orb1: { position: 'absolute', width: 500, height: 500, top: '-10%', left: '20%', background: 'rgba(99,102,241,0.12)', borderRadius: '50%', filter: 'blur(80px)', zIndex: 0, pointerEvents: 'none' },
        orb2: { position: 'absolute', width: 400, height: 400, bottom: '-5%', right: '5%', background: 'rgba(139,92,246,0.1)', borderRadius: '50%', filter: 'blur(80px)', zIndex: 0, pointerEvents: 'none' },

        // Left brand panel
        brandPanel: { flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', padding: '60px 64px', position: 'relative', zIndex: 1, opacity: mounted ? 1 : 0, transform: mounted ? 'none' : 'translateX(-24px)', transition: 'all 0.7s cubic-bezier(.4,0,.2,1)' },
        logoMark: { width: 44, height: 44, borderRadius: 12, background: 'linear-gradient(135deg, #6366f1, #8b5cf6)', display: 'flex', alignItems: 'center', justifyContent: 'center', marginBottom: 48, boxShadow: '0 8px 32px rgba(99,102,241,0.35)' },
        brandTag: { fontSize: 11, fontWeight: 600, letterSpacing: '0.14em', color: '#6366f1', marginBottom: 16, background: 'rgba(99,102,241,0.1)', border: '1px solid rgba(99,102,241,0.2)', display: 'inline-block', padding: '4px 12px', borderRadius: 99 },
        brandTitle: { fontSize: 48, fontWeight: 800, lineHeight: 1.1, color: '#f1f5f9', margin: '0 0 20px', letterSpacing: '-1.5px' },
        brandAccent: { background: 'linear-gradient(90deg, #6366f1, #a78bfa)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' },
        brandDesc: { fontSize: 15, color: '#64748b', lineHeight: 1.7, margin: '0 0 40px' },

        featureList: { display: 'flex', flexDirection: 'column', gap: 14 },
        featureItem: { display: 'flex', alignItems: 'center', gap: 12 },
        featureDot: { width: 28, height: 28, borderRadius: 8, background: 'rgba(99,102,241,0.12)', border: '1px solid rgba(99,102,241,0.2)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0, fontSize: 14 },
        featureText: { fontSize: 13, color: '#64748b', fontWeight: 500 },

        floatCard: { position: 'absolute', bottom: 48, left: 64, background: 'rgba(15,20,40,0.85)', backdropFilter: 'blur(16px)', border: '1px solid rgba(99,102,241,0.2)', borderRadius: 16, padding: '14px 18px', display: 'flex', alignItems: 'center', gap: 12, boxShadow: '0 8px 40px rgba(0,0,0,0.4)', maxWidth: 340, animation: 'floatAnim 4s ease-in-out infinite' },
        floatCardDot: { width: 8, height: 8, borderRadius: '50%', background: '#4ade80', flexShrink: 0, boxShadow: '0 0 8px #4ade80' },
        floatCardTitle: { fontSize: 12, fontWeight: 600, color: '#e2e8f0', marginBottom: 3 },
        floatCardSub: { fontSize: 11, color: '#64748b' },

        // Right form panel
        formPanel: { width: 500, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '32px 40px 32px 20px', position: 'relative', zIndex: 1, flexShrink: 0, opacity: mounted ? 1 : 0, transform: mounted ? 'none' : 'translateY(24px)', transition: 'all 0.7s cubic-bezier(.4,0,.2,1) 0.1s' },
        card: { width: '100%', background: 'rgba(13,17,35,0.85)', backdropFilter: 'blur(24px)', border: '1px solid rgba(255,255,255,0.07)', borderRadius: 24, padding: '32px', boxShadow: '0 24px 80px rgba(0,0,0,0.5)' },
        cardTitle: { fontSize: 22, fontWeight: 700, color: '#f1f5f9', margin: '0 0 4px', letterSpacing: '-0.5px' },
        cardSub: { fontSize: 13, color: '#475569', margin: '0 0 22px' },

        googleBtn: { width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10, padding: '11px', borderRadius: 12, background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)', color: '#cbd5e1', fontSize: 14, fontWeight: 500, cursor: 'pointer', marginBottom: 18, fontFamily: "'Sora', sans-serif" },
        divider: { display: 'flex', alignItems: 'center', gap: 12, marginBottom: 18 },
        dividerLine: { flex: 1, height: 1, background: 'rgba(255,255,255,0.06)' },
        dividerText: { fontSize: 12, color: '#334155', fontWeight: 500 },

        form: { display: 'flex', flexDirection: 'column', gap: 14 },
        row: { display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 },
        fieldGroup: { display: 'flex', flexDirection: 'column', gap: 6 },
        label: { fontSize: 11, fontWeight: 500, color: '#64748b', letterSpacing: '0.04em', textTransform: 'uppercase' },
        input: { width: '100%', padding: '10px 13px', background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, fontSize: 13, color: '#e2e8f0', outline: 'none', boxSizing: 'border-box', fontFamily: "'Sora', sans-serif" },
        eyeBtn: { position: 'absolute', right: 12, top: '50%', transform: 'translateY(-50%)', background: 'none', border: 'none', color: '#475569', cursor: 'pointer', display: 'flex', padding: 4 },
        hint: { fontSize: 11, color: '#334155', marginTop: 3 },

        roleRow: { display: 'flex', gap: 8 },
        roleBtn: { flex: 1, padding: '9px', borderRadius: 10, border: '1px solid rgba(255,255,255,0.08)', background: 'rgba(255,255,255,0.03)', color: '#64748b', fontSize: 13, fontWeight: 500, cursor: 'pointer', transition: 'all 0.15s', fontFamily: "'Sora', sans-serif" },
        roleBtnActive: { background: 'rgba(99,102,241,0.15)', border: '1px solid rgba(99,102,241,0.4)', color: '#818cf8' },

        checkRow: { display: 'flex', alignItems: 'flex-start', gap: 10 },
        checkbox: { marginTop: 2, accentColor: '#6366f1', flexShrink: 0 },
        checkLabel: { fontSize: 12, color: '#475569', lineHeight: 1.5 },
        checkLink: { color: '#6366f1', textDecoration: 'none' },

        submitBtn: { width: '100%', padding: '12px', background: 'linear-gradient(135deg, #6366f1, #8b5cf6)', border: 'none', borderRadius: 12, color: '#fff', fontSize: 14, fontWeight: 600, cursor: 'pointer', marginTop: 4, boxShadow: '0 4px 20px rgba(99,102,241,0.4)', fontFamily: "'Sora', sans-serif" },
        btnDisabled: { opacity: 0.6, cursor: 'not-allowed' },
        loginPrompt: { textAlign: 'center', fontSize: 13, color: '#475569', margin: '10px 0 0' },
        loginLink: { color: '#818cf8', fontWeight: 600, textDecoration: 'none' },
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
                <div style={{ maxWidth: 460 }}>
                    <div style={S.brandTag}>GET STARTED FREE</div>
                    <h1 style={S.brandTitle}>Start diagnosing<br /><span style={S.brandAccent}>smarter</span></h1>
                    <p style={S.brandDesc}>
                        Your AI crew is ready to investigate.<br />
                        Set up in minutes, results in seconds.
                    </p>
                    <div style={S.featureList}>
                        {[
                            ['⚡', '8 specialized AI agents working in parallel'],
                            ['🔍', 'Connects to CloudWatch, Datadog, New Relic'],
                            ['📋', 'Auto-generates PDF incident reports'],
                            ['🔔', 'Slack & email notifications out of the box'],
                        ].map(([icon, text]) => (
                            <div key={text} style={S.featureItem}>
                                <div style={S.featureDot}>{icon}</div>
                                <span style={S.featureText}>{text}</span>
                            </div>
                        ))}
                    </div>
                </div>
                <div style={S.floatCard}>
                    <div style={S.floatCardDot} />
                    <div>
                        <div style={S.floatCardTitle}>DBConnectionFailed · order-service</div>
                        <div style={S.floatCardSub}>Investigating now · 3 agents active</div>
                    </div>
                </div>
            </div>

            {/* Right form panel */}
            <div style={S.formPanel}>
                <div style={S.card}>
                    <h2 style={S.cardTitle}>Create your account</h2>
                    <p style={S.cardSub}>Free to start — no credit card needed</p>

                    <button style={S.googleBtn} onClick={handleGoogleSignup} disabled={isLoading}>
                        <svg width="18" height="18" viewBox="0 0 24 24"><path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4"/><path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/><path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05"/><path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/></svg>
                        {isLoading ? 'Connecting…' : 'Continue with Google'}
                    </button>

                    <div style={S.divider}>
                        <div style={S.dividerLine} /><span style={S.dividerText}>or</span><div style={S.dividerLine} />
                    </div>

                    <form onSubmit={handleSubmit} style={S.form}>
                        <div style={S.row}>
                            <div style={S.fieldGroup}>
                                <label style={S.label}>First name</label>
                                <input type="text" name="firstName" value={formData.firstName} onChange={handleChange} required style={S.input} placeholder="John" />
                            </div>
                            <div style={S.fieldGroup}>
                                <label style={S.label}>Last name</label>
                                <input type="text" name="lastName" value={formData.lastName} onChange={handleChange} required style={S.input} placeholder="Doe" />
                            </div>
                        </div>

                        <div style={S.fieldGroup}>
                            <label style={S.label}>Email address</label>
                            <input type="email" name="email" value={formData.email} onChange={handleChange} required style={S.input} placeholder="you@company.com" autoComplete="email" />
                        </div>

                        <div style={S.fieldGroup}>
                            <label style={S.label}>Password</label>
                            <div style={{ position: 'relative' }}>
                                <input type={showPassword ? 'text' : 'password'} name="password" value={formData.password} onChange={handleChange} required style={{ ...S.input, paddingRight: 44 }} placeholder="Min. 8 characters" autoComplete="new-password" />
                                <button type="button" onClick={() => setShowPassword(!showPassword)} style={S.eyeBtn}>
                                    {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                                </button>
                            </div>
                            <span style={S.hint}>Use 8+ characters with letters, numbers & symbols</span>
                        </div>

                        <div style={S.checkRow}>
                            <input type="checkbox" id="agreeTerms" name="agreeTerms" checked={formData.agreeTerms} onChange={handleChange} required style={S.checkbox} />
                            <label htmlFor="agreeTerms" style={S.checkLabel}>
                                I agree to the <a href="#" style={S.checkLink}>Terms of use</a> and <a href="#" style={S.checkLink}>Privacy Policy</a>
                            </label>
                        </div>

                        <button type="submit" style={{ ...S.submitBtn, ...(isLoading ? S.btnDisabled : {}) }} disabled={isLoading}>
                            {isLoading
                                ? <span style={{ display: 'flex', alignItems: 'center', gap: 8, justifyContent: 'center' }}>
                                    <span style={{ display: 'inline-block', width: 14, height: 14, border: '2px solid rgba(255,255,255,0.3)', borderTopColor: '#fff', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} />
                                    Creating account…
                                  </span>
                                : 'Create account'}
                        </button>

                        <p style={S.loginPrompt}>
                            Already have an account?{' '}
                            <a href="#" style={S.loginLink} onClick={e => { e.preventDefault(); onLoginClick(); }}>Sign in</a>
                        </p>
                    </form>
                </div>
            </div>
        </div>
    );
};

export default SignupForm;