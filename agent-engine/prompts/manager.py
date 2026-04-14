"""
prompts/manager.py — PromptManager for loading and rendering LLM prompts.
Loads .txt prompt files from the prompts/ directory, caches them in memory,
and supports $variable templating via string.Template.

NEVER write LLM prompt text in .py files — use this manager to load .txt files.
"""
import json
import string
from pathlib import Path
from typing import Optional

from config import settings

PROMPTS_DIR = Path(__file__).parent

_CACHEABLE_SYSTEM_PARTS = ["agent_identity", "tool_instructions", "safety_guidelines"]


class PromptManager:
    """
    Loads, caches, and renders prompt files from the prompts/ directory.

    File conventions:
        system/{name}.txt           → get_system(name)
        nodes/{node}/v{N}.txt       → get_node_prompt(node, version)
        nodes/{node}/v{N}_meta.json → get_node_meta(node, version)
        templates/{name}.txt        → render_template(name, variables)
    """

    def __init__(self) -> None:
        """Initialize with an empty in-memory cache."""
        self._cache: dict[str, str] = {}

    def _read(self, path: Path) -> str:
        """Read a file, caching by absolute path string."""
        key = str(path)
        if key not in self._cache:
            self._cache[key] = path.read_text(encoding="utf-8")
        return self._cache[key]

    def _latest_version(self, node_name: str) -> str:
        """Return the highest vN version string available for a node."""
        node_dir = PROMPTS_DIR / "nodes" / node_name
        versions = sorted(
            [p.stem for p in node_dir.glob("v*.txt") if not p.stem.endswith("_meta")],
            key=lambda s: int(s[1:]),
        )
        if not versions:
            raise FileNotFoundError(f"No prompt versions found for node '{node_name}'")
        return versions[-1]

    def get_system(self, name: str) -> str:
        """
        Load a system prompt from system/{name}.txt.

        Args:
            name: Filename without extension (e.g., 'agent_identity')

        Returns:
            Raw prompt text
        """
        path = PROMPTS_DIR / "system" / f"{name}.txt"
        return self._read(path)

    def get_node_prompt(self, node_name: str, version: Optional[str] = None) -> str:
        """
        Load a node prompt from nodes/{node_name}/v{N}.txt.
        If version is None, loads the latest version (highest vN).

        Args:
            node_name: Node name (e.g., 'research', 'report', 'eval')
            version: Specific version string (e.g., 'v1'). None = latest.

        Returns:
            Raw prompt text
        """
        v = version or self._latest_version(node_name)
        path = PROMPTS_DIR / "nodes" / node_name / f"{v}.txt"
        return self._read(path)

    def get_node_meta(self, node_name: str, version: Optional[str] = None) -> dict:
        """
        Load metadata for a node prompt version.
        Any field whose value starts with "settings." is resolved dynamically
        from config — e.g. "settings.model_tool_selection" returns the actual
        model ID for the active provider.

        Args:
            node_name: Node name
            version: Specific version. None = latest.

        Returns:
            Parsed JSON from v{N}_meta.json with settings refs resolved
        """
        v = version or self._latest_version(node_name)
        path = PROMPTS_DIR / "nodes" / node_name / f"{v}_meta.json"
        meta = json.loads(path.read_text(encoding="utf-8"))
        return {
            k: getattr(settings, v.removeprefix("settings."), v)
            if isinstance(v, str) and v.startswith("settings.")
            else v
            for k, v in meta.items()
        }

    def render_template(self, name: str, variables: dict) -> str:
        """
        Load templates/{name}.txt and substitute $variables.
        Uses string.Template for safe substitution.

        Args:
            name: Template filename without extension
            variables: Dict of variable names → values

        Returns:
            Rendered template string
        """
        path = PROMPTS_DIR / "templates" / f"{name}.txt"
        raw = self._read(path)
        return string.Template(raw).safe_substitute(variables)

    def get_cacheable_prefix(self) -> str:
        """
        Build the static cacheable system prompt prefix.
        Concatenates: agent_identity + tool_instructions + safety_guidelines.
        This is the string passed to build_cached_messages() for prompt caching.

        Returns:
            Combined system prompt text
        """
        parts = [self.get_system(name) for name in _CACHEABLE_SYSTEM_PARTS]
        return "\n\n".join(parts)

    def reload(self) -> None:
        """Clear the in-memory prompt cache. Useful during development."""
        self._cache.clear()


# Module-level singleton
prompt_manager = PromptManager()
