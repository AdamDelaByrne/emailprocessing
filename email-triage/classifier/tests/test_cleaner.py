"""Tests for the quoted-text cleaner."""
from app.cleaner import strip_quoted_text


# Author: Abdelmoneim Elserafy (40408771)
def test_keeps_text_with_no_quotes():
    assert strip_quoted_text("I missed the lab today.") == "I missed the lab today."


# Author: Abdelmoneim Elserafy (40408771)
def test_removes_on_wrote_reply():
    body = "Thanks, that helps.\n\nOn Mon, 1 Dec, Dr Smith wrote:\n> Your grandfather passed away?"
    assert strip_quoted_text(body) == "Thanks, that helps."


# Author: Abdelmoneim Elserafy (40408771)
def test_removes_forwarded_message():
    body = "Is this the right form?\n---------- Forwarded message ----------\nHardship fund: can't afford rent?"
    assert strip_quoted_text(body) == "Is this the right form?"


# Author: Abdelmoneim Elserafy (40408771)
def test_removes_original_message():
    body = "All sorted now.\n-----Original Message-----\nFrom: student\nI feel hopeless"
    assert strip_quoted_text(body) == "All sorted now."