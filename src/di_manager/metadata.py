"""
Metadata storage for managed classes.

This module defines the data structures used to store information about
classes decorated with @managed, including their dependencies and scope.
"""

import weakref
from dataclasses import dataclass, field
from typing import Type, Dict, Any, Optional, List
from .scopes import Scope


@dataclass
class ClassMetadata:
	"""
	Stores metadata about a managed class for dependency injection.
	
	This dataclass holds all information needed to instantiate a managed class,
	including its dependencies, scope, and singleton instance (if applicable).
	
	Uses weak references for singleton instances to prevent memory leaks from
	circular reference chains (instance -> class -> metadata -> instance).
	
	Attributes:
		cls: The original class reference
		scope: The scope (lifecycle) assigned to this class
		dependencies: Ordered list of dependency types required by constructor
		dependency_names: Parameter names corresponding to dependencies
		async_init: Whether this class uses async initialization (__async_init__ hook)
		_instance_ref: Weak reference to cached singleton instance (None until created)
	"""
	
	cls: Type
	scope: Scope
	dependencies: List[Type] = field(default_factory=list)
	dependency_names: List[str] = field(default_factory=list)
	async_init: bool = field(default=False)
	_instance_ref: Optional[weakref.ref] = field(default=None, init=False, repr=False)
	
	# Keep backward compatibility
	@property
	def singleton_instance(self) -> Optional[Any]:
		"""Get the singleton instance (deprecated, use get_instance instead)."""
		return self.get_instance()
	
	@singleton_instance.setter
	def singleton_instance(self, value: Optional[Any]) -> None:
		"""Set the singleton instance (deprecated, use set_instance instead)."""
		if value is None:
			self._instance_ref = None
		else:
			self.set_instance(value)
	
	def __post_init__(self) -> None:
		"""Validate that dependencies and dependency_names have matching lengths."""
		if len(self.dependencies) != len(self.dependency_names):
			raise ValueError(
				f"dependencies and dependency_names must have the same length: "
				f"{len(self.dependencies)} != {len(self.dependency_names)}"
			)
	
	def has_dependencies(self) -> bool:
		"""
		Check if this class has any dependencies.
		
		Returns:
			True if the class has constructor dependencies, False otherwise
		"""
		return len(self.dependencies) > 0
	
	def is_singleton(self) -> bool:
		"""
		Check if this class uses singleton scope.
		
		Returns:
			True if the scope is SINGLETON, False otherwise
		"""
		return self.scope == Scope.SINGLETON
	
	def is_transient(self) -> bool:
		"""
		Check if this class uses transient scope.
		
		Returns:
			True if the scope is TRANSIENT, False otherwise
		"""
		return self.scope == Scope.TRANSIENT
	
	def is_scoped(self) -> bool:
		"""
		Check if this class uses scoped scope.
		
		Returns:
			True if the scope is SCOPED, False otherwise
		"""
		return self.scope == Scope.SCOPED
	
	def get_instance(self) -> Optional[Any]:
		"""
		Get the cached singleton instance if available.
		
		Returns:
			The singleton instance if created and scope is SINGLETON, None otherwise
			or if the instance was garbage collected
		"""
		if self.is_singleton() and self._instance_ref is not None:
			# Weak reference may return None if object was collected
			return self._instance_ref()
		return None
	
	def set_instance(self, instance: Any) -> None:
		"""
		Cache the singleton instance using a weak reference.
		
		This prevents memory leaks by allowing the garbage collector to
		reclaim the instance if no other references exist.
		
		Args:
			instance: The instance to cache (only for SINGLETON scope)
		
		Raises:
			ValueError: If attempting to set instance for non-singleton scope
			TypeError: If instance is not of the correct type
		"""
		if not self.is_singleton():
			raise ValueError(
				f"Cannot set instance for non-singleton scope: {self.scope}"
			)
		
		# Validate instance type for security
		if not isinstance(instance, self.cls):
			raise TypeError(
				f"Instance must be of type {self.cls.__name__}, "
				f"got {type(instance).__name__}"
			)
		
		# Store as weak reference to prevent memory leaks
		self._instance_ref = weakref.ref(instance)
	
	def is_async(self) -> bool:
		"""
		Check if this class uses async initialization.
		
		Returns:
			True if the class has async initialization, False otherwise
		"""
		return self.async_init
	
	def has_async_cleanup(self) -> bool:
		"""
		Check if this class has an async cleanup hook.
		
		Returns:
			True if the class defines __di_cleanup_async__, False otherwise
		"""
		return hasattr(self.cls, '__di_cleanup_async__')
