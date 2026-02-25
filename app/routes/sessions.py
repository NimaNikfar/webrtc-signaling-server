from fastapi import APIRouter, HTTPException, status
from typing import List
from app.models.session import (
    Session, CreateSessionRequest,
    JoinSessionRequest, SessionStatus
)
from app.services.session_manager import session_manager
import uuid

router = APIRouter(prefix="/sessions", tags=["Sessions"])


@router.post("/", response_model=Session, status_code=status.HTTP_201_CREATED)
async def create_session(request: CreateSessionRequest):
    """Create a new meeting session"""
    session = session_manager.create_session(request)
    return session


@router.get("/", response_model=List[Session])
async def list_sessions():
    """List all active sessions"""
    return [
        s for s in session_manager.list_sessions()
        if s.status != SessionStatus.ENDED
    ]


@router.get("/{session_id}", response_model=Session)
async def get_session(session_id: str):
    """Get session details including ICE servers"""
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    return session


@router.post("/{session_id}/join")
async def join_session(session_id: str, request: JoinSessionRequest):
    """
    Join an existing session.
    Returns ICE servers + E2E config for the frontend to use.
    """
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    if session.status == SessionStatus.ENDED:
        raise HTTPException(400, "Session has ended")
    if len(session.peers) >= session.config.max_peers:
        raise HTTPException(400, "Session is full")

    peer_id = request.peer_id or str(uuid.uuid4())
    peer = session_manager.add_peer(session_id, peer_id, request.display_name)
    if not peer:
        raise HTTPException(400, "Could not join session")

    return {
        "peer_id": peer.peer_id,
        "is_initiator": peer.is_initiator,
        "session_id": session_id,
        "ice_servers": [s.model_dump() for s in session.ice_servers],
        "e2e_config": session.config.e2e_encryption.model_dump(),
        "ws_url": f"/ws/{session_id}/{peer.peer_id}",
    }


@router.post("/{session_id}/end")
async def end_session(session_id: str):
    """Explicitly end a session"""
    session = session_manager.end_session(session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    return {"message": "Session ended", "session_id": session_id}


@router.delete("/{session_id}")
async def delete_session(session_id: str):
    """Delete a session permanently"""
    deleted = session_manager.delete_session(session_id)
    if not deleted:
        raise HTTPException(404, "Session not found")
    return {"message": "Session deleted"}


@router.get("/{session_id}/peers")
async def get_peers(session_id: str):
    """List peers in a session"""
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    return {"peers": list(session.peers.values())}
