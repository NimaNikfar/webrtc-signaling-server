from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from app.websocket.manager import connection_manager
from app.services.session_manager import session_manager
from app.models.session import SessionStatus
import json
import logging

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Signaling"])


@router.websocket("/ws/{session_id}/{peer_id}")
async def signaling_websocket(
    websocket: WebSocket,
    session_id: str,
    peer_id: str,
):
    """
    WebSocket endpoint for WebRTC signaling.

    Message types handled:
    - sdp_offer      → relay SDP offer to other peer
    - sdp_answer     → relay SDP answer to other peer
    - ice_candidate  → relay ICE candidate to other peer
    - ping           → keepalive
    """
    # Validate session
    session = session_manager.get_session(session_id)
    if not session or session.status == SessionStatus.ENDED:
        await websocket.close(code=4004, reason="Session not found or ended")
        return

    # Validate peer belongs to session (must have joined via REST first)
    if peer_id not in session.peers:
        await websocket.close(code=4003, reason="Peer not registered in session")
        return

    # Connect
    await connection_manager.connect(websocket, session_id, peer_id)

    # Notify other peers
    other_peers = connection_manager.get_connected_peers(session_id) - {peer_id}
    for other_id in other_peers:
        await connection_manager.send_to_peer(
            session_id, other_id,
            {
                "type": "peer_joined",
                "session_id": session_id,
                "from_peer": peer_id,
                "payload": {
                    "peer_id": peer_id,
                    "display_name": session.peers[peer_id].display_name,
                    "is_initiator": session.peers[peer_id].is_initiator,
                },
            },
        )

    # Confirm connection to this peer
    await connection_manager.send_to_peer(
        session_id, peer_id,
        {
            "type": "connected",
            "session_id": session_id,
            "payload": {
                "peer_id": peer_id,
                "connected_peers": list(other_peers),
                "ice_servers": [s.model_dump() for s in session.ice_servers],
                "e2e_config": session.config.e2e_encryption.model_dump(),
            },
        },
    )

    try:
        while True:
            raw = await websocket.receive_text()
            message = json.loads(raw)
            await _handle_message(session_id, peer_id, message)

    except WebSocketDisconnect:
        _handle_disconnect(session_id, peer_id)
    except json.JSONDecodeError:
        logger.warning(f"Invalid JSON from {peer_id}")
    except Exception as e:
        logger.error(f"WebSocket error for {peer_id}: {e}")
        _handle_disconnect(session_id, peer_id)


async def _handle_message(session_id: str, peer_id: str, message: dict):
    msg_type = message.get("type")
    to_peer  = message.get("to_peer")      # Optional target peer
    payload  = message.get("payload", {})

    logger.debug(f"[{session_id}] {peer_id} → {msg_type}")

    if msg_type == "ping":
        await connection_manager.send_to_peer(
            session_id, peer_id,
            {"type": "pong", "session_id": session_id, "payload": {}}
        )
        return

    if msg_type in ("sdp_offer", "sdp_answer", "ice_candidate"):
        relay_msg = {
            "type": msg_type,
            "session_id": session_id,
            "from_peer": peer_id,
            "payload": payload,
        }
        if to_peer:
            # Direct relay to specific peer
            await connection_manager.send_to_peer(session_id, to_peer, relay_msg)
        else:
            # Broadcast to all other peers in session
            await connection_manager.broadcast_to_session(
                session_id, relay_msg, exclude_peer_id=peer_id
            )
        return

    if msg_type == "session_end":
        session_manager.end_session(session_id)
        await connection_manager.broadcast_to_session(
            session_id,
            {
                "type": "session_ended",
                "session_id": session_id,
                "from_peer": peer_id,
                "payload": {"reason": payload.get("reason", "Host ended session")},
            },
        )
        return

    logger.warning(f"Unknown message type: {msg_type}")


def _handle_disconnect(session_id: str, peer_id: str):
    connection_manager.disconnect(session_id, peer_id)
    session_manager.remove_peer(session_id, peer_id)

    # Notify remaining peers (fire-and-forget pattern via asyncio)
    import asyncio
    asyncio.create_task(
        connection_manager.broadcast_to_session(
            session_id,
            {
                "type": "peer_left",
                "session_id": session_id,
                "from_peer": peer_id,
                "payload": {"peer_id": peer_id},
            },
        )
    )
