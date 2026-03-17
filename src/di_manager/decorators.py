"""
Decorator for marking classes as managed by the DI framework.

This module provides the @managed decorator that marks classes for dependency
injection and extracts their constructor metadata for automatic resolution.
"""

import inspect
from typing import Type, TypeVar, Callable, get_type_hints, List
from .scopes import Scope
from .metadata import ClassMetadata
from .exceptions import MissingTypeHintError, InvalidManagedClassError
from .logging import get_logger


T = TypeVar('T')

# Attribute name used to store metadata on decorated classes
_METADATA_ATTR = '_di_metadata'


def managed(scope: Scope = Scope.SINGLETON, async_init: bool = False) -> Callable[[Type[T]], Type[T]]:
	"""
	Decorator factory for marking classes as managed by the DI framework.
	
	This decorator extracts constructor parameter information and type hints,
	storing them as metadata on the class for later dependency resolution.
	
	All constructor parameters must have type hints. The framework validates
	this at decoration time and raises an error for missing hints.
	
	Args:
		scope: The scope (lifecycle) for instances of this class.
			Defaults to Scope.SINGLETON.
		async_init: Whether this class uses async initialization. If True,
			the class must define an __async_init__() async method that will
			be called after construction. Defaults to False.
	
	Returns:
		A decorator function that processes the class and returns it unmodified
	
	Raises:
		MissingTypeHintError: If any constructor parameter lacks a type hint
		InvalidManagedClassError: If the class has invalid constructor parameters
			or if async_init=True but __async_init__ is not defined
	
	Example:
		>>> @managed(scope=Scope.SINGLETON)
		... class Database:
		...     def __init__(self) -> None:
		...         self.connection = "connected"
		...
		>>> @managed(scope=Scope.SINGLETON)
		... class UserRepository:
		...     def __init__(self, db: Database) -> None:
		...         self.db = db
		...
		>>> @managed(scope=Scope.SINGLETON, async_init=True)
		... class AsyncDatabase:
		...     def __init__(self) -> None:
		...         self.connection = None
		...     async def __async_init__(self) -> None:
		...         self.connection = await self._connect()
	"""
	def decorator(cls: Type[T]) -> Type[T]:
		"""
		Process the class and attach metadata.
		
		Args:
			cls: The class to be managed
		
		Returns:
			The original class with metadata attached
		"""
		# Get the class constructor
		init_method = cls.__init__
		
		# Extract constructor signature
		try:
			sig = inspect.signature(init_method)
		except (ValueError, TypeError) as e:
			raise InvalidManagedClassError(
				cls,
				'__init__',
				f"cannot inspect constructor signature: {e}"
			)
		
		# Get type hints for the constructor
		try:
			# Get the module's globals to resolve forward references and string annotations
			import sys
			module = sys.modules.get(cls.__module__)
			globalns = getattr(module, '__dict__', {}) if module else {}
			hints = get_type_hints(init_method, globalns=globalns, localns=None)
		except Exception as e:
			# If we can't get type hints, continue with empty dict
			# We'll validate individual parameters below
			hints = {}
		
		# Extract dependencies (skip 'self' and 'return')
		dependencies: List[Type] = []
		dependency_names: List[str] = []
		
		for param_name, param in sig.parameters.items():
			# Skip 'self' parameter
			if param_name == 'self':
				continue
			
			# Check if parameter has a type hint
			if param_name not in hints:
				# Check if it has an annotation directly
				if param.annotation == inspect.Parameter.empty:
					raise MissingTypeHintError(cls, param_name)
				# Use the annotation if available
				param_type = param.annotation
			else:
				param_type = hints[param_name]
			
			# Validate that dependency is a class (not primitive, not generic, etc.)
			if not inspect.isclass(param_type):
				get_logger().log_validation_error(
					cls, param_name,
					f"dependency must be a class type, got {type(param_type).__name__}"
				)
				raise InvalidManagedClassError(
					cls, param_name,
					f"dependency must be a class type, got {type(param_type).__name__}"
				)
			
			# Validate that class is not a builtin type
			if param_type.__module__ == 'builtins':
				get_logger().log_validation_error(
					cls, param_name,
					f"cannot depend on builtin type '{param_type.__name__}'"
				)
				raise InvalidManagedClassError(
					cls, param_name,
					f"cannot depend on builtin type '{param_type.__name__}' "
					f"(int, str, list, etc. are not injectable)"
				)
			
			# Validate class identity to prevent type annotation poisoning
			# Check that the class is from the expected module
			if param_type.__module__ in sys.modules:
				actual_class = getattr(
					sys.modules[param_type.__module__], 
					param_type.__name__, 
					None
				)
				# Verify the class object identity matches
				if actual_class is not None and actual_class is not param_type:
					get_logger().log_security_event(
						"Type Identity Mismatch",
						f"Class {cls.__name__} parameter '{param_name}' has mismatched type identity"
					)
					raise InvalidManagedClassError(
						cls, param_name,
						f"dependency type identity mismatch - possible injection attack. "
						f"Expected {param_type} from module {param_type.__module__}"
					)
			
			# Add to dependencies list
			dependencies.append(param_type)
			dependency_names.append(param_name)
		
		# Validate async initialization if specified
		if async_init:
			if not hasattr(cls, '__async_init__'):
				raise InvalidManagedClassError(
					cls, '__async_init__',
					"async_init=True requires the class to define __async_init__() method"
				)
			# Verify __async_init__ is actually async
			async_init_method = getattr(cls, '__async_init__')
			if not inspect.iscoroutinefunction(async_init_method):
				raise InvalidManagedClassError(
					cls, '__async_init__',
					"__async_init__() must be an async method (use 'async def')"
				)
		
		# Create and attach metadata
		metadata = ClassMetadata(
			cls=cls,
			scope=scope,
			dependencies=dependencies,
			dependency_names=dependency_names,
			async_init=async_init
		)
		
		setattr(cls, _METADATA_ATTR, metadata)
		
		return cls
	
	return decorator


def get_metadata(cls: Type) -> ClassMetadata:
	"""
	Retrieve the DI metadata from a managed class.
	
	Args:
		cls: The class to get metadata from
	
	Returns:
		The ClassMetadata instance attached to the class
	
	Raises:
		ValueError: If the class is not decorated with @managed
	"""
	if not hasattr(cls, _METADATA_ATTR):
		raise ValueError(
			f"Class '{cls.__name__}' is not managed. "
			f"Apply the @managed decorator to use it in DI."
		)
	return getattr(cls, _METADATA_ATTR)


def is_managed(cls: Type) -> bool:
	"""
	Check if a class is decorated with @managed.
	
	Args:
		cls: The class to check
	
	Returns:
		True if the class has DI metadata, False otherwise
	"""
	return hasattr(cls, _METADATA_ATTR)
