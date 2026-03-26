import React, { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { auth, googleProvider } from '../firebase';
import { signInWithPopup } from 'firebase/auth';
import './LoginForm.css';

const LoginForm = ({ onSignupClick, onLogin }) => {
    const [showPassword, setShowPassword] = useState(false);
    const [formData, setFormData] = useState({
        email: '',
        password: ''
    });
    const [isMfaRequired, setIsMfaRequired] = useState(false);
    const [mfaCode, setMfaCode] = useState('');
    const [mfaEmail, setMfaEmail] = useState('');
    const [isLoading, setIsLoading] = useState(false);

    const handleChange = (e) => {
        const { name, value } = e.target;
        setFormData(prev => ({
            ...prev,
            [name]: value
        }));
    };



    const handleSubmit = async (e) => {
        e.preventDefault();
        setIsLoading(true);
        const result = await onLogin(formData);
        setIsLoading(false);

        if (result && result.status === 'mfa_required') {
            setIsMfaRequired(true);
            setMfaEmail(result.email);
        }
    };

    const handleMfaSubmit = async (e) => {
        e.preventDefault();
        setIsLoading(true);
        await onMfaLogin({ email: mfaEmail, code: mfaCode });
        setIsLoading(false);
    };

    const handleGoogleSignIn = async () => {
        console.log("Google Sign-In initiated...");
        setIsLoading(true);
        try {
            console.log("Calling signInWithPopup...");
            const result = await signInWithPopup(auth, googleProvider);
            console.log("Popup result received:", result.user.email);
            const user = result.user;

            // Prepare user data for our backend
            const googleUserData = {
                email: user.email,
                firstName: user.displayName?.split(' ')[0] || 'User',
                lastName: user.displayName?.split(' ').slice(1).join(' ') || '',
                idToken: await user.getIdToken(),
                isGoogleLogin: true
            };

            console.log("Sending data to onLogin:", googleUserData.email);
            await onLogin(googleUserData);
            console.log("onLogin completed.");
        } catch (error) {
            console.error("Google Sign-In Error details:", error);
            alert("Google Sign-In failed: " + error.message);
        } finally {
            setIsLoading(false);
        }
    };

    const togglePassword = () => setShowPassword(!showPassword);

    return (
        <div className="login-card">
            {/* <div className="login-header">
                <p>Don’t have an acount? <a href="#" onClick={(e) => { e.preventDefault(); onSignupClick(); }}>Sign up</a></p>
            </div> */}

            <h2>Sign in</h2>

            <div className="social-login">
                <button
                    className="social-btn google"
                    onClick={handleGoogleSignIn}
                    disabled={isLoading}
                >
                    <img src="https://www.gstatic.com/images/branding/product/1x/gsa_512dp.png" alt="Google" />
                    <span>{isLoading ? 'Connecting...' : 'Continue with Google'}</span>
                </button>
            </div>

            <div className="divider">
                <span>OR</span>
            </div>

            {isMfaRequired ? (
                <form className="login-form animate-fade-in" onSubmit={handleMfaSubmit}>
                    <div className="mfa-header">
                        <p>A verification code has been sent to your device. Please enter it below to continue.</p>
                    </div>
                    <div className="form-group">
                        <label htmlFor="mfaCode">Verification Code</label>
                        <input
                            type="text"
                            id="mfaCode"
                            placeholder="000 000"
                            value={mfaCode}
                            onChange={(e) => setMfaCode(e.target.value.replace(/\D/g, ''))}
                            maxLength="6"
                            required
                            autoFocus
                            className="mfa-input"
                        />
                    </div>
                    <div className="form-footer">
                        <button type="submit" className="signin-btn active-btn" disabled={isLoading || mfaCode.length !== 6}>
                            {isLoading ? 'Verifying...' : 'Verify & Sign in'}
                        </button>
                        <button type="button" className="text-btn" onClick={() => setIsMfaRequired(false)}>
                            Back to Login
                        </button>
                    </div>
                </form>
            ) : (
                <form className="login-form" onSubmit={handleSubmit}>
                    <div className="form-group">
                        <label htmlFor="email">Email address</label>
                        <input
                            type="email"
                            id="email"
                            name="email"
                            value={formData.email}
                            onChange={handleChange}
                            required
                        />
                    </div>

                    <div className="form-group">
                        <div className="label-row">
                            <label htmlFor="password">Your password</label>
                            <button type="button" className="toggle-btn" onClick={togglePassword}>
                                {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                                <span>{showPassword ? 'Hide' : 'Show'}</span>
                            </button>
                        </div>
                        <input
                            type={showPassword ? "text" : "password"}
                            id="password"
                            name="password"
                            value={formData.password}
                            onChange={handleChange}
                            required
                        />
                        <a href="#" className="forgot-password">Forget your password</a>
                    </div>

                    <div className="form-footer">
                        <button type="submit" className="signin-btn active-btn" disabled={isLoading}>
                            {isLoading ? 'Signing in...' : 'Sign in'}
                        </button>
                        <p className="signup-prompt">
                            Don’t have an acount? <a href="#" onClick={(e) => { e.preventDefault(); onSignupClick(); }}>Sign up</a>
                        </p>
                    </div>
                </form>
            )}
        </div>
    );
};

export default LoginForm;
