import React, { useState } from 'react';
import { BACKEND_URL } from '../constants';
import './ChangePassword.css';

const ChangePassword = ({ user, onSuccess, onLogout }) => {
    const [formData, setFormData] = useState({
        oldPassword: '',
        newPassword: '',
        confirmPassword: ''
    });
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);

    const handleSubmit = async (e) => {
        e.preventDefault();
        setError(null);

        if (formData.newPassword !== formData.confirmPassword) {
            setError("New passwords do not match");
            return;
        }

        if (formData.newPassword.length < 8) {
            setError("Password must be at least 8 characters long");
            return;
        }

        setLoading(true);
        try {
            const response = await fetch(`${BACKEND_URL}/api/user/change-password`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${user.access_token}`
                },
                body: JSON.stringify({
                    oldPassword: formData.oldPassword,
                    newPassword: formData.newPassword
                })
            });

            const data = await response.json();
            if (data.error) {
                setError(data.error);
            } else {
                // Update local user object to clear temp flag
                const updatedUser = { ...user, is_temporary_password: false };
                localStorage.setItem('rca_user', JSON.stringify(updatedUser));
                onSuccess(updatedUser);
            }
        } catch (err) {
            setError("Connection failed. Please try again.");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="change-password-container">
            <div className="change-password-box">
                <div className="security-icon">🔒</div>
                <h2>{user.is_temporary_password ? 'Secure Your Account' : 'Change Password'}</h2>
                <p className="subtitle">
                    {user.is_temporary_password
                        ? 'Your administrator has assigned a temporary password. Please set a new permanent password to continue.'
                        : 'Update your security credentials below.'}
                </p>

                {error && <div className="error-message">{error}</div>}

                <form onSubmit={handleSubmit}>
                    <div className="form-group">
                        <label>Current / Temporary Password</label>
                        <input
                            type="password"
                            value={formData.oldPassword}
                            onChange={(e) => setFormData({ ...formData, oldPassword: e.target.value })}
                            placeholder="••••••••"
                            required
                        />
                    </div>

                    <div className="form-group">
                        <label>New Password</label>
                        <input
                            type="password"
                            value={formData.newPassword}
                            onChange={(e) => setFormData({ ...formData, newPassword: e.target.value })}
                            placeholder="••••••••"
                            required
                        />
                    </div>

                    <div className="form-group">
                        <label>Confirm New Password</label>
                        <input
                            type="password"
                            value={formData.confirmPassword}
                            onChange={(e) => setFormData({ ...formData, confirmPassword: e.target.value })}
                            placeholder="••••••••"
                            required
                        />
                    </div>

                    <button type="submit" className="submit-btn" disabled={loading}>
                        {loading ? 'Updating Credentials...' : 'Update & Continue'}
                    </button>
                </form>

                {!user.is_temporary_password && (
                    <button className="cancel-link" onClick={() => onSuccess(user)}>Cancel & Return</button>
                )}

                <button className="logout-link" onClick={onLogout}>Sign out of this session</button>
            </div>
        </div>
    );
};

export default ChangePassword;
