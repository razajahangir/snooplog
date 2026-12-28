"""Rule-set shapes for REST and MCP."""

from app.wire import Api


class BoardRuleSet(Api):
    markdown: str
    install: str
    agent_auto_pull: bool


class RuleSetWrite(Api):
    markdown: str | None = None
