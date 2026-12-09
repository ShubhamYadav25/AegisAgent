
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ConversationMessage:
    role: str
    content: str
    created_at: datetime


@dataclass(frozen=True)
class ConversationHistory:
    tenant_id: str
    conversation_id: str
    messages: tuple[ConversationMessage, ...]
