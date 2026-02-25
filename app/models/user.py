from pydantic import BaseModel
from typing import Optional


class WebSocketMessage(BaseModel):
    """Generic envelope for all WS messages"""
    type: str           # sdp_offer | sdp_answer | ice_candidate | peer_joined
                        # peer_left | session_started | session_ended | error | ping | pong
    payload: dict = {}
    session_id: str
    from_peer: Optional[str] = None


class SignalingEvent(BaseModel):
    """Events emitted to peers"""
    event: str
    data: dict
