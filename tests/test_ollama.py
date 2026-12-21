"""Checks what is sent to the model and what is accepted from it, against a local fake service."""

import json
import traceback
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

import pytest

from trial_screening.assistant import ollama
from trial_screening.assistant.extraction import FactStatus, build_schema, read_answer
from trial_screening.assistant.model import ModelAnswer, ModelError
from trial_screening.assistant.ollama import ask_ollama, compute_fingerprint, describe_model
from trial_screening.domain import Note, Sex
from trial_screening.privacy.redaction import redact
from trial_screening.privacy.review import AuthorizedText

PERSONAL_DATA = "Eulogia Carrasco"
TEXT = "Paciente de 58 años. HbA1c 8,4 %."
ANSWER = {
    "message": {"role": "assistant", "content": '{"age": "…"}'},
    "done": True,
    "prompt_eval_count": 1143,
    "eval_count": 406,
}
DIGEST = "c6eb396dbd5992bbe3f5"


def authorize(text):
    return AuthorizedText(redact(text))


def reply_with(content, status=200, **headers):
    """Returns a function that answers a request with this content, as JSON unless it is text."""
    body = content if isinstance(content, str) else json.dumps(content)

    def reply(handler):
        handler.send_response(status)
        for name, value in headers.items():
            handler.send_header(name, value)
        handler.end_headers()
        handler.wfile.write(body.encode())

    return reply


@contextmanager
def serve(reply):
    """Starts a local service, and returns its port and the list of what it receives."""
    received = []

    class Handler(BaseHTTPRequestHandler):
        def answer(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            received.append((self.command, self.path, body))
            reply(self)

        do_GET = do_POST = do_CONNECT = answer  # noqa: N815

        def log_message(self, *arguments):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    try:
        yield server.server_port, received
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def replace_ollama(monkeypatch):
    """Returns a function that puts a fake service, with this reply, in the place of Ollama."""

    @contextmanager
    def start(reply):
        with serve(reply) as (port, received):
            monkeypatch.setattr(ollama, "PORT", port)
            yield received

    return start


# What leaves


def test_the_request_has_the_parameters_the_instructions_and_the_text_and_nothing_else(
    replace_ollama,
):
    with replace_ollama(reply_with(ANSWER)) as received:
        ask_ollama(authorize(TEXT))

    [(method, path, body)] = received
    assert (method, path) == ("POST", "/api/chat")
    assert json.loads(body) == {
        "model": "gemma4:e4b",
        "stream": False,
        "think": False,
        "format": build_schema(),
        "options": {"temperature": 0, "seed": 0, "num_ctx": 8192, "num_predict": 1500},
        "messages": [
            {"role": "system", "content": ollama.INSTRUCTIONS},
            {"role": "user", "content": f"<nota>\n{TEXT}\n</nota>"},
        ],
    }


def test_the_schema_is_sent_with_the_evidence_first(replace_ollama):
    """The model writes the fields in this order, and comparing two objects ignores it."""
    with replace_ollama(reply_with(ANSWER)) as received:
        ask_ollama(authorize(TEXT))

    sent_schema = json.loads(received[0][2])["format"]
    assert json.dumps(sent_schema) == json.dumps(build_schema())


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(TEXT, id="plain text"),
        pytest.param(redact(TEXT), id="hidden but not reviewed"),
        pytest.param(Note(1, "NOTA-101", "PAC-801", Sex.FEMALE, "MED-41", TEXT), id="a whole note"),
    ],
)
def test_d8_only_an_authorized_text_is_sent(replace_ollama, text):
    with replace_ollama(reply_with(ANSWER)) as received, pytest.raises(TypeError) as raised:
        ask_ollama(text)

    assert received == []
    assert TEXT not in "".join(traceback.format_exception(raised.value))


def test_r6_the_note_does_not_leave_through_what_the_environment_says(replace_ollama, monkeypatch):
    with (
        serve(reply_with(ANSWER)) as (other_port, received_by_other),
        replace_ollama(reply_with(ANSWER)) as received,
    ):
        for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "OLLAMA_HOST"):
            monkeypatch.setenv(name, f"http://127.0.0.1:{other_port}")
            monkeypatch.setenv(name.lower(), f"http://127.0.0.1:{other_port}")
        monkeypatch.delenv("NO_PROXY", raising=False)
        monkeypatch.delenv("no_proxy", raising=False)
        ask_ollama(authorize(TEXT))

    assert received_by_other == []
    assert len(received) == 1


@pytest.mark.parametrize("status", [301, 302, 307, 308])
def test_r6_a_redirection_to_another_service_is_not_followed(replace_ollama, status):
    with serve(reply_with(ANSWER)) as (other_port, received_by_other):
        redirect = reply_with("", status, Location=f"http://127.0.0.1:{other_port}/api/chat")
        with replace_ollama(redirect):
            with pytest.raises(ModelError):
                ask_ollama(authorize(TEXT))
            with pytest.raises(ModelError):
                describe_model()

    assert received_by_other == []


def test_the_address_is_this_computer():
    assert (ollama.HOST, ollama.PORT) == ("127.0.0.1", 11434)


# What comes back


def test_the_answer_comes_with_its_tokens(replace_ollama):
    with replace_ollama(reply_with(ANSWER)):
        assert ask_ollama(authorize(TEXT)) == ModelAnswer('{"age": "…"}', 1143, 406)


def test_an_answer_does_not_show_its_content():
    assert PERSONAL_DATA not in repr(ModelAnswer(PERSONAL_DATA, 1, 1))


def close_without_answering(handler):
    handler.close_connection = True


def answer_without_protocol(handler):
    """The error for this one repeats the line it received."""
    handler.wfile.write(f"{PERSONAL_DATA}\r\n".encode())


def answer_too_nested(handler):
    body = b"[" * 200_000
    handler.send_response(200)
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


@pytest.mark.parametrize(
    "reply",
    [
        pytest.param(reply_with(ANSWER, 500), id="error with the form of an answer"),
        pytest.param(reply_with({"error": PERSONAL_DATA}, 404), id="model that does not exist"),
        pytest.param(close_without_answering, id="closed connection"),
        pytest.param(answer_without_protocol, id="not HTTP"),
        pytest.param(reply_with(ANSWER, **{"Content-Length": "9999"}), id="cut on the way"),
        pytest.param(reply_with(PERSONAL_DATA), id="not a JSON"),
        pytest.param(reply_with([PERSONAL_DATA]), id="a list"),
        pytest.param(reply_with({"message": PERSONAL_DATA}), id="message without content"),
        pytest.param(reply_with(ANSWER | {"message": {"content": None}}), id="no content"),
        pytest.param(reply_with(ANSWER | {"eval_count": PERSONAL_DATA}), id="tokens as text"),
        pytest.param(reply_with({"message": ANSWER["message"]}), id="without tokens"),
        pytest.param(answer_too_nested, id="too nested"),
    ],
)
def test_d69_an_unusable_reply_is_an_error_that_does_not_repeat_it(replace_ollama, reply):
    with replace_ollama(reply), pytest.raises(ModelError) as raised:
        ask_ollama(authorize(TEXT))

    printed = "".join(traceback.format_exception(raised.value))
    assert str(raised.value) == "model_not_ready"
    assert PERSONAL_DATA not in printed
    assert TEXT not in printed


def test_a_reply_that_takes_too_long_is_an_error(replace_ollama, monkeypatch):
    monkeypatch.setattr(ollama, "MAXIMUM_WAIT_SECONDS", 0.1)
    released = Event()
    with replace_ollama(lambda handler: released.wait(5)), pytest.raises(ModelError):
        ask_ollama(authorize(TEXT))
    released.set()


def test_a_service_that_is_not_running_is_an_error(monkeypatch):
    with serve(reply_with(ANSWER)) as (free_port, _):
        pass
    monkeypatch.setattr(ollama, "PORT", free_port)
    with pytest.raises(ModelError):
        describe_model()


# Which model answers, and with what


def test_d63_the_model_is_named_with_the_start_of_its_digest(replace_ollama):
    """The same name may hold other weights after downloading it again."""
    models = [{"name": "other:1b", "digest": "0" * 20}, {"name": "gemma4:e4b", "digest": DIGEST}]
    with replace_ollama(reply_with({"models": models})) as received:
        assert describe_model() == "gemma4:e4b@c6eb396dbd59"
    assert received == [("GET", "/api/tags", b"")]


@pytest.mark.parametrize(
    "installed",
    [
        pytest.param({"models": []}, id="none"),
        pytest.param({"models": [{"name": "gemma4:12b", "digest": DIGEST}]}, id="another size"),
        pytest.param({"models": [{"name": "gemma4:e4b"}]}, id="no digest"),
        pytest.param({"models": None}, id="no list"),
        pytest.param([], id="not a list of models"),
    ],
)
def test_a_model_that_is_not_installed_is_an_error(replace_ollama, installed):
    with replace_ollama(reply_with(installed)), pytest.raises(ModelError) as raised:
        describe_model()
    assert str(raised.value) == "model_not_ready"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MODEL", "other:1b"),
        ("OPTIONS", {"temperature": 1}),
        ("INSTRUCTIONS", "Copia los datos."),
        ("build_schema", lambda names: {}),
    ],
)
def test_the_fingerprint_changes_with_everything_that_is_asked(monkeypatch, name, value):
    original = compute_fingerprint()
    assert compute_fingerprint() == original
    assert len(original) == 64

    monkeypatch.setattr(ollama, name, value)

    assert compute_fingerprint() != original


# With the real model


@pytest.mark.ollama
def test_the_real_model_answers_with_the_form_that_was_asked_and_repeats_itself():
    text = authorize(
        "Control de rutina. Paciente de 63 años, vive con su hermana. Camina a diario. "
        "Trae exámenes: HbA1c 8,1 %, hemograma normal. Se cita en tres meses."
    )
    first, second = ask_ollama(text), ask_ollama(text)

    facts = read_answer(first.content)
    assert (facts.age.status, facts.hba1c.status) == (FactStatus.FOUND, FactStatus.FOUND)
    assert "63" in facts.age.value
    assert "8,1" in facts.hba1c.value
    assert facts.age.fragment in text.text
    assert facts.hba1c.fragment in text.text
    assert second == first
    assert describe_model().startswith("gemma4:e4b@")
