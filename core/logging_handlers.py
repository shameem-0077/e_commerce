import socket
import logging
import traceback
from django.conf import settings
from django.utils.log import AdminEmailHandler


class CustomAdminEmailHandler(AdminEmailHandler):
    def emit(self, record):
        if settings.DEBUG:
            return

        try:
            request = record.request  # available in log record
        except Exception:
            request = None
        
        method = getattr(record, "method", None)
        path = getattr(record, "path", None)
        status_code = getattr(record, "status_code", None)
        duration = getattr(record, "duration", None)
        user = getattr(record, "user", None)
        client_ip = getattr(record, "client_ip", None)
        user_agent = getattr(record, "user_agent", None)
        referrer = getattr(record, "referrer", None)
        headers = getattr(record, "headers", None)
        body = getattr(record, "body", None)
        response_length = getattr(record, "response_length", None)

        if status_code in (401, 429, 404):
            return

        # --- Error traceback ---
        traceback_text = ""
        if record.exc_info:
            traceback_text = "".join(traceback.format_exception(*record.exc_info))

        # Format message
        subject = f"[AdarcComputers] ERROR Alert"
        message = body

        formatted_message = f"""
            🚨 ERROR in AdarcComputers Backend 🚨

            📌 Subject: {path}

            🖥️ Server: {socket.gethostname()}

            📂 Application: adarc_computers

            🌐 Frontend URL (Referrer): {referrer}

            📍 API Path: {path}

            😈 STATUS CODE: {status_code}

            🌐 Client IP: {client_ip}

            🖥️ User Agent: {user_agent}

            Error Tracback: {traceback_text} 

            🐛 Error Details: {message}

            ----------------------------------------
            (This is an automated error report from Django DRF)
        """

        from django_q.tasks import async_task
        from mailqueue.models import MailerMessage

        mail = MailerMessage()
        mail.subject = subject
        mail.to_address = "shameem.talrop@gmail.com"
        mail.from_address = settings.DEFAULT_FROM_EMAIL
        mail.app = "adarc_computers"
        mail.content = formatted_message

        mail.save()
        async_task("orders.tasks.send_email_in_mailqueue", mail.id)
