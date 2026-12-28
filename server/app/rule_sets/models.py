"""Rule-set shapes for REST and MCP."""

from app.wire import Api


class BoardRuleSet(Api):
    markdown: str
    install: str
    agent_auto_pull: bool
    version: int = 1
    hint: str = ""
    git_remote: str | None = None


class RuleSetWrite(Api):
    markdown: str | None = None
    hint: str | None = None
