"""copyguard: lint short-form social media copy for risky claims, banned terms and AI tells."""

from .core import Finding, Config, check_text, load_config

__all__ = ["Finding", "Config", "check_text", "load_config"]
__version__ = "0.1.0"
