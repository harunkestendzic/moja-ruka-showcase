import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Message:
    """A plain-text message. Channels decide how to show subject and body."""

    subject: str
    body: str
    # Where a tap or click on the message should lead (used by push notifications).
    url: str = ""
    # The page people open from the email, and the address a mail provider POSTs to for the
    # "Unsubscribe" button (RFC 8058). Both go into the email's headers and text.
    unsubscribe_url: str = ""
    one_click_url: str = ""
    # One short line for a phone's push notification (owner, 2026-11-28): no links, the tap
    # opens `url`. Empty: the push shows the start of `body`.
    short: str = ""


class Recipient(Protocol):
    """Anyone we can email: a `User`, or an `Addressee` that has no account."""

    id: uuid.UUID
    email: str


@dataclass(frozen=True)
class Addressee:
    """An email address that is not a user's account (for example the admin's inbox for
    organizer requests). `id` is only used to identify it in logs."""

    id: uuid.UUID
    email: str


@dataclass(frozen=True)
class PushEndpoint:
    """One browser that agreed to receive Web Push messages."""

    endpoint: str
    p256dh: str
    auth: str


@dataclass(frozen=True)
class Target:
    """Everything we know about where to reach one user. Each channel reads only the part
    it needs: email the address, Telegram the chat id, push the browsers."""

    id: uuid.UUID
    email: str = ""
    chat_id: str = ""
    push: tuple[PushEndpoint, ...] = ()


class Notifier(ABC):
    """One way of reaching a user (console, email; later Telegram, web push, Viber)."""

    @abstractmethod
    async def send(self, user: Recipient, message: Message) -> None:
        """Deliver `message` to `user`. Raise `NotifierError` if delivery failed."""


class NotifierError(Exception):
    pass
