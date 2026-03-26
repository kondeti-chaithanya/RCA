import React, { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { auth, googleProvider } from '../firebase';
import { signInWithPopup } from 'firebase/auth';
import './SignupForm.css';

const SignupForm = ({ onLoginClick, onSignup }) => {
    const [showPassword, setShowPassword] = useState(false);
    const [formData, setFormData] = useState({
        firstName: '',
        lastName: '',
        email: '',
        password: '',
        role: 'viewer',
        agreeTerms: false,
        agreeSms: false
    });

    const [isLoading, setIsLoading] = useState(false);

    const handleChange = (e) => {
        const { name, value, type, checked } = e.target;
        setFormData(prev => ({
            ...prev,
            [name]: type === 'checkbox' ? checked : value
        }));
    };

    const handleRoleSelect = (role) => {
        setFormData(prev => ({ ...prev, role }));
    };

    const handleSubmit = (e) => {
        e.preventDefault();
        onSignup(formData);
    };

    const handleGoogleSignup = async () => {
        console.log("Google Sign-Up initiated...");
        setIsLoading(true);
        try {
            console.log("Calling signInWithPopup...");
            const result = await signInWithPopup(auth, googleProvider);
            console.log("Popup result received:", result.user.email);
            const user = result.user;

            const googleUserData = {
                email: user.email,
                firstName: user.displayName?.split(' ')[0] || 'User',
                lastName: user.displayName?.split(' ').slice(1).join(' ') || '',
                idToken: await user.getIdToken(),
                isGoogleLogin: true,
                role: 'viewer' // Default role for social signup
            };

            console.log("Sending data to onSignup:", googleUserData.email);
            await onSignup(googleUserData);
            console.log("onSignup completed.");
        } catch (error) {
            console.error("Google Sign-Up Error details:", error);
            alert("Google Sign-Up failed: " + error.message);
        } finally {
            setIsLoading(false);
        }
    };

    const togglePassword = () => setShowPassword(!showPassword);

    return (
        <div className="signup-card">
            <h2>Sign up now</h2>
            <div className="social-login">
                <button
                    className="social-btn google"
                    onClick={handleGoogleSignup}
                    disabled={isLoading}
                >
                    <img src="https://www.gstatic.com/images/branding/product/1x/gsa_512dp.png" alt="Google" />
                    <span>{isLoading ? 'Connecting...' : 'Continue with Google'}</span>
                </button>
            </div>

            <div className="divider">
                <span>OR</span>
            </div>

            <form className="signup-form" onSubmit={handleSubmit}>
                <div className="form-row">
                    <div className="form-group">
                        <label htmlFor="firstName">First name</label>
                        <input
                            type="text"
                            id="firstName"
                            name="firstName"
                            value={formData.firstName}
                            onChange={handleChange}
                            required
                        />
                    </div>
                    <div className="form-group">
                        <label htmlFor="lastName">Last name</label>
                        <input
                            type="text"
                            id="lastName"
                            name="lastName"
                            value={formData.lastName}
                            onChange={handleChange}
                            required
                        />
                    </div>
                </div>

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
                    <label>Select Role</label>
                    <div className="role-selector">
                        <button
                            type="button"
                            className={`role-chip ${formData.role === 'admin' ? 'active' : ''}`}
                            onClick={() => handleRoleSelect('admin')}
                        >
                            Admin
                        </button>
                        <button
                            type="button"
                            className={`role-chip ${formData.role === 'viewer' ? 'active' : ''}`}
                            onClick={() => handleRoleSelect('viewer')}
                        >
                            Viewer
                        </button>
                    </div>
                </div>

                <div className="form-group">
                    <div className="label-row">
                        <label htmlFor="password">Password</label>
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
                    <p className="input-hint">Use 8 or more characters with a mix of letters, numbers & symbols</p>
                </div>

                <div className="checkbox-group">
                    <input
                        type="checkbox"
                        id="agreeTerms"
                        name="agreeTerms"
                        checked={formData.agreeTerms}
                        onChange={handleChange}
                        required
                    />
                    <label htmlFor="agreeTerms">
                        By creating an account, I agree to our <a href="#">Terms of use</a> and <a href="#">Privacy Policy</a>
                    </label>
                </div>

                <div className="checkbox-group">
                    <input
                        type="checkbox"
                        id="agreeSms"
                        name="agreeSms"
                        checked={formData.agreeSms}
                        onChange={handleChange}
                    />
                    <label htmlFor="agreeSms">
                        By creating an account, I am also consenting to receive SMS messages and emails, including product new feature updates, events, and marketing promotions.
                    </label>
                </div>

                <div className="form-footer">
                    <button type="submit" className="signup-btn active-btn">Sign up</button>
                    <p className="login-prompt">
                        Already have an account? <a href="#" onClick={(e) => { e.preventDefault(); onLoginClick(); }}>Log in</a>
                    </p>
                </div>
            </form>
        </div>
    );
};

export default SignupForm;
