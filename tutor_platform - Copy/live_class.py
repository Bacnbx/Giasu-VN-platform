"""
Xử lý tín hiệu (signaling) cho tính năng học trực tuyến WebRTC 1-1
giữa gia sư và học viên ngay trên web (không cần Google Meet/Zoom).

Server KHÔNG truyền tải video/audio thật (đó là việc của WebRTC P2P giữa 2
trình duyệt) — server chỉ đóng vai trò "trạm trung chuyển" các gói tin nhỏ
để 2 bên tìm và thoả thuận kết nối với nhau (offer/answer/ICE candidate),
và chuyển tiếp tin nhắn chat trong lúc gọi.
"""

from flask import request
from flask_login import current_user
from flask_socketio import join_room, leave_room, emit

from models import ScheduledClass


def _room_name(class_id):
    return f"class_{class_id}"


def _is_authorized(class_id):
    if not current_user.is_authenticated:
        return False
    cls = ScheduledClass.query.get(class_id)
    if not cls:
        return False
    return current_user.id in (cls.tutor_id, cls.student_id)


def register_socketio_events(socketio):

    @socketio.on("join_live_class")
    def handle_join(data):
        class_id = data.get("class_id")
        if not _is_authorized(class_id):
            emit("error_message", {"message": "Bạn không có quyền vào lớp học này."})
            return

        room = _room_name(class_id)
        join_room(room)

        # Báo cho (những) người đã có sẵn trong phòng biết có người mới vào,
        # để họ chủ động tạo "offer" kết nối WebRTC trước.
        emit(
            "peer_joined",
            {"name": current_user.name, "sid": request.sid},
            room=room,
            include_self=False,
        )

    @socketio.on("webrtc_signal")
    def handle_signal(data):
        class_id = data.get("class_id")
        if not _is_authorized(class_id):
            return
        room = _room_name(class_id)
        # Chuyển tiếp nguyên văn gói tín hiệu (offer/answer/ice-candidate)
        # cho người còn lại trong phòng (phòng chỉ có tối đa 2 người).
        emit("webrtc_signal", data, room=room, include_self=False)

    @socketio.on("live_chat_message")
    def handle_chat(data):
        class_id = data.get("class_id")
        if not _is_authorized(class_id):
            return
        room = _room_name(class_id)
        emit(
            "live_chat_message",
            {"name": current_user.name, "message": data.get("message", "")[:2000]},
            room=room,
            include_self=False,
        )

    @socketio.on("leave_live_class")
    def handle_leave(data):
        class_id = data.get("class_id")
        room = _room_name(class_id)
        leave_room(room)
        if current_user.is_authenticated:
            emit("peer_left", {"name": current_user.name}, room=room)