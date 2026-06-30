"""Notificador de alertas. Por defecto NO toca la red: imprime en consola
(dry-run). Solo si defines las variables de entorno con un token de Telegram
intentaria un envio real (import perezoso de urllib, sin dependencias extra).

  TRADEBOT_TG_TOKEN  -> token del bot de Telegram
  TRADEBOT_TG_CHAT   -> chat id de destino

NUNCA pongas el token en el repo. Sin token -> modo dry-run seguro.
"""
from __future__ import annotations

import os


class Notifier:
    def __init__(self, token: str | None = None, chat_id: str | None = None):
        self.token = token or os.environ.get("TRADEBOT_TG_TOKEN")
        self.chat_id = chat_id or os.environ.get("TRADEBOT_TG_CHAT")

    @property
    def enabled(self) -> bool:
        return bool(self.token and self.chat_id)

    def send(self, message: str) -> bool:
        """Devuelve True si se envio de verdad; False en dry-run."""
        if not self.enabled:
            print(f"[ALERTA dry-run] {message}")
            return False
        # Envio real (solo con credenciales presentes). Import perezoso.
        import urllib.parse
        import urllib.request

        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        data = urllib.parse.urlencode({"chat_id": self.chat_id, "text": message}).encode()
        with urllib.request.urlopen(url, data=data, timeout=10) as resp:  # noqa: S310
            return resp.status == 200
