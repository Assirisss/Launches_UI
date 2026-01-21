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
<body style="margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #000000;">
    <table role="presentation" style="width: 100%; border-collapse: collapse; background-color: #000000;">
        <tr>
            <td align="center" style="padding: 40px 20px;">
                <table role="presentation" style="width: 100%; max-width: 600px; border-collapse: collapse; background: linear-gradient(180deg, #1c1c1e 0%, #2c2c2e 100%); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 20px; box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);">
                    <!-- Header -->
                    <tr>
                        <td style="padding: 40px 40px 30px; text-align: center;">
                            <h1 style="margin: 0; color: #ffffff; font-size: 34px; font-weight: 700; letter-spacing: -0.5px;">
                                {EMAIL_FROM_NAME}
                            </h1>
                        </td>
                    </tr>

                    <!-- Content -->
                    <tr>
                        <td style="padding: 0 40px 40px;">
                            <h2 style="margin: 0 0 16px; color: #ffffff; font-size: 24px; font-weight: 600; text-align: center;">
                                Подтвердите ваш email
                            </h2>
                            <p style="margin: 0 0 12px; color: #86868b; font-size: 17px; line-height: 1.5; text-align: center;">
                                Здравствуйте, <strong style="color: #ffffff;">{username}</strong>!
                            </p>
                            <p style="margin: 0 0 32px; color: #86868b; font-size: 17px; line-height: 1.5; text-align: center;">
                                Спасибо за регистрацию! Для завершения процесса регистрации введите этот код подтверждения:
                            </p>

                            <!-- Verification Code -->
                            <table role="presentation" style="width: 100%; border-collapse: collapse;">
                                <tr>
                                    <td align="center" style="padding: 20px 0;">
                                        <div style="background: rgba(44, 44, 46, 0.6); border: 1px solid rgba(0, 122, 255, 0.3); border-radius: 16px; padding: 24px; display: inline-block; backdrop-filter: blur(20px);">
                                            <span style="font-size: 42px; font-weight: 700; color: #007aff; letter-spacing: 12px; font-family: -apple-system-ui-monospace, ui-monospace, 'SF Mono', Menlo, Monaco, 'Courier New', monospace;">
                                                {code}
                                            </span>
                                        </div>
                                    </td>
                                </tr>
                            </table>

                            <p style="margin: 32px 0 24px; color: #86868b; font-size: 15px; line-height: 1.6; text-align: center;">
                                Код действителен в течение <strong style="color: #ffffff;">{expires_minutes} минут</strong>
                            </p>

                            <div style="margin: 24px 0 0; padding: 20px; background: rgba(255, 69, 58, 0.1); border: 1px solid rgba(255, 69, 58, 0.2); border-radius: 12px; backdrop-filter: blur(10px);">
                                <p style="margin: 0; color: #ff453a; font-size: 15px; line-height: 1.6;">
                                    <strong>Важно:</strong> Если вы не регистрировались в {EMAIL_FROM_NAME}, проигнорируйте это письмо.
                                </p>
                            </div>
                        </td>
                    </tr>

                    <!-- Footer -->
                    <tr>
                        <td style="padding: 32px 40px; border-top: 1px solid rgba(255, 255, 255, 0.1);">
                            <p style="margin: 0 0 8px; color: #86868b; font-size: 13px; line-height: 1.6; text-align: center;">
                                Это автоматическое письмо, пожалуйста, не отвечайте на него.
                            </p>
                            <p style="margin: 0; color: #86868b; font-size: 13px; line-height: 1.6; text-align: center;">
                                © 2026 {EMAIL_FROM_NAME}. Все права защищены.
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


async def send_password_reset_code(email: str, code: str, username: str) -> bool:
    """
    Send password reset code to user's email via Resend.

    Args:
        email: Recipient email address
        code: 6-digit reset code
        username: User's username

    Returns:
        True if email sent successfully, False otherwise
    """
    if not RESEND_CONFIGURED:
        logger.warning(f"Resend not configured. Would send reset code {code} to {email}")
        logger.info(f"🔐 PASSWORD RESET CODE for {email}: {code}")
        return True

    try:
        # Prepare email content (reuse verification template with different text)
        html_content = get_password_reset_email_html(code, username)
        text_content = get_password_reset_email_text(code, username)

        # Send email via Resend
        params = {
            "from": f"{EMAIL_FROM_NAME} <{EMAIL_FROM}>",
            "to": [email],
            "subject": f"Код восстановления пароля: {code}",
            "html": html_content,
            "text": text_content,
        }

        response = resend.Emails.send(params)

        if response.get("id"):
            logger.info(f"✅ Password reset email sent successfully to {email} (ID: {response['id']})")
            return True
        else:
            logger.error(f"❌ Failed to send password reset email to {email}: {response}")
            return False

    except Exception as e:
        logger.error(f"❌ Error sending password reset email to {email}: {e}")
        if not RESEND_CONFIGURED:
            logger.info(f"Development mode: Password reset code for {email} is {code}")
            return True
        return False


def get_password_reset_email_html(code: str, username: str, expires_minutes: int = 15) -> str:
    """
    Generate HTML template for password reset email.

    Args:
        code: 6-digit reset code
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
    <title>Восстановление пароля</title>
</head>
<body style="margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #000000;">
    <table role="presentation" style="width: 100%; border-collapse: collapse; background-color: #000000;">
        <tr>
            <td align="center" style="padding: 40px 20px;">
                <table role="presentation" style="width: 100%; max-width: 600px; border-collapse: collapse; background: linear-gradient(180deg, #1c1c1e 0%, #2c2c2e 100%); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 20px; box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);">
                    <!-- Header -->
                    <tr>
                        <td style="padding: 40px 40px 30px; text-align: center;">
                            <h1 style="margin: 0; color: #ffffff; font-size: 34px; font-weight: 700; letter-spacing: -0.5px;">
                                {EMAIL_FROM_NAME}
                            </h1>
                        </td>
                    </tr>

                    <!-- Content -->
                    <tr>
                        <td style="padding: 0 40px 40px;">
                            <h2 style="margin: 0 0 16px; color: #ffffff; font-size: 24px; font-weight: 600; text-align: center;">
                                Восстановление пароля
                            </h2>
                            <p style="margin: 0 0 12px; color: #86868b; font-size: 17px; line-height: 1.5; text-align: center;">
                                Здравствуйте, <strong style="color: #ffffff;">{username}</strong>!
                            </p>
                            <p style="margin: 0 0 32px; color: #86868b; font-size: 17px; line-height: 1.5; text-align: center;">
                                Получен запрос на восстановление пароля. Используйте этот код для сброса пароля:
                            </p>

                            <!-- Reset Code -->
                            <table role="presentation" style="width: 100%; border-collapse: collapse;">
                                <tr>
                                    <td align="center" style="padding: 20px 0;">
                                        <div style="background: rgba(44, 44, 46, 0.6); border: 1px solid rgba(0, 122, 255, 0.3); border-radius: 16px; padding: 24px; display: inline-block; backdrop-filter: blur(20px);">
                                            <span style="font-size: 42px; font-weight: 700; color: #007aff; letter-spacing: 12px; font-family: -apple-system-ui-monospace, ui-monospace, 'SF Mono', Menlo, Monaco, 'Courier New', monospace;">
                                                {code}
                                            </span>
                                        </div>
                                    </td>
                                </tr>
                            </table>

                            <p style="margin: 32px 0 24px; color: #86868b; font-size: 15px; line-height: 1.6; text-align: center;">
                                Код действителен в течение <strong style="color: #ffffff;">{expires_minutes} минут</strong>
                            </p>

                            <div style="margin: 24px 0 0; padding: 20px; background: rgba(255, 69, 58, 0.1); border: 1px solid rgba(255, 69, 58, 0.2); border-radius: 12px; backdrop-filter: blur(10px);">
                                <p style="margin: 0; color: #ff453a; font-size: 15px; line-height: 1.6;">
                                    <strong>Важно:</strong> Если вы не запрашивали восстановление пароля, проигнорируйте это письмо. Ваш пароль останется без изменений.
                                </p>
                            </div>
                        </td>
                    </tr>

                    <!-- Footer -->
                    <tr>
                        <td style="padding: 32px 40px; border-top: 1px solid rgba(255, 255, 255, 0.1);">
                            <p style="margin: 0 0 8px; color: #86868b; font-size: 13px; line-height: 1.6; text-align: center;">
                                Это автоматическое письмо, пожалуйста, не отвечайте на него.
                            </p>
                            <p style="margin: 0; color: #86868b; font-size: 13px; line-height: 1.6; text-align: center;">
                                © 2026 {EMAIL_FROM_NAME}. Все права защищены.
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


def get_password_reset_email_text(code: str, username: str, expires_minutes: int = 15) -> str:
    """
    Generate plain text version for password reset email.

    Args:
        code: 6-digit reset code
        username: User's username
        expires_minutes: Code expiration time in minutes

    Returns:
        Plain text string
    """
    return f"""
{EMAIL_FROM_NAME}

Восстановление пароля

Здравствуйте, {username}!

Получен запрос на восстановление пароля. Используйте этот код для сброса пароля:

{code}

Код действителен в течение {expires_minutes} минут.

ВАЖНО: Если вы не запрашивали восстановление пароля, проигнорируйте это письмо. Ваш пароль останется без изменений.

---
Это автоматическое письмо, пожалуйста, не отвечайте на него.
© 2026 {EMAIL_FROM_NAME}. Все права защищены.
    """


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

