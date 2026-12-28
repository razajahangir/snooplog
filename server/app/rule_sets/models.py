"""Rule-set shapes for REST and MCP."""

from pydantic import Field

from app.limits import RULE_HINT_MAX, RULE_MARKDOWN_MAX
from app.wire import Api


class BoardRuleSet(Api):
    markdown: str
    install: str
    agent_auto_pull: bool
    version: int = 1
    hint: str = ""
    git_remote: str | None = None


class RuleSetWrite(Api):
    markdown: str | None = Field(default=None, max_length=RULE_MARKDOWN_MAX)
    hint: str | None = Field(default=None, max_length=RULE_HINT_MAX)
