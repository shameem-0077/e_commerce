import threading
from django.http import HttpResponseForbidden
import logging
from datetime import datetime

class RequestMiddleware:

    def __init__(self, get_response, thread_local=threading.local()):
        self.get_response = get_response
        self.thread_local = thread_local

    def __call__(self, request):
        self.thread_local.current_request = request

        response = self.get_response(request)

        return response


class RestrictSwaggerIPMiddleware:
    allowed_ips = ['localhost', '172.18.0.1', 'mrrobot007.pythonanywhere.com', '10.0.5.105']  # Add your allowed IP addresses here
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        print(request.META['REMOTE_ADDR'], "remote address")
        if request.path.startswith('/swagger/') and request.META['REMOTE_ADDR'] not in self.allowed_ips:
            return HttpResponseForbidden("Forbidden")
        return self.get_response(request)


logger = logging.getLogger("adarccomputers")


class RequestLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_time = datetime.now()

        # Process request & get response
        response = self.get_response(request)

        duration = (datetime.now() - start_time).total_seconds()

        # Get client IP
        x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        client_ip = x_forwarded_for.split(",")[0] if x_forwarded_for else request.META.get("REMOTE_ADDR")

        # User agent
        user_agent = request.META.get("HTTP_USER_AGENT", "N/A")

        # Referrer / Origin
        referrer = (
            request.META.get("HTTP_ORIGIN")
            or request.META.get("HTTP_REFERER")
            or request.META.get("HTTP_X_FRONTEND_URL")
            or "N/A"
        )

        # Request headers (optional – exclude sensitive ones)
        headers = {
            k: v
            for k, v in request.META.items()
            if k.startswith("HTTP_") and k not in ["HTTP_AUTHORIZATION", "HTTP_COOKIE"]
        }

        # Request body (only log safe types like JSON/text, avoid files/passwords)
        try:
            if request.content_type == "application/json":
                body = request.body.decode("utf-8")[:500]  # limit length
            else:
                body = "Non-JSON or too large to log"
        except Exception:
            body = "Unreadable body"

        log_data = {
            "method": request.method,
            "path": request.get_full_path(),
            "status_code": response.status_code,
            "duration": duration,
            "user": request.user.username if request.user.is_authenticated else "Anonymous",
            "client_ip": client_ip,
            "user_agent": user_agent,
            "referrer": referrer,
            "headers": headers,
            "body": body,
            "response_length": len(response.content) if hasattr(response, "content") else "N/A",
        }

        if response.status_code >= 400:
            logger.error("FAILED REQUEST", extra=log_data, exc_info=True)
        else:
            logger.info("SUCCESS REQUEST", extra=log_data)

        return response
