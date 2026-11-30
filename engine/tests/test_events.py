import pytest
from pydantic import TypeAdapter, ValidationError

from intvia.events import AnswerEvent, ControlEvent, Event, SilenceEvent


def test_answer_needs_audio_or_text() -> None:
    with pytest.raises(ValidationError, match="answer needs audio or text"):
        AnswerEvent()
    assert AnswerEvent(text="hello").text == "hello"
    assert AnswerEvent(audio=b"\x00").audio == b"\x00"


@pytest.mark.parametrize(
    ("payload", "kind"),
    [
        ({"type": "answer", "text": "hi"}, AnswerEvent),
        ({"type": "silence", "phase": "pre_answer", "seconds": 12, "rung": 1}, SilenceEvent),
        ({"type": "control", "action": "skip"}, ControlEvent),
    ],
)
def test_event_discriminator(payload: dict[str, object], kind: type) -> None:
    assert isinstance(TypeAdapter(Event).validate_python(payload), kind)


def test_silence_rung_is_bounded() -> None:
    with pytest.raises(ValidationError):
        SilenceEvent(phase="pre_answer", seconds=1, rung=4)
