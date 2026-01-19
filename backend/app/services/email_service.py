"""Email service for sending emails via Resend."""
import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Email configuration from environment
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "onboarding@resend.dev")
EMAIL_FROM_NAME = os.getenv("EMAIL_FROM_NAME", "Launches UI")

# Check if Resend is configured
RESEND_CONFIGURED = bool(RESEND_API_KEY)

if RESEND_CONFIGURED:
    try:
        import resend
        resend.api_key = RESEND_API_KEY
        logger.info("Resend email service initialized")
    except ImportError:
        logger.warning("Resend library not installed. Install with: pip install resend")
        RESEND_CONFIGURED = False
    except Exception as e:
        logger.error(f"Failed to initialize Resend: {e}")
        RESEND_CONFIGURED = False
else:
    logger.warning("Resend API key not configured. Email sending will be disabled.")


def get_verification_email_html(code: str, username: str, expires_minutes: int = 10) -> str:
    """
    Generate HTML template for verification email.

    Args:
        code: 6-digit verification code
        username: User's username
        expires_minutes: Code expiration time in minutes

    Returns:
        HTML string
    """
    return f"""
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Подтверждение email</title>
</head>
<body style="margin: 0; padding: 0; font-family: Arial, sans-serif; background-color: #f4f4f4;">
    <table role="presentation" style="width: 100%; border-collapse: collapse;">
        <tr>
            <td align="center" style="padding: 40px 0;">
                <table role="presentation" style="width: 600px; border-collapse: collapse; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
                    <!-- Header -->
                    <tr>
                        <td style="padding: 40px 40px 20px; text-align: center; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);">
                            <h1 style="margin: 0; color: #ffffff; font-size: 28px; font-weight: bold;">
                                {EMAIL_FROM_NAME}
                            </h1>
                        </td>
                    </tr>
                    
                    <!-- Content -->
                    <tr>
                        <td style="padding: 40px;">
                            <h2 style="margin: 0 0 20px; color: #333333; font-size: 24px;">
                                Подтвердите ваш email
                            </h2>
                            <p style="margin: 0 0 20px; color: #666666; font-size: 16px; line-height: 1.6;">
                                Здравствуйте, <strong>{username}</strong>!
                            </p>
                            <p style="margin: 0 0 30px; color: #666666; font-size: 16px; line-height: 1.6;">
                                Спасибо за регистрацию! Для завершения процесса регистрации, пожалуйста, введите этот код подтверждения:
                            </p>
                            
                            <!-- Verification Code -->
                            <table role="presentation" style="width: 100%; border-collapse: collapse;">
                                <tr>
                                    <td align="center" style="padding: 20px;">
                                        <div style="background-color: #f8f9fa; border: 2px dashed #667eea; border-radius: 10px; padding: 20px; display: inline-block;">
                                            <span style="font-size: 36px; font-weight: bold; color: #667eea; letter-spacing: 8px; font-family: 'Courier New', monospace;">
                                                {code}
                                            </span>
                                        </div>
                                    </td>
                                </tr>
                            </table>
                            
                            <p style="margin: 30px 0 20px; color: #666666; font-size: 14px; line-height: 1.6; text-align: center;">
                                ⏰ Код действителен в течение <strong>{expires_minutes} минут</strong>
                            </p>
                            
                            <div style="margin: 30px 0; padding: 20px; background-color: #fff3cd; border-left: 4px solid #ffc107; border-radius: 4px;">
                                <p style="margin: 0; color: #856404; font-size: 14px; line-height: 1.6;">
                                    <strong>⚠️ Важно:</strong> Если вы не регистрировались на нашем сайте, пожалуйста, проигнорируйте это письмо.
                                </p>
                            </div>
                        </td>
                    </tr>
                    
                    <!-- Footer -->
                    <tr>
                        <td style="padding: 30px 40px; background-color: #f8f9fa; border-top: 1px solid #e9ecef;">
                            <p style="margin: 0 0 10px; color: #999999; font-size: 12px; line-height: 1.6; text-align: center;">
                                Это автоматическое письмо, пожалуйста, не отвечайте на него.
                            </p>
                            <p style="margin: 0; color: #999999; font-size: 12px; line-height: 1.6; text-align: center;">
                                © 2024 {EMAIL_FROM_NAME}. Все права защищены.
                            </p>
                        </td>
                    </tr>
                </table>
            </td>
        </tr>
    </table>
</body>
</html>
    """


def get_verification_email_text(code: str, username: str, expires_minutes: int = 10) -> str:
    """
    Generate plain text version for verification email.

    Args:
        code: 6-digit verification code
        username: User's username
        expires_minutes: Code expiration time in minutes

    Returns:
        Plain text string
    """
    return f"""
{EMAIL_FROM_NAME}

Подтвердите ваш email

Здравствуйте, {username}!

Спасибо за регистрацию! Для завершения процесса регистрации, пожалуйста, введите этот код подтверждения:

{code}

Код действителен в течение {expires_minutes} минут.

ВАЖНО: Если вы не регистрировались на нашем сайте, пожалуйста, проигнорируйте это письмо.

---
Это автоматическое письмо, пожалуйста, не отвечайте на него.
© 2024 {EMAIL_FROM_NAME}. Все права защищены.
    """


async def send_verification_code(email: str, code: str, username: str) -> bool:
    """
    Send verification code to user's email via Resend.

    Args:
        email: Recipient email address
        code: 6-digit verification code
        username: User's username

    Returns:
        True if email sent successfully, False otherwise
    """
    if not RESEND_CONFIGURED:
        logger.warning(f"Resend not configured. Would send code {code} to {email}")
        # In development, just log the code
        logger.info(f"🔐 VERIFICATION CODE for {email}: {code}")
        return True

    try:
        # Prepare email content
        html_content = get_verification_email_html(code, username)
        text_content = get_verification_email_text(code, username)
        
        # Send email via Resend
        params = {
            "from": f"{EMAIL_FROM_NAME} <{EMAIL_FROM}>",
            "to": [email],
            "subject": f"Код подтверждения: {code}",
            "html": html_content,
            "text": text_content,
        }
        
        response = resend.Emails.send(params)
        
        if response.get("id"):
            logger.info(f"✅ Verification email sent successfully to {email} (ID: {response['id']})")
            return True
        else:
            logger.error(f"❌ Failed to send email to {email}: {response}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error sending verification email to {email}: {e}")
        # In development mode, still return True to allow testing
        if not RESEND_CONFIGURED:
            logger.info(f"Development mode: Verification code for {email} is {code}")
            return True
        return False


async def send_welcome_email(email: str, username: str) -> bool:
    """
    Send welcome email after successful verification (optional).

    Args:
        email: Recipient email address
        username: User's username

    Returns:
        True if email sent successfully, False otherwise
    """
    if not RESEND_CONFIGURED:
        logger.info(f"Would send welcome email to {email}")
        return True

    try:
        html_content = f"""
        <h1>Добро пожаловать, {username}!</h1>
        <p>Ваш email успешно подтвержден. Теперь вы можете пользоваться всеми возможностями нашего сервиса.</p>
        """
        
        params = {
            "from": f"{EMAIL_FROM_NAME} <{EMAIL_FROM}>",
            "to": [email],
            "subject": f"Добро пожаловать в {EMAIL_FROM_NAME}!",
            "html": html_content,
        }
        
        response = resend.Emails.send(params)
        
        if response.get("id"):
            logger.info(f"✅ Welcome email sent to {email}")
            return True
        else:
            logger.warning(f"⚠️ Failed to send welcome email to {email}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error sending welcome email: {e}")
        return False

