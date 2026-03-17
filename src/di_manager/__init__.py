"""
DI-Manager: A lightweight dependency injection framework for Python.

This package provides a simple, type-safe dependency injection system
using decorators and automatic dependency resolution.

Main components:
- DIManager: The main DI container for managing dependencies
- @managed: Decorator to mark classes for dependency injection
- Scope: Enumeration of available lifecycle scopes
- Exceptions: Various exception types for error handling

Example:
	>>> from di_manager import DIManager, managed, Scope
	>>>
	>>> @managed(scope=Scope.SINGLETON)
	... class Database:
	...     def __init__(self) -> None:
	...         self.connection = "connected"
	>>>
	>>> @managed(scope=Scope.SINGLETON)
	... class UserService:
	...     def __init__(self, db: Database) -> None:
	...         self.db = db
	>>>
	>>> manager = DIManager()
	>>> manager.scan_modules("myapp")
	>>> service = manager.start_application(UserService)
"""

__version__ = "0.1.0"
__author__ = "DI-Manager Contributors"
__license__ = "MIT"

from .manager import DIManager, ScopeContext
from .decorators import managed
from .scopes import Scope
from .scanner import ScanConfig
from .logging import DILogger, configure_logging, get_logger
from .config import (
	DIConfig,
	get_config,
	set_config,
	configure_for_production,
	configure_for_development,
)
from .exceptions import (
	DIException,
	DependencyResolutionError,
	CircularDependencyError,
	InvalidManagedClassError,
	DuplicateRegistrationError,
	MissingTypeHintError,
)

__all__ = [
	"DIManager",
	"ScopeContext",
	"managed",
	"Scope",
	"ScanConfig",
	"DILogger",
	"configure_logging",
	"get_logger",
	"DIConfig",
	"get_config",
	"set_config",
	"configure_for_production",
	"configure_for_development",
	"DIException",
	"DependencyResolutionError",
	"CircularDependencyError",
	"InvalidManagedClassError",
	"DuplicateRegistrationError",
	"MissingTypeHintError",
]
