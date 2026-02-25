import json
import logging
from typing import Dict, Set
from fastapi import WebSocket
from app.models.user import WebSocketMessage

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages active WebSocket connections grouped by session.
    """

    def __init__(self):
        # session_id -> { peer_id -> WebSocket }
        self._connections: Dict[str, Dict[str, WebSocket]] = {}

    # ──────────────────────────────────────────────
    # Connection lifecycle
    # ──────────────────────────────────────────────

    async def connect(
        self, websocket: WebSocket, session_id: str, peer_id: str
    ) -> None:
        await websocket.accept()
        if session_id not in self._connections:
            self._connections[session_id] = {}
        self._connections[session_id][peer_id] = websocket
        logger.info(f"Peer {peer_id} connected to session {session_id}")

    def disconnect(self, session_id: str, peer_id: str) -> None:
        if session_id in self._connections:
            self._connections[session_id].pop(peer_id, None)
            if not self._connections[session_id]:
                del self._connections[session_id]
        logger.info(f"Peer {peer_id} disconnected from session {session_id}")

    # ──────────────────────────────────────────────
    # Messaging
    # ──────────────────────────────────────────────

    async def send_to_peer(
        self, session_id: str, peer_id: str, message: dict
    ) -> bool:
        ws = self._connections.get(session_id, {}).get(peer_id)
        if ws:
            try:
                await ws.send_text(json.dumps(message))
                return True
            except Exception as e:
                logger.error(f"Failed to send to {peer_id}: {e}")
        return False

    async def broadcast_to_session(
        self,
        session_id: str,
        message: dict,
        exclude_peer_id: str = None,
    ) -> None:
        peers = self._connections.get(session_id, {})
        for pid, ws in peers.items():
            if pid == exclude_peer_id:
                continue
            try:
                await ws.send_text(json.dumps(message))
            except Exception as e:
                logger.error(f"Broadcast error to {pid}: {e}")

    def get_connected_peers(self, session_id: str) -> Set[str]:
        return set(self._connections.get(session_id, {}).keys())

    def is_peer_connected(self, session_id: str, peer_id: str) -> bool:
        return peer_id in self._connections.get(session_id, {})


# Singleton
connection_manager = ConnectionManager()
