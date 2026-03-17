"""
Module scanning for auto-discovery of managed classes.

This module provides functionality to scan Python modules and automatically
discover classes decorated with @managed.
"""

import importlib
import inspect
import os
import pkgutil
import sys
import time
from dataclasses import dataclass
from typing import List, Type, Dict, Set
from .metadata import ClassMetadata
from .decorators import is_managed, get_metadata
from .exceptions import DuplicateRegistrationError
from .logging import get_logger


@dataclass
class ScanConfig:
	"""
	Configuration for module scanning operations.
	
	Provides limits to prevent resource exhaustion attacks and
	accidental scanning of large directory trees.
	
	Attributes:
		max_depth: Maximum nesting depth for recursive package scanning
		max_modules: Maximum number of modules to scan in one operation
		timeout_seconds: Maximum time allowed for scanning operations (0 = no timeout)
		allowed_modules: Optional set of module names that are allowed to be scanned.
			If provided, only these modules (and their submodules) will be scanned.
			Provides security against scanning untrusted code.
	"""
	max_depth: int = 50
	max_modules: int = 10000
	timeout_seconds: float = 300.0  # 5 minutes
	allowed_modules: Set[str] = None  # None = allow all
	
	def is_module_allowed(self, module_name: str) -> bool:
		"""
		Check if a module is allowed to be scanned.
		
		Args:
			module_name: Full name of the module to check
		
		Returns:
			True if the module is allowed, False otherwise
		"""
		if self.allowed_modules is None:
			return True  # No allowlist means everything is allowed
		
		# Check if module itself is in the allowlist
		if module_name in self.allowed_modules:
			return True
		
		# Check if any parent package is in the allowlist
		# E.g., if "myapp" is allowed, "myapp.services" should also be allowed
		for allowed in self.allowed_modules:
			if module_name.startswith(allowed + '.'):
				return True
		
		return False


# Directories to skip during package scanning
# These are common virtual environment, build, and metadata directories
_EXCLUDED_DIRS: Set[str] = {
	# Virtual environments
	'venv', '.venv', 'env', '.env', 'virtualenv', 'ENV',
	# Build and distribution
	'build', 'dist', '.eggs', '*.egg-info', '__pycache__',
	# Testing and tooling
	'.tox', '.pytest_cache', '.mypy_cache', '.coverage',
	# Version control
	'.git', '.svn', '.hg',
	# IDEs
	'.vscode', '.idea', '.vs',
	# Other
	'node_modules', 'site-packages',
}


class ModuleScanner:
	"""
	Scans Python modules to discover classes decorated with @managed.
	
	The scanner imports specified modules and inspects them for classes
	that have DI metadata attached by the @managed decorator.
	"""
	
	def __init__(self) -> None:
		"""Initialize the module scanner."""
		self._logger = get_logger()
	
	def _should_exclude_path(self, path: str) -> bool:
		"""
		Check if a path should be excluded from scanning.
		
		This prevents scanning virtual environments, build directories,
		and other non-application code.
		
		Args:
			path: File system path to check
		
		Returns:
			True if the path should be excluded, False otherwise
		"""
		# Normalize path and handle both / and \ separators
		normalized = os.path.normpath(path)
		# Split on both separators to handle cross-platform paths
		path_parts = normalized.replace('\\', '/').split('/')
		
		# Check if any part of the path matches excluded directories
		for part in path_parts:
			if part in _EXCLUDED_DIRS:
				return True
			# Also check for .egg-info pattern (ends with .egg-info)
			if part.endswith('.egg-info'):
				return True
		
		return False
	
	def scan_modules(self, *module_names: str, config: ScanConfig = None) -> Dict[Type, ClassMetadata]:
		"""
		Scan the specified modules for managed classes.
		
		This method imports each module and searches for classes decorated
		with @managed. It collects their metadata and returns a registry
		mapping class types to their metadata.
		
		Args:
			*module_names: Variable number of module names to scan
				(e.g., "myapp.services", "myapp.repositories")
			config: Optional configuration for scanning limits and allowlists
		
		Returns:
			Dictionary mapping class types to their ClassMetadata
		
		Raises:
			ImportError: If a module cannot be imported
			DuplicateRegistrationError: If the same class is found multiple times
		
		Example:
			>>> scanner = ModuleScanner()
			>>> registry = scanner.scan_modules("myapp.services", "myapp.models")
			>>> # With allowlist
			>>> config = ScanConfig(allowed_modules={"myapp", "mylib"})
			>>> registry = scanner.scan_modules("myapp.services", config=config)
		"""
		if config is None:
			config = ScanConfig()
		
		registry: Dict[Type, ClassMetadata] = {}
		
		for module_name in module_names:
			# Check if module is allowed
			if not config.is_module_allowed(module_name):
				self._logger.log_security_event(
					"Module Blocked",
					f"Module '{module_name}' not in allowlist, skipping scan"
				)
				continue
			
			discovered = self._scan_single_module(module_name)
			
			# Log the scan
			self._logger.log_module_scanned(module_name, len(discovered))
			
			# Check for duplicates before adding to registry
			for cls, metadata in discovered.items():
				if cls in registry:
					raise DuplicateRegistrationError(cls)
				registry[cls] = metadata
		
		return registry
	
	def _scan_single_module(self, module_name: str) -> Dict[Type, ClassMetadata]:
		"""
		Scan a single module for managed classes.
		
		Args:
			module_name: Name of the module to scan
		
		Returns:
			Dictionary mapping class types to their ClassMetadata
		
		Raises:
			ImportError: If the module cannot be imported
		"""
		try:
			# Import the module
			module = importlib.import_module(module_name)
		except ImportError as e:
			raise ImportError(
				f"Failed to import module '{module_name}': {e}"
			) from e
		
		registry: Dict[Type, ClassMetadata] = {}
		
		# Inspect all members of the module
		for name, obj in inspect.getmembers(module):
			# Check if it's a class
			if not inspect.isclass(obj):
				continue
			
			# Skip classes not defined in this module (avoid importing external classes)
			if obj.__module__ != module_name:
				continue
			
			# Check if it's a managed class
			if is_managed(obj):
				metadata = get_metadata(obj)
				registry[obj] = metadata
		
		return registry
	
	def scan_module_recursive(
		self, 
		package_name: str,
		config: ScanConfig = None
	) -> Dict[Type, ClassMetadata]:
		"""
		Recursively scan a package and all its submodules.
		
		This method walks through a package and all its subpackages,
		scanning each Python module for @managed classes.
		
		Args:
			package_name: Name of the package to scan recursively
			config: Optional configuration for scan limits (uses defaults if not provided)
		
		Returns:
			Dictionary mapping class types to their ClassMetadata
		
		Raises:
			ImportError: If the package cannot be imported
			DuplicateRegistrationError: If the same class is found multiple times
			TimeoutError: If scanning exceeds the configured timeout
			ValueError: If scanning exceeds max_modules or max_depth limits
		
		Example:
			>>> scanner = ModuleScanner()
			>>> registry = scanner.scan_module_recursive("myapp")
			>>> # With custom limits
			>>> config = ScanConfig(max_modules=100, timeout_seconds=60)
			>>> registry = scanner.scan_module_recursive("myapp", config)
		"""
		if config is None:
			config = ScanConfig()
		
		# Check if the package itself is allowed
		if not config.is_module_allowed(package_name):
			self._logger.log_security_event(
				"Package Blocked",
				f"Package '{package_name}' not in allowlist"
			)
			return {}  # Return empty registry
		
		start_time = time.time()
		modules_scanned = 0
		
		# Log scan start
		self._logger.log_package_scan_started(
			package_name,
			config.max_modules,
			config.max_depth,
			config.timeout_seconds
		)
		
		try:
			# Import the package
			package = importlib.import_module(package_name)
		except ImportError as e:
			raise ImportError(
				f"Failed to import package '{package_name}': {e}"
			) from e
		
		registry: Dict[Type, ClassMetadata] = {}
		
		# Get the package path
		if not hasattr(package, '__path__'):
			# It's a module, not a package - just scan it directly
			return self._scan_single_module(package_name)
		
		# First, scan the package's __init__.py itself
		discovered = self._scan_single_module(package_name)
		modules_scanned += 1
		for cls, metadata in discovered.items():
			if cls in registry:
				raise DuplicateRegistrationError(cls)
			registry[cls] = metadata
		
		# Walk through all submodules in the package
		for importer, modname, ispkg in pkgutil.walk_packages(
			path=package.__path__,
			prefix=package.__name__ + '.',
			onerror=lambda x: None  # Ignore errors in submodules
		):
			# Check if module is allowed by allowlist
			if not config.is_module_allowed(modname):
				self._logger.log_security_event(
					"Module Blocked in Recursive Scan",
					f"Module '{modname}' not in allowlist, skipping"
				)
				continue
			
			# Check timeout
			if config.timeout_seconds > 0:
				elapsed = time.time() - start_time
				if elapsed > config.timeout_seconds:
					self._logger.log_resource_limit_exceeded('timeout', config.timeout_seconds)
					raise TimeoutError(
						f"Scan timeout exceeded: {config.timeout_seconds} seconds"
					)
			
			# Check module count limit
			if modules_scanned >= config.max_modules:
				self._logger.log_resource_limit_exceeded('max_modules', config.max_modules)
				raise ValueError(
					f"Module count limit exceeded: {config.max_modules}"
				)
			
			# Check depth limit
			depth = modname.count('.')
			if depth > config.max_depth:
				continue  # Skip modules that are too deep
			
			# Check if this module path should be excluded
			# Extract the relative module path parts
			module_parts = modname.split('.')
			
			# Check if any part matches excluded directories
			should_skip = False
			for part in module_parts:
				if part in _EXCLUDED_DIRS or part.endswith('.egg-info'):
					should_skip = True
					break
			
			if should_skip:
				continue
			
			# Also check the actual file path if available
			if hasattr(importer, 'path') and self._should_exclude_path(importer.path):
				continue
			
			try:
				discovered = self._scan_single_module(modname)
				modules_scanned += 1
				
				# Check for duplicates before adding to registry
				for cls, metadata in discovered.items():
					if cls in registry:
						raise DuplicateRegistrationError(cls)
					registry[cls] = metadata
			except ImportError:
				# Skip modules that fail to import
				continue
		
		# Log scan completion
		elapsed = time.time() - start_time
		self._logger.log_package_scan_completed(
			package_name,
			modules_scanned,
			len(registry),
			elapsed
		)
		
		return registry
		
