"""Graph wiring per the v1.1 state diagram (TDD §3.2) and the checkpointer factory."""

import inspect
from functools import partial
from typing import Any, Literal

import psycopg
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from psycopg.rows import dict_row
from pydantic import BaseModel

from intvia import events, records, schemas
from intvia.graph.deps import Deps
from intvia.graph.nodes.analyze_answer import analyze_answer
from intvia.graph.nodes.analyze_fit import analyze_fit
from intvia.graph.nodes.build_agenda import build_agenda
from intvia.graph.nodes.choose_move import choose_move
from intvia.graph.nodes.close_interview import close_interview, report_gate
from intvia.graph.nodes.extend_agenda import extend_agenda
from intvia.graph.nodes.generate_report import generate_report
from intvia.graph.nodes.listen import listen, route_event
from intvia.graph.nodes.open_interview import open_interview
from intvia.graph.nodes.parse_inputs import parse_inputs
from intvia.graph.nodes.score_signals import score_signals
from intvia.graph.nodes.speak import speak
from intvia.graph.nodes.transcribe import transcribe
from intvia.graph.nodes.write_turn import write_turn
from intvia.graph.state import InterviewState
from intvia.logic import policy


def _models() -> list[tuple[str, str]]:
    """Every Pydantic model that may sit in state, allow-listed for checkpoint decoding."""
    mods = (events, schemas, records, policy)
    return [
        (m.__name__, name)
        for m in mods
        for name, obj in inspect.getmembers(m, inspect.isclass)
        if issubclass(obj, BaseModel) and obj.__module__ == m.__name__
    ]


def serde() -> JsonPlusSerializer:
    return JsonPlusSerializer(allowed_msgpack_modules=_models())


def memory_saver() -> InMemorySaver:
    return InMemorySaver(serde=serde())


def postgres_saver(database_url: str) -> PostgresSaver:
    """PostgresSaver on one autocommit connection; creates its tables (idempotent)."""
    conn = psycopg.connect(database_url, autocommit=True, prepare_threshold=0, row_factory=dict_row)
    saver = PostgresSaver(conn, serde=serde())
    saver.setup()
    return saver


def checkpointer(database_url: str | None) -> BaseCheckpointSaver[Any]:
    """In-memory for tests and the CLI; Postgres when DATABASE_URL is set (TDD §7)."""
    return postgres_saver(database_url) if database_url else memory_saver()


def _after_parse(state: InterviewState) -> Literal["analyze_fit", "__end__"]:
    return "__end__" if state.get("error_code") else "analyze_fit"


def _after_speak(state: InterviewState) -> Literal["listen", "report_gate"]:
    return "report_gate" if state["last_turn"].kind == "closing" else "listen"


def _after_move(state: InterviewState) -> Literal["write_turn", "extend_agenda", "close_interview"]:
    decision = state["decision"]
    assert decision is not None
    if decision.move == "WRAP":
        return "close_interview"
    return "extend_agenda" if decision.extend else "write_turn"


def _after_extend(state: InterviewState) -> Literal["write_turn", "close_interview"]:
    decision = state["decision"]
    return "close_interview" if decision is not None and decision.move == "WRAP" else "write_turn"


def build_graph(
    deps: Deps, saver: BaseCheckpointSaver[Any]
) -> CompiledStateGraph[InterviewState, Any, Any, Any]:
    g = StateGraph(InterviewState)
    with_deps = {
        "parse_inputs": parse_inputs,
        "analyze_fit": analyze_fit,
        "build_agenda": build_agenda,
        "open_interview": open_interview,
        "speak": speak,
        "transcribe": transcribe,
        "analyze_answer": analyze_answer,
        "score_signals": score_signals,
        "choose_move": choose_move,
        "extend_agenda": extend_agenda,
        "write_turn": write_turn,
        "close_interview": close_interview,
        "generate_report": generate_report,
    }
    for name, fn in with_deps.items():
        g.add_node(name, partial(fn, deps=deps))
    g.add_node("listen", listen)
    g.add_node("report_gate", report_gate)
    g.add_edge(START, "parse_inputs")
    g.add_conditional_edges("parse_inputs", _after_parse)
    g.add_edge("analyze_fit", "build_agenda")
    g.add_edge("build_agenda", "open_interview")
    g.add_edge("open_interview", "speak")
    g.add_conditional_edges("speak", _after_speak)
    g.add_conditional_edges("listen", route_event)
    g.add_edge("transcribe", "analyze_answer")
    g.add_edge("analyze_answer", "score_signals")
    g.add_edge("score_signals", "choose_move")
    g.add_conditional_edges("choose_move", _after_move)
    g.add_conditional_edges("extend_agenda", _after_extend)
    g.add_edge("write_turn", "speak")
    g.add_edge("close_interview", "speak")
    g.add_edge("report_gate", "generate_report")
    g.add_edge("generate_report", END)
    return g.compile(checkpointer=saver)
