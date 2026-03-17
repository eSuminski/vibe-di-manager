"""
Custom exceptions for the dependency injection framework.

This module defines all exception types raised by the DI framework,
providing clear error messages for various failure scenarios.
"""

from typing import Type, Optional, List


def _get_debug_mode() -> bool:
	"""Get the current debug mode setting."""
	try:
		from .config import get_config
		return get_config().debug_mode
	except ImportError:
		return True  # Default to debug mode if config not available


class DIException(Exception):
	"""Base exception class for all DI framework errors."""
	
	def __init__(self, message: str, debug_message: Optional[str] = None) -> None:
		"""
		Initialize the exception.
		
		Args:
			message: Generic error message (shown in production)
			debug_message: Detailed error message (shown in debug mode)
		"""
		self._generic_message = message
		self._debug_message = debug_message or message
		
		# Choose message based on debug mode
		if _get_debug_mode():
			super().__init__(self._debug_message)
		else:
			super().__init__(self._generic_message)


class DependencyResolutionError(DIException):
	"""
	Raised when a dependency cannot be resolved.
	
	This occurs when a managed class requires a dependency that has not been
	registered with the DI framework (i.e., not decorated with @managed).
	"""
	
	def __init__(self, dependent_class: Type, missing_dependency: Type) -> None:
		"""
		Initialize the exception.
		
		Args:
			dependent_class: The class that requires the missing dependency
			missing_dependency: The dependency type that could not be resolved
		"""
		self.dependent_class = dependent_class
		self.missing_dependency = missing_dependency
		
		# Generic message for production (no class names)
		generic_msg = (
			"Dependency resolution failed. "
			"A required dependency is not registered. "
			"Ensure all dependencies are decorated with @managed."
		)
		
		# Detailed message for debug mode
		debug_msg = (
			f"Cannot resolve dependency '{missing_dependency.__name__}' "
			f"required by '{dependent_class.__name__}'. "
			f"Ensure '{missing_dependency.__name__}' is decorated with @managed."
		)
		
		super().__init__(generic_msg, debug_msg)


class CircularDependencyError(DIException):
	"""
	Raised when a circular dependency is detected in the dependency graph.
	
	This occurs when class A depends on class B, which depends on class A
	(directly or through intermediate dependencies).
	"""
	
	def __init__(self, dependency_chain: List[Type]) -> None:
		"""
		Initialize the exception.
		
		Args:
			dependency_chain: List of classes forming the circular dependency
		"""
		self.dependency_chain = dependency_chain
		
		# Generic message for production
		generic_msg = (
			"Circular dependency detected in the dependency graph. "
			"Classes cannot have cyclic dependencies."
		)
		
		# Detailed message for debug mode
		chain_str = " -> ".join(cls.__name__ for cls in dependency_chain)
		debug_msg = (
			f"Circular dependency detected: {chain_str}. "
			f"Classes cannot have cyclic dependencies."
		)
		
		super().__init__(generic_msg, debug_msg)


class InvalidManagedClassError(DIException):
	"""
	Raised when a class decorated with @managed has invalid constructor parameters.
	
	This occurs when:
	- A constructor parameter lacks a type hint
	- A constructor parameter is a primitive type (not a managed class)
	"""
	
	def __init__(self, cls: Type, parameter_name: str, reason: str) -> None:
		"""
		Initialize the exception.
		
		Args:
			cls: The invalid managed class
			parameter_name: The problematic constructor parameter
			reason: Description of why the parameter is invalid
		"""
		self.cls = cls
		self.parameter_name = parameter_name
		self.reason = reason
		
		# Generic message for production
		generic_msg = (
			"Invalid managed class configuration. "
			"A constructor parameter has invalid type hints. "
			"Review class constructor signatures."
		)
		
		# Detailed message for debug mode
		debug_msg = (
			f"Invalid managed class '{cls.__name__}': "
			f"parameter '{parameter_name}' {reason}"
		)
		
		super().__init__(generic_msg, debug_msg)


class DuplicateRegistrationError(DIException):
	"""
	Raised when attempting to register a class that's already registered.
	
	This occurs when the same class is discovered multiple times during
	module scanning or explicit registration.
	"""
	
	def __init__(self, cls: Type) -> None:
		"""
		Initialize the exception.
		
		Args:
			cls: The class that was registered multiple times
		"""
		self.cls = cls
		
		# Generic message for production
		generic_msg = (
			"Duplicate class registration detected. "
			"Each class can only be registered once."
		)
		
		# Detailed message for debug mode
		debug_msg = (
			f"Class '{cls.__name__}' is already registered. "
			f"Each class can only be registered once."
		)
		
		super().__init__(generic_msg, debug_msg)


class MissingTypeHintError(InvalidManagedClassError):
	"""
	Raised when a constructor parameter is missing a type hint.
	
	All constructor parameters of @managed classes must have type hints
	to enable automatic dependency resolution.
	"""
	
	def __init__(self, cls: Type, parameter_name: str) -> None:
		"""
		Initialize the exception.
		
		Args:
			cls: The managed class with the missing type hint
			parameter_name: The parameter without a type hint
		"""
		super().__init__(
			cls,
			parameter_name,
			"must have a type hint for dependency injection"
		)
