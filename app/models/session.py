from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum
from datetime import datetime
import uuid


class SessionStatus(str, Enum):
    WAITING   = "waiting"      # Created, waiting for second peer
    ACTIVE    = "active"       # Both peers connected
    ENDED     = "ended"        # Session ended


class IceServer(BaseModel):
    urls: List[str]
    username: Optional[str] = None
    credential: Optional[str] = None


class E2EConfig(BaseModel):
    enabled: bool = True
    algorithm: str = "AES-GCM"      # Passed to frontend
    key_exchange: str = "ECDH"      # Hint to frontend


class SessionConfig(BaseModel):
    """Configuration passed when creating a session"""
    stun_servers: Optional[List[str]] = None    # Override default STUNs
    turn_server: Optional[IceServer] = None     # Custom TURN
    e2e_encryption: E2EConfig = E2EConfig()
    max_peers: int = 2


class CreateSessionRequest(BaseModel):
    display_name: Optional[str] = Field(default=None, description="Session display name")
    config: SessionConfig = SessionConfig()


class JoinSessionRequest(BaseModel):
    peer_id: str = Field(..., description="Unique peer identifier")
    display_name: Optional[str] = None


class SDPMessage(BaseModel):
    """WebRTC SDP offer or answer"""
    type: str           # "offer" | "answer"
    sdp: str
    from_peer: str
    to_peer: Optional[str] = None   # None = broadcast to all in session


class ICECandidateMessage(BaseModel):
    """WebRTC ICE Candidate"""
    candidate: str
    sdp_mid: Optional[str] = None
    sdp_mline_index: Optional[int] = None
    from_peer: str
    to_peer: Optional[str] = None


class Peer(BaseModel):
    peer_id: str
    display_name: Optional[str] = None
    connected_at: datetime = Field(default_factory=datetime.utcnow)
    is_initiator: bool = False       # First peer to join is initiator


class Session(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    display_name: Optional[str] = None
    status: SessionStatus = SessionStatus.WAITING
    config: SessionConfig = SessionConfig()
    ice_servers: List[IceServer] = []
    peers: Dict[str, Peer] = {}
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None

    class Config:
        use_enum_values = True
