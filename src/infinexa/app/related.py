"""Chats of a person that are about the same words as the open one. Only what the person may see is looked at."""

from infinexa.domain.related import ranked, words
from infinexa.persistence.conversations import Conversation, Conversations


def chats_like(conversations: Conversations, ident: str, owner: str, workspace: str, most: int = 5) -> list[Conversation]:
    # all() already keeps to the person's own chats and to the projects that the person may see, so nothing else is looked at.
    visible = [c for c in conversations.all('', owner, workspace) if not c.archived]
    if not any(c.id == ident for c in visible):
        return []
    asked = conversations.asked([c.id for c in visible])
    texts = {c.id: [c.title, *asked[c.id]] for c in visible}
    by_id = {c.id: c for c in visible}
    others = [(c.id, words(texts[c.id])) for c in visible if c.id != ident]
    return [by_id[found] for found in ranked(words(texts[ident]), others, most)]
