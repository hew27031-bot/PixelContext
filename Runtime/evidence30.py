"""Unsupported chat-history requests."""
import re

CHAT=re.compile(r"\b(?:what (?:was|were) (?:my|your) (?:last |earlier |previous |original )?(?:question|answer|response|message|reply|suggestion)|(?:what|when|where|why|how) (?:did|have|had) (?:I|you|we) (?:originally |previously |last |first |just )?(?:ask|answer|reply|respond|suggest|say|tell|mention|discuss|write|recommend|talk|said|asked|told|mentioned|written|discussed)|(?:show|find|recall|search|browse|open|quote|read|locate|repeat|review)(?: me)?(?: in| through)? (?:the |our |my |your |past |earlier |last |previous |old |chat )*(?:conversations?|chats?|history|messages?|questions?|replies|answers?|responses?))\b",re.I)
