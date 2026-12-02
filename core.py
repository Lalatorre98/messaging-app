import socket
import threading
import json

class MessagingClient:
    def __init__(self, host, port, username, on_event):
        self.on_event = on_event
        self.sock = socket.create_connection((host, port), timeout=5)
        self.sock.settimeout(None)
        self.lock = threading.Lock()
        self._send({'username': username})
        threading.Thread(target=self._listen, daemon=True).start()

    def _send(self, data):
        with self.lock:
            self.sock.sendall((json.dumps(data) + '\n').encode('utf-8'))

    def send_message(self, recipient, text):
        self._send({
            "type": "message",
            "to": recipient,
            "text": text
        })

        # SYVO Group Chats — Step 9B.1
    def create_group(self, group_name, members):
        """Send a group creation request to the server."""

        self._send({
            "type": "create_group",
            "name": group_name,
            "members": members
        })

    def _listen(self):
        try:
            for line in self.sock.makefile('r', encoding='utf-8'):
                self.on_event(json.loads(line))
        except (OSError, ValueError, json.JSONDecodeError):
            pass
        self.on_event({'type': 'info', 'text': 'Disconnected from server'})

    def close(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()
    

    
    def request_users(self):
        """Ask the server for currently connected usernames."""
        self._send({"type": "list_users"})
    

    def set_discovery(self, visible: bool):
        """Update this user's discovery visibility."""
        self._send({
            "type": "set_discovery",
            "visible": visible
        })

    

    def action(self, kind, **fields):
        self._send({'type':kind, **fields})
