import uuid
from datetime import datetime
from typing import Dict, Optional
from app.models.session import (
    Session, SessionStatus, Peer,
    IceServer, SessionConfig, CreateSessionRequest
)
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class SessionManager:
    """
    In-memory session store.
    Replace with Redis for multi-instance deployments.
    """

    def __init__(self):
        self._sessions: Dict[str, Session] = {}

    # ──────────────────────────────────────────────
    # Session CRUD
    # ──────────────────────────────────────────────

    def create_session(self, request: CreateSessionRequest) -> Session:
        session_id = str(uuid.uuid4())
        ice_servers = self._build_ice_servers(request.config)

        session = Session(
            session_id=session_id,
            display_name=request.display_name,
            config=request.config,
            ice_servers=ice_servers,
        )
        self._sessions[session_id] = session
        logger.info(f"Session created: {session_id}")
        return session

    def get_session(self, session_id: str) -> Optional[Session]:
        return self._sessions.get(session_id)

    def list_sessions(self) -> list[Session]:
        return list(self._sessions.values())

    def end_session(self, session_id: str) -> Optional[Session]:
        session = self._sessions.get(session_id)
        if session:
            session.status = SessionStatus.ENDED
            session.ended_at = datetime.utcnow()
            logger.info(f"Session ended: {session_id}")
        return session

    def delete_session(self, session_id: str) -> bool:
        if session_id in self._sessions:
            del self._sessions[session_id]
            return True
        return False

    # ──────────────────────────────────────────────
    # Peer Management
    # ──────────────────────────────────────────────

    def add_peer(
        self,
        session_id: str,
        peer_id: str,
        display_name: Optional[str] = None,
    ) -> Optional[Peer]:
        session = self._sessions.get(session_id)
        if not session:
            return None
        if session.status == SessionStatus.ENDED:
            return None
        if len(session.peers) >= session.config.max_peers:
            return None

        is_initiator = len(session.peers) == 0
        peer = Peer(
            peer_id=peer_id,
            display_name=display_name,
            is_initiator=is_initiator,
        )
        session.peers[peer_id] = peer

        # Transition to ACTIVE when max peers reached
        if len(session.peers) == session.config.max_peers:
            session.status = SessionStatus.ACTIVE
            session.started_at = datetime.utcnow()
            logger.info(f"Session {session_id} is now ACTIVE")

        return peer

    def remove_peer(self, session_id: str, peer_id: str) -> bool:
        session = self._sessions.get(session_id)
        if not session:
            return False
        if peer_id in session.peers:
            del session.peers[peer_id]
            # If no peers left, mark ended
            if not session.peers:
                session.status = SessionStatus.ENDED
                session.ended_at = datetime.utcnow()
            return True
        return False

    def get_other_peers(self, session_id: str, exclude_peer_id: str) -> list[str]:
        session = self._sessions.get(session_id)
        if not session:
            return []
        return [pid for pid in session.peers if pid != exclude_peer_id]

    # ──────────────────────────────────────────────
    # ICE Server Builder
    # ──────────────────────────────────────────────

    def _build_ice_servers(self, config: SessionConfig) -> list[IceServer]:
        servers: list[IceServer] = []

        # STUN servers
        stun_urls = config.stun_servers or settings.DEFAULT_STUN_SERVERS
        servers.append(IceServer(urls=stun_urls))

        # TURN server from config override
        if config.turn_server:
            servers.append(config.turn_server)
        # TURN server from global settings
        elif settings.TURN_SERVER_URL:
            servers.append(
                IceServer(
                    urls=[settings.TURN_SERVER_URL],
                    username=settings.TURN_USERNAME,
                    credential=settings.TURN_CREDENTIAL,
                )
            )

        return servers


# Singleton
session_manager = SessionManager()
