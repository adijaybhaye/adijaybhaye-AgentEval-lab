from engine.pii_scrubber import scrub_pii


def test_email_is_hidden():
    result = scrub_pii("Contact aditya@example.com")
    assert "[EMAIL_REDACTED]" in result
    assert "aditya@example.com" not in result


def test_phone_is_hidden():
    result = scrub_pii("Call me at 9876543210")
    assert "[PHONE_REDACTED]" in result
    assert "9876543210" not in result


def test_normal_text_remains():
    result = scrub_pii("Hello, welcome to AgentEval Lab")
    assert result == "Hello, welcome to AgentEval Lab"