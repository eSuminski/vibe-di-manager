"""
Main dependency injection manager.

This module provides the DIManager class, which is the primary interface
for configuring and using the dependency injection framework.
"""

import asyncio
import inspect
import threading
from typing import Type, TypeVar, Callable, Dict, Any, Set, get_type_hints, Optional
from contextvars import ContextVar
from .metadata import ClassMetadata
from .scanner import ModuleScanner
from .resolver import DependencyResolver
from .decorators import is_managed, get_metadata
from .scopes import Scope
from .exceptions import DependencyResolutionError
from .logging import get_logger
from .config import DIConfig, get_config


T = TypeVar('T')


class DIManager:
	"""
	Main dependency injection manager.
	
	This class is the primary interface for the DI framework. It handles:
	- Scanning modules for managed classes
	- Validating the dependency graph
	- Instantiating classes with dependency injection
	- Managing singleton instances
	- Starting applications with injected dependencies
	
	Example:
		>>> manager = DIManager()
		>>> manager.scan_modules("myapp.services", "myapp.repositories")
		>>> result = manager.start_application(MyEntryClass)
	"""
	
	def __init__(self, config: Optional[DIConfig] = None) -> None:
		"""Initialize the DI manager with an empty registry.
		
		Args:
			config: Optional configuration for the DI manager.
				If not provided, uses the global configuration from get_config().
		"""
		self._config = config or get_config()
		self._registry: Dict[Type, ClassMetadata] = {}
		self._scanner = ModuleScanner()
		self._lock = threading.RLock()  # Reentrant lock for registry operations
		self._instance_locks: Dict[Type, threading.RLock] = {}  # Per-class locks for singleton creation
		self._async_instance_locks: Dict[Type, asyncio.Lock] = {}  # Per-class async locks for async singleton creation
		self._singletons: Dict[Type, Any] = {}  # Strong references to singleton instances
		self._scoped_instances: ContextVar[Dict[Type, Any]] = ContextVar('scoped_instances', default={})  # Scoped instances per context
		self._logger = get_logger()
		self._logger.enabled = self._config.enable_logging
	
	def scan_modules(self, *module_names: str) -> None:
		"""
		Scan modules for managed classes and validate dependencies.
		
		This method imports the specified modules, discovers all classes
		decorated with @managed, and immediately validates the dependency
		graph (fail-fast approach).
		
		Args:
			*module_names: Variable number of module names to scan
		
		Raises:
			ImportError: If a module cannot be imported
			DuplicateRegistrationError: If a class is registered multiple times
			DependencyResolutionError: If a dependency cannot be resolved
			CircularDependencyError: If circular dependencies are detected
		
		Example:
			>>> manager = DIManager()
			>>> manager.scan_modules("myapp.services", "myapp.repositories")
		"""
		# Scan modules and add to registry (thread-safe)
		with self._lock:
			discovered = self._scanner.scan_modules(*module_names)
			self._registry.update(discovered)
			
			# Validate dependencies immediately (fail-fast)
			resolver = DependencyResolver(self._registry)
			resolver.validate_dependencies()
	
	def scan_package(self, package_name: str) -> None:
		"""
		Recursively scan a package and all its submodules for managed classes.
		
		This method imports the specified package and recursively scans all
		submodules for classes decorated with @managed. It's more convenient
		than scan_modules() when you want to scan an entire package tree.
		
		Args:
			package_name: Name of the package to scan recursively
		
		Raises:
			ImportError: If the package cannot be imported
			DuplicateRegistrationError: If a class is registered multiple times
			DependencyResolutionError: If a dependency cannot be resolved
			CircularDependencyError: If circular dependencies are detected
		
		Example:
			>>> manager = DIManager()
			>>> manager.scan_package("myapp")  # Scans myapp and all submodules
		"""
		# Scan package recursively and add to registry (thread-safe)
		with self._lock:
			discovered = self._scanner.scan_module_recursive(package_name)
			self._registry.update(discovered)
			
			# Validate dependencies immediately (fail-fast)
			resolver = DependencyResolver(self._registry)
			resolver.validate_dependencies()
	
	def auto_scan(self) -> None:
		"""
		Automatically scan the calling module's package for managed classes.
		
		This method detects the package of the code that calls it and
		recursively scans that package for all @managed classes. This is
		the most convenient way to set up dependency injection without
		manually specifying modules.
		
		The method inspects the call stack to find the caller's module,
		determines its top-level package, and scans it recursively.
		
		Raises:
			ValueError: If the calling package cannot be determined
			ImportError: If the package cannot be imported
			DuplicateRegistrationError: If a class is registered multiple times
			DependencyResolutionError: If a dependency cannot be resolved
			CircularDependencyError: If circular dependencies are detected
		
		Example:
			>>> # In myapp/main.py
			>>> manager = DIManager()
			>>> manager.auto_scan()  # Automatically scans 'myapp' package
			>>> manager.start_application(MyApp)
		"""
		# Get the caller's frame
		frame = inspect.currentframe()
		if frame is None or frame.f_back is None:
			raise ValueError("Cannot determine calling context for auto_scan()")
		
		caller_frame = frame.f_back
		caller_module_name = caller_frame.f_globals.get('__name__')
		
		if not caller_module_name or caller_module_name == '__main__':
			# Try to get from __package__
			caller_package_name = caller_frame.f_globals.get('__package__')
			if not caller_package_name:
				raise ValueError(
					"Cannot auto-detect package. Please use scan_modules() or "
					"scan_package() instead, or ensure your module has __package__ set."
				)
			package_name = caller_package_name
		else:
			# Extract the top-level package name
			package_name = caller_module_name.split('.')[0]
		
		# Scan the detected package
		self.scan_package(package_name)
	
	def create_scope(self) -> 'ScopeContext':
		"""
		Create a new scope for scoped dependencies.
		
		This method returns a context manager that creates a new scope for SCOPED
		dependencies. Within the scope, the same instance of a SCOPED class is
		reused. When the scope exits, the scoped instances are cleared.
		
		Returns:
			A ScopeContext context manager that manages the scope lifecycle
		
		Example:
			>>> manager = DIManager()
			>>> manager.scan_modules("myapp")
			>>> with manager.create_scope():
			...     # Within this scope, SCOPED dependencies share instances
			...     app1 = manager.start_application(MyApp)
			...     app2 = manager.start_application(MyApp)
			...     # app1 and app2 share the same SCOPED dependencies
			>>> # Outside the scope, new instances are created
		"""
		return ScopeContext(self._scoped_instances)
	
	def start_application(self, entry_point: Type[T] | Callable[..., T]) -> T:
		"""
		Start the application from an entry point with dependency injection.
		
		The entry point can be either:
		1. A managed class - it will be instantiated with dependencies
		2. A function - dependencies will be injected based on type hints
		
		For classes: The class must be decorated with @managed and all its
		dependencies must be resolvable.
		
		For functions: All parameters must have type hints pointing to
		managed classes.
		
		Args:
			entry_point: A class or function to use as the application entry point
		
		Returns:
			For classes: An instance of the class with dependencies injected
			For functions: The return value of the function call
		
		Raises:
			ValueError: If the entry point is invalid
			DependencyResolutionError: If dependencies cannot be resolved
			CircularDependencyError: If circular dependencies exist
		
		Example:
			>>> # Using a class entry point
			>>> @managed()
			... class App:
			...     def __init__(self, service: MyService) -> None:
			...         self.service = service
			>>> manager.start_application(App)
			
			>>> # Using a function entry point
			>>> def main(service: MyService) -> int:
			...     service.run()
			...     return 0
			>>> manager.start_application(main)
		"""
		# Check if entry_point is a class or function
		if inspect.isclass(entry_point):
			return self._start_with_class(entry_point)
		elif inspect.isfunction(entry_point) or inspect.ismethod(entry_point):
			return self._start_with_function(entry_point)
		else:
			raise ValueError(
				f"Entry point must be a class or function, got {type(entry_point)}"
			)
	
	def _start_with_class(self, cls: Type[T]) -> T:
		"""
		Start the application using a class as the entry point.
		
		Args:
			cls: The managed class to instantiate
		
		Returns:
			An instance of the class with dependencies injected
		
		Raises:
			ValueError: If the class is not managed
			DependencyResolutionError: If dependencies cannot be resolved
		"""
		if not is_managed(cls):
			raise ValueError(
				f"Entry point class '{cls.__name__}' must be decorated with @managed"
			)
		
		if cls not in self._registry:
			raise ValueError(
				f"Entry point class '{cls.__name__}' not found in registry. "
				f"Did you call scan_modules()?"
			)
		
		# Get or create instance
		return self._get_or_create_instance(cls)
	
	def _start_with_function(self, func: Callable[..., T]) -> T:
		"""
		Start the application using a function as the entry point.
		
		Args:
			func: The function to call with dependency injection
		
		Returns:
			The return value of the function
		
		Raises:
			DependencyResolutionError: If dependencies cannot be resolved
		"""
		# Get function signature and type hints
		sig = inspect.signature(func)
		hints = get_type_hints(func)
		
		# Resolve dependencies for function parameters
		kwargs: Dict[str, Any] = {}
		for param_name, param in sig.parameters.items():
			if param_name not in hints:
				raise ValueError(
					f"Function parameter '{param_name}' must have a type hint"
				)
			
			param_type = hints[param_name]
			
			# Get or create instance for this dependency
			if param_type not in self._registry:
				raise DependencyResolutionError(type(func), param_type)
			
			kwargs[param_name] = self._get_or_create_instance(param_type)
		
		# Call function with injected dependencies
		return func(**kwargs)
	
	async def start_application_async(self, entry_point: Type[T] | Callable[..., T]) -> T:
		"""
		Async version: Start the application from an entry point with dependency injection.
		
		This async method supports:
		1. Classes with async initialization (__async_init__)
		2. Async functions that return results via async/await
		3. Mixed sync/async dependency chains
		
		The entry point can be either:
		1. A managed class - it will be instantiated with dependencies (supports async init)
		2. An async function - dependencies will be injected based on type hints
		
		For classes: The class must be decorated with @managed and all its
		dependencies must be resolvable. If async_init=True, __async_init__() will be called.
		
		For async functions: All parameters must have type hints pointing to
		managed classes.
		
		Args:
			entry_point: A class or async function to use as the application entry point
		
		Returns:
			For classes: An instance of the class with dependencies injected
			For async functions: The return value of the async function call
		
		Raises:
			ValueError: If the entry point is invalid
			DependencyResolutionError: If dependencies cannot be resolved
			CircularDependencyError: If circular dependencies exist
		
		Example:
			>>> # Using a class entry point with async init
			>>> @managed(async_init=True)
			... class AsyncApp:
			...     def __init__(self, service: MyService) -> None:
			...         self.service = service
			...     async def __async_init__(self) -> None:
			...         await self.setup()
			>>> await manager.start_application_async(AsyncApp)
			
			>>> # Using an async function entry point
			>>> async def main(service: MyService) -> int:
			...     await service.run()
			...     return 0
			>>> await manager.start_application_async(main)
		"""
		# Check if entry_point is a class or function
		if inspect.isclass(entry_point):
			return await self._start_with_class_async(entry_point)
		elif inspect.iscoroutinefunction(entry_point) or inspect.isfunction(entry_point):
			return await self._start_with_function_async(entry_point)
		else:
			raise ValueError(
				f"Entry point must be a class or async function, got {type(entry_point)}"
			)
	
	async def _start_with_class_async(self, cls: Type[T]) -> T:
		"""
		Async version: Start the application using a class as the entry point.
		
		Args:
			cls: The managed class to instantiate
		
		Returns:
			An instance of the class with dependencies injected
		
		Raises:
			ValueError: If the class is not managed
			DependencyResolutionError: If dependencies cannot be resolved
		"""
		if not is_managed(cls):
			raise ValueError(
				f"Entry point class '{cls.__name__}' must be decorated with @managed"
			)
		
		if cls not in self._registry:
			raise ValueError(
				f"Entry point class '{cls.__name__}' not found in registry. "
				f"Did you call scan_modules()?"
			)
		
		# Get or create instance using async method
		return await self._get_or_create_instance_async(cls)
	
	async def _start_with_function_async(self, func: Callable[..., T]) -> T:
		"""
		Async version: Start the application using a function as the entry point.
		
		Supports both sync and async functions with dependency injection.
		
		Args:
			func: The function to call with dependency injection
		
		Returns:
			The return value of the function (awaited if async)
		
		Raises:
			DependencyResolutionError: If dependencies cannot be resolved
		"""
		# Get function signature and type hints
		sig = inspect.signature(func)
		hints = get_type_hints(func)
		
		# Resolve dependencies for function parameters
		kwargs: Dict[str, Any] = {}
		for param_name, param in sig.parameters.items():
			if param_name not in hints:
				raise ValueError(
					f"Function parameter '{param_name}' must have a type hint"
				)
			
			param_type = hints[param_name]
			
			# Get or create instance for this dependency
			if param_type not in self._registry:
				raise DependencyResolutionError(type(func), param_type)
			
			# Use async instance creation to support async dependencies
			kwargs[param_name] = await self._get_or_create_instance_async(param_type)
		
		# Call function with injected dependencies
		if inspect.iscoroutinefunction(func):
			return await func(**kwargs)
		else:
			return func(**kwargs)
	
	def _get_or_create_instance(self, cls: Type[T]) -> T:
		"""
		Get an existing instance or create a new one with dependencies.
		
		Behavior depends on the scope:
		- SINGLETON: Returns a cached instance if it exists, creates and caches if not
		- TRANSIENT: Always creates a new instance, never caches
		- SCOPED: Returns a cached instance within the current scope, creates if not in scope
		
		Uses iterative instantiation to avoid recursion depth limits on deep dependency chains.
		Thread-safe using double-checked locking pattern for singletons.
		
		Args:
			cls: The class to get or create an instance of
		
		Returns:
			An instance of the class
		
		Raises:
			ValueError: If the class is not in the registry
		"""
		if cls not in self._registry:
			raise ValueError(
				f"Class '{cls.__name__}' is not registered. "
				f"Ensure it's decorated with @managed and scan_modules() was called."
			)
		
		metadata = self._registry[cls]
		
		# For singletons, check if instance exists (first check, no lock)
		if metadata.is_singleton():
			# Check strong reference first (primary source of truth)
			if cls in self._singletons:
				self._logger.log_instance_retrieved(cls)
				return self._singletons[cls]
			# Fallback to weak reference in metadata
			existing = metadata.get_instance()
			if existing is not None:
				# Store strong reference to prevent GC
				self._singletons[cls] = existing
				self._logger.log_instance_retrieved(cls)
				return existing
		
		# For scoped, check if instance exists in current scope (no lock needed, ContextVar is thread-safe)
		if metadata.is_scoped():
			scoped_instances = self._scoped_instances.get()
			if cls in scoped_instances:
				self._logger.log_instance_retrieved(cls)
				return scoped_instances[cls]
		
		# For transient, always create a new instance (no caching)
		# For singleton and scoped, acquire lock and double-check before creating
		
		if metadata.is_transient():
			# Transient scope: always create a new instance
			return self._create_new_instance(cls)
		
		# Acquire per-class lock for thread-safe singleton/scoped creation
		# Use double-checked locking pattern
		if cls not in self._instance_locks:
			with self._lock:
				if cls not in self._instance_locks:
					self._instance_locks[cls] = threading.RLock()
		
		class_lock = self._instance_locks[cls]
		
		with class_lock:
			# Double-check: instance may have been created while waiting for lock
			if metadata.is_singleton():
				# Check strong reference first
				if cls in self._singletons:
					return self._singletons[cls]
				# Fallback to weak reference
				existing = metadata.get_instance()
				if existing is not None:
					self._singletons[cls] = existing
					return existing
			elif metadata.is_scoped():
				scoped_instances = self._scoped_instances.get()
				if cls in scoped_instances:
					return scoped_instances[cls]
			
			# Create the instance
			instance = self._create_new_instance(cls)
			
			# Cache based on scope
			if metadata.is_singleton():
				metadata.set_instance(instance)
				self._singletons[cls] = instance
				self._logger.log_singleton_created(cls)
			elif metadata.is_scoped():
				scoped_instances = self._scoped_instances.get()
				scoped_instances[cls] = instance
				# Call scope enter hook if defined
				if hasattr(instance, '__di_scope_enter__'):
					try:
						instance.__di_scope_enter__()
					except Exception as e:
						# Log error but continue
						import warnings
						warnings.warn(
							f"Error calling __di_scope_enter__ on {cls.__name__}: {e}",
							RuntimeWarning
						)
			
			return instance
	
	def _create_new_instance(self, cls: Type[T]) -> T:
		"""
		Create a new instance of a class with its dependencies.
		
		This method resolves all dependencies recursively and creates instances
		in the correct order (dependencies first).
		
		Args:
			cls: The class to create an instance of
		
		Returns:
			A new instance of the class
		
		Raises:
			RuntimeError: If dependencies cannot be instantiated
		"""
		metadata = self._registry[cls]
		
		# Resolve dependencies (recursively get or create instances based on their scopes)
		dependency_instances = []
		for dep_type in metadata.dependencies:
			dep_instance = self._get_or_create_instance(dep_type)
			dependency_instances.append(dep_instance)
		
		# Create instance with dependencies
		instance = metadata.cls(*dependency_instances)
		return instance
	
	def _get_dependency_tree(self, cls: Type) -> Set[Type]:
		"""
		Get all classes in the dependency tree of a given class.
		
		This includes the class itself and all of its transitive dependencies.
		Uses iterative traversal to avoid recursion depth limits.
		
		Args:
			cls: The class to get the dependency tree for
		
		Returns:
			Set of all classes in the dependency tree
		"""
		needed = set()
		to_process = [cls]
		
		while to_process:
			current = to_process.pop()
			
			if current in needed or current not in self._registry:
				continue
			
			needed.add(current)
			metadata = self._registry[current]
			
			# Add dependencies to be processed
			for dep_type in metadata.dependencies:
				if dep_type not in needed:
					to_process.append(dep_type)
		
		return needed
	
	async def _get_or_create_instance_async(self, cls: Type[T]) -> T:
		"""
		Async version: Get an existing instance or create a new one with dependencies.
		
		Behavior depends on the scope:
		- SINGLETON: Returns a cached instance if it exists, creates and caches if not
		- TRANSIENT: Always creates a new instance, never caches
		- SCOPED: Returns a cached instance within the current scope, creates if not in scope
		
		Supports async initialization via __async_init__() hook. If any class in
		the dependency chain requires async initialization, this method must be used.
		
		Thread-safe and async-safe using double-checked locking pattern for singletons.
		
		Args:
			cls: The class to get or create an instance of
		
		Returns:
			An instance of the class
		
		Raises:
			ValueError: If the class is not in the registry
		"""
		if cls not in self._registry:
			raise ValueError(
				f"Class '{cls.__name__}' is not registered. "
				f"Ensure it's decorated with @managed and scan_modules() was called."
			)
		
		metadata = self._registry[cls]
		
		# For singletons, check if instance exists (first check, no lock)
		if metadata.is_singleton():
			# Check strong reference first (primary source of truth)
			if cls in self._singletons:
				self._logger.log_instance_retrieved(cls)
				return self._singletons[cls]
			# Fallback to weak reference in metadata
			existing = metadata.get_instance()
			if existing is not None:
				# Store strong reference to prevent GC
				self._singletons[cls] = existing
				self._logger.log_instance_retrieved(cls)
				return existing
		
		# For scoped, check if instance exists in current scope (ContextVar is thread-safe)
		if metadata.is_scoped():
			scoped_instances = self._scoped_instances.get()
			if cls in scoped_instances:
				self._logger.log_instance_retrieved(cls)
				return scoped_instances[cls]
		
		# For transient, always create a new instance (no caching)
		# For singleton and scoped, acquire lock and double-check before creating
		
		if metadata.is_transient():
			# Transient scope: always create a new instance
			return await self._create_new_instance_async(cls)
		
		# Acquire per-class async lock for thread-safe singleton/scoped creation
		# Use double-checked locking pattern
		if cls not in self._async_instance_locks:
			# Create async lock using thread lock for protection
			with self._lock:
				if cls not in self._async_instance_locks:
					self._async_instance_locks[cls] = asyncio.Lock()
		
		async_lock = self._async_instance_locks[cls]
		
		async with async_lock:
			# Double-check: instance may have been created while waiting for lock
			if metadata.is_singleton():
				# Check strong reference first
				if cls in self._singletons:
					return self._singletons[cls]
				# Fallback to weak reference
				existing = metadata.get_instance()
				if existing is not None:
					self._singletons[cls] = existing
					return existing
			elif metadata.is_scoped():
				scoped_instances = self._scoped_instances.get()
				if cls in scoped_instances:
					return scoped_instances[cls]
			
			# Create the instance
			instance = await self._create_new_instance_async(cls)
			
			# Cache based on scope
			if metadata.is_singleton():
				metadata.set_instance(instance)
				self._singletons[cls] = instance
				self._logger.log_singleton_created(cls)
			elif metadata.is_scoped():
				scoped_instances = self._scoped_instances.get()
				scoped_instances[cls] = instance
				# Call async scope enter hook if defined, otherwise sync hook
				if hasattr(instance, '__di_scope_enter_async__'):
					try:
						await instance.__di_scope_enter_async__()
					except Exception as e:
						# Log error but continue
						import warnings
						warnings.warn(
							f"Error calling __di_scope_enter_async__ on {cls.__name__}: {e}",
							RuntimeWarning
						)
				elif hasattr(instance, '__di_scope_enter__'):
					try:
						instance.__di_scope_enter__()
					except Exception as e:
						# Log error but continue
						import warnings
						warnings.warn(
							f"Error calling __di_scope_enter__ on {cls.__name__}: {e}",
							RuntimeWarning
						)
			
			return instance
	
	async def _create_new_instance_async(self, cls: Type[T]) -> T:
		"""
		Async version: Create a new instance of a class with its dependencies.
		
		This method resolves all dependencies recursively and creates instances
		in the correct order (dependencies first). Supports async initialization.
		
		Args:
			cls: The class to create an instance of
		
		Returns:
			A new instance of the class
		
		Raises:
			RuntimeError: If dependencies cannot be instantiated
		"""
		metadata = self._registry[cls]
		
		# Resolve dependencies (recursively get or create instances based on their scopes)
		dependency_instances = []
		for dep_type in metadata.dependencies:
			dep_instance = await self._get_or_create_instance_async(dep_type)
			dependency_instances.append(dep_instance)
		
		# Create instance with dependencies
		instance = metadata.cls(*dependency_instances)
		
		# Call async initialization if required
		if metadata.is_async():
			await instance.__async_init__()
		
		return instance
	
	def get_registry(self) -> Dict[Type, ClassMetadata]:
		"""
		Get a copy of the current class registry.
		
		Returns:
			Dictionary mapping class types to their metadata
		"""
		return self._registry.copy()
	
	def clear_registry(self) -> None:
		"""
		Clear the registry and all cached singleton instances.
		
		This is primarily useful for testing scenarios where you need
		to reset the DI framework state. Thread-safe operation.
		"""
		with self._lock:
			class_count = len(self._registry)
			singleton_count = len(self._singletons)
			
			# Clear singleton instances  
			for metadata in self._registry.values():
				if metadata.is_singleton():
					metadata.singleton_instance = None
			
			# Clear strong references to singletons
			self._singletons.clear()
			
			# Clear registry
			self._registry.clear()
			self._instance_locks.clear()
			self._async_instance_locks.clear()
			
			self._logger.log_registry_cleared(class_count, singleton_count)
	
	def shutdown(self) -> None:
		"""
		Shut down the DI manager and clean up all resources.
		
		This method:
		1. Calls cleanup hooks on all singleton instances (if they define __di_cleanup__)
		2. Clears all strong references to allow garbage collection
		3. Clears the registry
		
		This is important for long-running applications to prevent memory leaks
		and ensure proper resource cleanup (database connections, file handles, etc.).
		
		Example:
			>>> manager = DIManager()
			>>> try:
			...     manager.scan_modules("myapp")
			...     app = manager.start_application(MyApp)
			...     app.run()
			... finally:
			...     manager.shutdown()  # Ensure cleanup
		"""
		with self._lock:
			cleanup_count = sum(1 for inst in self._singletons.values() if hasattr(inst, '__di_cleanup__'))
			error_count = 0
			
			# Call cleanup hooks on all singleton instances
			for cls, instance in self._singletons.items():
				if hasattr(instance, '__di_cleanup__'):
					try:
						instance.__di_cleanup__()
					except Exception as e:
						error_count += 1
						# Log error but continue cleanup
						import warnings
						warnings.warn(
							f"Error calling __di_cleanup__ on {cls.__name__}: {e}",
							RuntimeWarning
						)
			
			self._logger.log_shutdown(cleanup_count, error_count)
			
			# Clear all references
			self.clear_registry()
	
	async def shutdown_async(self) -> None:
		"""
		Async version: Shut down the DI manager and clean up all resources.
		
		This method:
		1. Calls async cleanup hooks on all singleton instances (if they define __di_cleanup_async__)
		2. Falls back to sync cleanup hooks (__di_cleanup__) for classes without async cleanup
		3. Clears all strong references to allow garbage collection
		4. Clears the registry
		
		This is important for long-running async applications to prevent memory leaks
		and ensure proper resource cleanup (database connections, file handles, etc.).
		
		Example:
			>>> manager = DIManager()
			>>> try:
			...     manager.scan_modules("myapp")
			...     app = await manager.start_application_async(MyApp)
			...     await app.run()
			... finally:
			...     await manager.shutdown_async()  # Ensure cleanup
		"""
		with self._lock:
			async_cleanup_count = sum(
				1 for inst in self._singletons.values() 
				if hasattr(inst, '__di_cleanup_async__')
			)
			sync_cleanup_count = sum(
				1 for inst in self._singletons.values() 
				if hasattr(inst, '__di_cleanup__') and not hasattr(inst, '__di_cleanup_async__')
			)
			error_count = 0
			
			# Call async cleanup hooks first
			for cls, instance in list(self._singletons.items()):
				if hasattr(instance, '__di_cleanup_async__'):
					try:
						await instance.__di_cleanup_async__()
					except Exception as e:
						error_count += 1
						# Log error but continue cleanup
						import warnings
						warnings.warn(
							f"Error calling __di_cleanup_async__ on {cls.__name__}: {e}",
							RuntimeWarning
						)
				elif hasattr(instance, '__di_cleanup__'):
					# Fall back to sync cleanup if no async cleanup
					try:
						instance.__di_cleanup__()
					except Exception as e:
						error_count += 1
						# Log error but continue cleanup
						import warnings
						warnings.warn(
							f"Error calling __di_cleanup__ on {cls.__name__}: {e}",
							RuntimeWarning
						)
			
			self._logger.log_shutdown(async_cleanup_count + sync_cleanup_count, error_count)
			
			# Clear all references
			self.clear_registry()


class ScopeContext:
	"""
	Context manager for managing scoped dependencies.
	
	This class provides a context for SCOPED dependencies, ensuring that
	within a scope, the same instance is reused. When the scope exits,
	the scoped instances are cleared and their lifecycle hooks are called.
	
	Scoped instances can define the following optional lifecycle hooks:
	- __di_scope_enter__(): Called when the instance is first created in the scope
	- __di_scope_exit__(): Called when the scope is exiting (before cleanup)
	- __di_scope_enter_async__(): Async version of enter hook
	- __di_scope_exit_async__(): Async version of exit hook
	"""
	
	def __init__(self, scoped_instances_var: ContextVar[Dict[Type, Any]]) -> None:
		"""
		Initialize the scope context.
		
		Args:
			scoped_instances_var: The ContextVar that holds scoped instances
		"""
		self._scoped_instances_var = scoped_instances_var
		self._token: Optional[Any] = None
	
	def __enter__(self) -> 'ScopeContext':
		"""Enter the scope context."""
		# Create a new dictionary for this scope
		self._token = self._scoped_instances_var.set({})
		return self
	
	def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
		"""Exit the scope context and clear scoped instances."""
		if self._token is not None:
			# Call exit hooks on all scoped instances
			scoped_instances = self._scoped_instances_var.get()
			for cls, instance in scoped_instances.items():
				if hasattr(instance, '__di_scope_exit__'):
					try:
						instance.__di_scope_exit__()
					except Exception as e:
						# Log error but continue cleanup
						import warnings
						warnings.warn(
							f"Error calling __di_scope_exit__ on {cls.__name__}: {e}",
							RuntimeWarning
						)
			
			# Clear the scope
			self._scoped_instances_var.reset(self._token)
	
	async def __aenter__(self) -> 'ScopeContext':
		"""Async enter the scope context."""
		# Create a new dictionary for this scope
		self._token = self._scoped_instances_var.set({})
		return self
	
	async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
		"""Async exit the scope context and clear scoped instances."""
		if self._token is not None:
			# Call async exit hooks on all scoped instances
			scoped_instances = self._scoped_instances_var.get()
			for cls, instance in scoped_instances.items():
				# Prefer async hook if available
				if hasattr(instance, '__di_scope_exit_async__'):
					try:
						await instance.__di_scope_exit_async__()
					except Exception as e:
						# Log error but continue cleanup
						import warnings
						warnings.warn(
							f"Error calling __di_scope_exit_async__ on {cls.__name__}: {e}",
							RuntimeWarning
						)
				elif hasattr(instance, '__di_scope_exit__'):
					# Fallback to sync hook
					try:
						instance.__di_scope_exit__()
					except Exception as e:
						# Log error but continue cleanup
						import warnings
						warnings.warn(
							f"Error calling __di_scope_exit__ on {cls.__name__}: {e}",
							RuntimeWarning
						)
			
			# Clear the scope
			self._scoped_instances_var.reset(self._token)
