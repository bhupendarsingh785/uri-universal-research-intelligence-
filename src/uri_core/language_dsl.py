"""URI Research Plan DSL v0.1: safe parser into validated ResearchPlan objects.

This is the first executable DSL slice of the Language & Technology Workbench.
It is a declarative plan language, not a general-purpose programming language.
It performs no network access and never executes embedded code.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .research_plan import ResearchPlan, ResearchTopic
from .plan_runner import ResearchPlanRunner


LANGUAGE_NAME = "URI Research Plan DSL"
LANGUAGE_VERSION = "0.1.0"
LANGUAGE_GRAMMAR = r'''
program      := "plan" STRING "{" workers topic+ "}"
workers      := "workers" INTEGER ";"
topic        := "topic" STRING "{" question+ source+ "}"
question     := "ask" STRING ";"
source       := "source" STRING ";"
STRING       := JSON double-quoted string
INTEGER      := decimal integer
comments     := "#" to end of line, or "//" to end of line
'''


@dataclass(frozen=True, slots=True)
class Token:
    kind: str
    value: str
    line: int
    column: int


class LanguageSyntaxError(ValueError):
    def __init__(self, message: str, line: int, column: int) -> None:
        super().__init__(f"{message} at line {line}, column {column}")
        self.line = line
        self.column = column


_TOKEN = re.compile(
    r'(?P<SPACE>[ \t\r]+)|(?P<NEWLINE>\n)|'
    r'(?P<COMMENT>\#.*|//[^\n]*)|'
    r'(?P<STRING>"(?:\\.|[^"\\])*")|'
    r'(?P<INTEGER>[0-9]+)|'
    r'(?P<IDENT>[A-Za-z_][A-Za-z0-9_]*)|'
    r'(?P<LBRACE>\{)|(?P<RBRACE>\})|(?P<SEMICOLON>;)|'
    r'(?P<INVALID>.)'
)


def tokenize(source: str, *, max_chars: int = 100_000, max_tokens: int = 10_000) -> tuple[Token, ...]:
    if not isinstance(source, str) or not source.strip():
        raise ValueError("source must be a non-empty string")
    if len(source) > max_chars:
        raise ValueError("DSL source exceeds configured character limit")
    tokens: list[Token] = []
    line = 1
    column = 1
    position = 0
    while position < len(source):
        match = _TOKEN.match(source, position)
        if match is None:
            raise LanguageSyntaxError("invalid token", line, column)
        kind = match.lastgroup
        value = match.group()
        start_line, start_column = line, column
        position = match.end()
        if kind == "NEWLINE":
            line += 1
            column = 1
            continue
        column += len(value)
        if kind in {"SPACE", "COMMENT"}:
            continue
        if kind == "INVALID":
            raise LanguageSyntaxError(f"unexpected character {value!r}", start_line, start_column)
        if kind == "STRING":
            try:
                decoded = json.loads(value)
            except json.JSONDecodeError as exc:
                raise LanguageSyntaxError("invalid JSON string literal", start_line, start_column) from exc
            tokens.append(Token("STRING", decoded, start_line, start_column))
        else:
            tokens.append(Token(kind, value, start_line, start_column))
        if len(tokens) > max_tokens:
            raise ValueError("DSL token count exceeds configured limit")
    tokens.append(Token("EOF", "", line, column))
    return tuple(tokens)


class _Parser:
    def __init__(self, tokens: tuple[Token, ...], max_topics: int) -> None:
        self.tokens = tokens
        self.position = 0
        self.max_topics = max_topics

    @property
    def current(self) -> Token:
        return self.tokens[self.position]

    def take(self, kind: str, value: str | None = None) -> Token:
        token = self.current
        if token.kind != kind or (value is not None and token.value != value):
            expected = value if value is not None else kind
            raise LanguageSyntaxError(f"expected {expected}", token.line, token.column)
        self.position += 1
        return token

    def keyword(self, value: str) -> Token:
        return self.take("IDENT", value)

    def string(self) -> str:
        return self.take("STRING").value

    def parse(self) -> ResearchPlan:
        self.keyword("plan")
        goal = self.string()
        self.take("LBRACE")
        self.keyword("workers")
        worker_token = self.take("INTEGER")
        self.take("SEMICOLON")
        workers = int(worker_token.value)
        topics = []
        while self.current.kind == "IDENT" and self.current.value == "topic":
            if len(topics) >= self.max_topics:
                raise ValueError("DSL topic count exceeds configured limit")
            topics.append(self.parse_topic())
        self.take("RBRACE")
        self.take("EOF")
        try:
            return ResearchPlan(goal=goal, topics=tuple(topics), max_workers=workers)
        except (TypeError, ValueError) as exc:
            raise LanguageSyntaxError(str(exc), 1, 1) from exc

    def parse_topic(self) -> ResearchTopic:
        self.keyword("topic")
        name = self.string()
        self.take("LBRACE")
        questions = []
        sources = []
        while self.current.kind == "IDENT" and self.current.value in {"ask", "source"}:
            if self.current.value == "ask":
                self.keyword("ask")
                questions.append(self.string())
            else:
                self.keyword("source")
                sources.append(self.string())
            self.take("SEMICOLON")
        self.take("RBRACE")
        try:
            return ResearchTopic(name=name, subquestions=tuple(questions), source_urls=tuple(sources))
        except (TypeError, ValueError) as exc:
            raise LanguageSyntaxError(str(exc), 1, 1) from exc


def compile_research_plan(source: str, *, max_topics: int = 64) -> ResearchPlan:
    """Parse and validate DSL source into a ResearchPlan; does not execute it."""
    if isinstance(max_topics, bool) or not isinstance(max_topics, int) or not 1 <= max_topics <= 256:
        raise ValueError("max_topics must be an integer between 1 and 256")
    tokens = tokenize(source)
    return _Parser(tokens, max_topics).parse()



def execute_research_plan_dsl(source: str, runner: ResearchPlanRunner):
    """Compile DSL source and execute it only through an injected policy-aware runner."""
    if not isinstance(runner, ResearchPlanRunner):
        raise TypeError("runner must be a ResearchPlanRunner")
    plan = compile_research_plan(source)
    return runner.run(plan)
