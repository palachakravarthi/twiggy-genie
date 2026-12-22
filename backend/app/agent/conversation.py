from collections import OrderedDict
from dataclasses import dataclass, field


@dataclass
class Conversation:
    history: list = field(default_factory=list)      # Gemini Content objects (text, tool calls, tool results)
    previews: dict = field(default_factory=dict)     # confirmation_id -> turn number when it was created
    turn: int = 0
    latest_user: str = ""


_STORE: OrderedDict = OrderedDict()
MAX_CONVERSATIONS = 300


def get_conversation(user_id: str, conv_id: str) -> Conversation:
    key = (user_id, conv_id)                         # keyed by user: nobody can read another user's chat
    if key in _STORE:
        _STORE.move_to_end(key)
        return _STORE[key]
    conv = Conversation()
    _STORE[key] = conv
    while len(_STORE) > MAX_CONVERSATIONS:
        _STORE.popitem(last=False)
    return conv