import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
from config import load_config

logger = logging.getLogger(__name__)

class EmailService:
    """Handles SMTP email delivery for notifications and invitations."""
    def __init__(self):
        self.config = load_config().email
        
    def send_invitation(self, to_email: str, temporary_password: str, admin_name: str) -> bool:
        """Sends a secure invitation email with a temporary password."""
        if not self.config.smtp_user or not self.config.smtp_pass:
            logger.warning("SMTP not configured. Skipping email invitation.")
            logger.info(f"DEBUG: Invitation for {to_email} - Temp Password: {temporary_password}")
            return True # Pretend success for dev modes
            
        subject = "Welcome to the RCA Platform - Your Invitation"
        
        # Professional HTML Template
        html = f"""
        <html>
            <body style="font-family: sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #eee; border-radius: 10px;">
                    <h2 style="color: #4f46e5;">You've been invited!</h2>
                    <p>Hello,</p>
                    <p><strong>{admin_name}</strong> has invited you to join their organization on the RCA Platform.</p>
                    <div style="background: #f9fafb; padding: 15px; border-radius: 8px; margin: 20px 0;">
                        <p style="margin: 0;"><strong>Temporary Password:</strong> <code style="background: #fff; padding: 2px 5px; border: 1px solid #ddd;">{temporary_password}</code></p>
                    </div>
                    <p>For security reasons, you will be required to change your password upon your first login.</p>
                    <a href="http://localhost:5173" style="display: inline-block; background: #4f46e5; color: #fff; padding: 10px 20px; text-decoration: none; border-radius: 5px; margin-top: 10px;">Login Now</a>
                    <p style="font-size: 0.8em; color: #777; margin-top: 30px;">If you did not expect this invitation, please ignore this email.</p>
                </div>
            </body>
        </html>
        """
        
        return self._send_email(to_email, subject, html)

    def _send_email(self, recipient: str, subject: str, html_content: str) -> bool:
        """Internal helper to dispatch SMTP messages."""
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.config.sender_email or self.config.smtp_user
            msg["To"] = recipient
            
            part = MIMEText(html_content, "html")
            msg.attach(part)
            
            with smtplib.SMTP(self.config.smtp_host, self.config.smtp_port) as server:
                server.starttls()
                server.login(self.config.smtp_user, self.config.smtp_pass)
                server.sendmail(msg["From"], recipient, msg.as_string())
                
            logger.info(f"Successfully sent email to {recipient}")
            return True
        except Exception as e:
            logger.error(f"Failed to send email to {recipient}: {e}")
            return False
