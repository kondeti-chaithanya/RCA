import React, { useState, useEffect } from 'react';
import { BACKEND_URL } from '../constants';
import './AdminDashboard.css';

const AdminDashboard = ({ user, onLogout }) => {
    const [users, setUsers] = useState([]);
    const [loading, setLoading] = useState(true);
    const [showInviteModal, setShowInviteModal] = useState(false);
    const [inviteData, setInviteData] = useState({
        email: '',
        firstName: '',
        lastName: '',
        role: 'viewer'
    });
    const [message, setMessage] = useState(null);

    const fetchUsers = async () => {
        if (!user?.access_token) return;
        try {
            const response = await fetch(`${BACKEND_URL}/api/admin/users`, {
                headers: {
                    'Authorization': `Bearer ${user.access_token}`
                }
            });
            const data = await response.json();
            if (!data.error) {
                setUsers(data);
            }
        } catch (err) {
            console.error("Failed to fetch users", err);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchUsers();
    }, []);

    const handleInvite = async (e) => {
        e.preventDefault();
        setMessage({ type: 'info', text: 'Sending invitation...' });
        try {
            const response = await fetch(`${BACKEND_URL}/api/admin/invite`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${user.access_token}`
                },
                body: JSON.stringify(inviteData)
            });
            const data = await response.json();
            if (data.error) {
                setMessage({ type: 'error', text: data.error });
            } else {
                setMessage({ type: 'success', text: 'Invitation sent successfully!' });
                setShowInviteModal(false);
                setInviteData({ email: '', firstName: '', lastName: '', role: 'viewer' });
                fetchUsers();
            }
        } catch (err) {
            setMessage({ type: 'error', text: 'Connection failed' });
        }
    };

    const handleRoleUpdate = async (email, newRole) => {
        try {
            const response = await fetch(`${BACKEND_URL}/api/admin/users/${email}/role?role=${newRole}`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${user.access_token}`
                }
            });
            if (response.ok) {
                fetchUsers();
            }
        } catch (err) {
            console.error("Role update failed", err);
        }
    };

    if (loading) return <div className="admin-loading">Loading Organization Pool...</div>;

    return (
        <div className="admin-dashboard">
            <div className="admin-header">
                <div>
                    <h1>Enterprise User Management</h1>
                    <p className="org-badge">Pool ID: {user.org_id}</p>
                </div>
                <button className="invite-btn" onClick={() => setShowInviteModal(true)}>
                    Invite Team Member
                </button>
            </div>

            {message && (
                <div className={`admin-message ${message.type}`}>
                    {message.text}
                    <button onClick={() => setMessage(null)}>&times;</button>
                </div>
            )}

            <div className="users-table-container">
                <table className="users-table">
                    <thead>
                        <tr>
                            <th>User</th>
                            <th>Email</th>
                            <th>Role</th>
                            <th>Status</th>
                            <th>Actions</th>
                        </tr>
                    </thead>
                    <tbody>
                        {users.map((u) => (
                            <tr key={u.email}>
                                <td>
                                    <div className="user-info">
                                        <div className="user-avatar">{u.firstName[0]}{u.lastName[0]}</div>
                                        <span>{u.firstName} {u.lastName}</span>
                                    </div>
                                </td>
                                <td>{u.email}</td>
                                <td>
                                    <select
                                        value={u.role}
                                        onChange={(e) => handleRoleUpdate(u.email, e.target.value)}
                                        disabled={u.email === user.email}
                                        className="role-select"
                                    >
                                        <option value="admin">Admin</option>
                                        <option value="editor">Editor</option>
                                        <option value="viewer">Viewer</option>
                                    </select>
                                </td>
                                <td>
                                    <span className={`status-pill ${u.is_temporary_password ? 'pending' : 'active'}`}>
                                        {u.is_temporary_password ? 'Invite Pending' : 'Active'}
                                    </span>
                                </td>
                                <td>
                                    <button className="delete-btn" disabled={u.email === user.email}>Remove</button>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>

            {showInviteModal && (
                <div className="modal-overlay">
                    <div className="invite-modal">
                        <h2>Invite New Member</h2>
                        <form onSubmit={handleInvite}>
                            <div className="form-group">
                                <label>First Name</label>
                                <input
                                    type="text"
                                    value={inviteData.firstName}
                                    onChange={(e) => setInviteData({ ...inviteData, firstName: e.target.value })}
                                    required
                                />
                            </div>
                            <div className="form-group">
                                <label>Last Name</label>
                                <input
                                    type="text"
                                    value={inviteData.lastName}
                                    onChange={(e) => setInviteData({ ...inviteData, lastName: e.target.value })}
                                    required
                                />
                            </div>
                            <div className="form-group">
                                <label>Email Address</label>
                                <input
                                    type="email"
                                    value={inviteData.email}
                                    onChange={(e) => setInviteData({ ...inviteData, email: e.target.value })}
                                    required
                                />
                            </div>
                            <div className="form-group">
                                <label>Assigned Role</label>
                                <select
                                    value={inviteData.role}
                                    onChange={(e) => setInviteData({ ...inviteData, role: e.target.value })}
                                >
                                    <option value="admin">Admin</option>
                                    <option value="editor">Editor</option>
                                    <option value="viewer">Viewer</option>
                                </select>
                            </div>
                            <div className="modal-actions">
                                <button type="button" className="cancel-btn" onClick={() => setShowInviteModal(false)}>Cancel</button>
                                <button type="submit" className="submit-btn" disabled={message?.type === 'info'}>Send Invite</button>
                            </div>
                        </form>
                    </div>
                </div>
            )}
        </div>
    );
};

export default AdminDashboard;
