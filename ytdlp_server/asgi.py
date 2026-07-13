"""
ASGI config for ytdlp_server project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.1/howto/deployment/asgi/
"""
"""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ytdlp_server.settings")

application = get_asgi_application()
"""


"""
import os
from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application
import downloader.routing

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ytdlp_server.settings")

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": URLRouter(downloader.routing.websocket_urlpatterns),
})
"""


import os
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from django.core.asgi import get_asgi_application
import downloader.routing

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ytdlp_server.settings")

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": AuthMiddlewareStack(
        URLRouter(downloader.routing.websocket_urlpatterns)
    ),
})