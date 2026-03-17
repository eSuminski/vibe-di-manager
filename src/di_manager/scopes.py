"""
Scope enumeration for dependency injection lifecycle management.

This module defines the available scopes for managed classes in the DI framework.
Scopes determine the lifecycle and instance management strategy for dependencies.
"""

from enum import Enum


class Scope(Enum):
	"""
	Enumeration of available dependency injection scopes.
	
	Scopes control the lifecycle and instance management of managed classes:
	
	- SINGLETON: One instance is created and shared across the entire application.
	  The instance is created on first use and reused for all subsequent requests.
	
	- TRANSIENT: A new instance is created every time the dependency is requested.
	  No caching occurs - each request gets a fresh instance.
	
	- SCOPED: One instance per logical scope (e.g., per HTTP request in web apps).
	  Within a scope, the same instance is reused. Different scopes get different instances.
	"""
	
	SINGLETON = "singleton"
	TRANSIENT = "transient"
	SCOPED = "scoped"
	
	def __str__(self) -> str:
		"""Return the string representation of the scope."""
		return self.value
