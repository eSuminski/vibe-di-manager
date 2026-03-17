"""
Security and operational logging for the DI framework.

This module provides logging functionality to track security-sensitive
operations and aid in debugging and auditing.
"""

import logging
from typing import Type, Optional, List, Set
from enum import Enum


class LogLevel(Enum):
	"""Log levels for DI framework operations."""
	
	DEBUG = "debug"
	INFO = "info"
	WARNING = "warning"
	ERROR = "error"
	SECURITY = "security"


class DILogger:
	"""
	Logger for DI framework operations.
	
	Provides structured logging for security-sensitive operations including
	module scanning, instance creation, and registry modifications.
	
	Example:
		>>> logger = DILogger(enabled=True, log_security=True)
		>>> logger.log_module_scanned("myapp.services", 5)
		>>> logger.log_singleton_created(MyService)
	"""
	
	def __init__(
		self,
		enabled: bool = True,
		log_security: bool = True,
		log_scanning: bool = True,
		log_instantiation: bool = True,
		logger_name: str = "di_manager"
	) -> None:
		"""
		Initialize the DI logger.
		
		Args:
			enabled: Whether logging is enabled
			log_security: Whether to log security-sensitive operations
			log_scanning: Whether to log module scanning operations
			log_instantiation: Whether to log instance creation
			logger_name: Name of the Python logger to use
		"""
		self.enabled = enabled
		self.log_security = log_security
		self.log_scanning = log_scanning
		self.log_instantiation = log_instantiation
		self._logger = logging.getLogger(logger_name)
		
		# Track statistics
		self._scanned_modules: Set[str] = set()
		self._created_singletons: Set[Type] = set()
		self._security_event_count: int = 0
	
	def log_module_scanned(self, module_name: str, class_count: int) -> None:
		"""
		Log that a module was scanned for managed classes.
		
		Args:
			module_name: Name of the scanned module
			class_count: Number of managed classes found
		"""
		if not self.enabled or not self.log_scanning:
			return
		
		self._scanned_modules.add(module_name)
		self._logger.info(
			f"[SCAN] Module '{module_name}' scanned, found {class_count} managed class(es)"
		)
	
	def log_package_scan_started(
		self,
		package_name: str,
		max_modules: int,
		max_depth: int,
		timeout: float
	) -> None:
		"""
		Log the start of a package scan operation.
		
		Args:
			package_name: Name of the package being scanned
			max_modules: Maximum modules limit
			max_depth: Maximum depth limit
			timeout: Timeout in seconds
		"""
		if not self.enabled or not self.log_scanning:
			return
		
		self._logger.info(
			f"[SCAN] Starting recursive scan of package '{package_name}' "
			f"(max_modules={max_modules}, max_depth={max_depth}, timeout={timeout}s)"
		)
	
	def log_package_scan_completed(
		self,
		package_name: str,
		modules_scanned: int,
		classes_found: int,
		elapsed_time: float
	) -> None:
		"""
		Log the completion of a package scan operation.
		
		Args:
			package_name: Name of the package scanned
			modules_scanned: Number of modules scanned
			classes_found: Number of managed classes found
			elapsed_time: Time taken in seconds
		"""
		if not self.enabled or not self.log_scanning:
			return
		
		self._logger.info(
			f"[SCAN] Completed scan of package '{package_name}': "
			f"{modules_scanned} module(s), {classes_found} class(es), {elapsed_time:.2f}s"
		)
	
	def log_singleton_created(self, cls: Type) -> None:
		"""
		Log that a singleton instance was created.
		
		Args:
			cls: The class that was instantiated
		"""
		if not self.enabled or not self.log_instantiation:
			return
		
		self._created_singletons.add(cls)
		self._logger.debug(
			f"[INSTANCE] Created singleton instance of '{cls.__name__}'"
		)
	
	def log_instance_retrieved(self, cls: Type) -> None:
		"""
		Log that a cached singleton instance was retrieved.
		
		Args:
			cls: The class whose instance was retrieved
		"""
		if not self.enabled or not self.log_instantiation:
			return
		
		self._logger.debug(
			f"[INSTANCE] Retrieved cached singleton instance of '{cls.__name__}'"
		)
	
	def log_registry_cleared(self, class_count: int, singleton_count: int) -> None:
		"""
		Log that the registry was cleared.
		
		Args:
			class_count: Number of classes in registry
			singleton_count: Number of singleton instances
		"""
		if not self.enabled:
			return
		
		self._logger.info(
			f"[REGISTRY] Cleared registry: {class_count} class(es), "
			f"{singleton_count} singleton(s)"
		)
	
	def log_shutdown(self, cleanup_count: int, error_count: int) -> None:
		"""
		Log that the DI manager is shutting down.
		
		Args:
			cleanup_count: Number of instances with cleanup hooks
			error_count: Number of cleanup errors
		"""
		if not self.enabled:
			return
		
		self._logger.info(
			f"[SHUTDOWN] DI manager shutdown: {cleanup_count} cleanup hook(s), "
			f"{error_count} error(s)"
		)
	
	def log_security_event(self, event: str, details: str) -> None:
		"""
		Log a security-related event.
		
		Args:
			event: Name of the security event
			details: Additional details about the event
		"""
		# Always track the event, even if logging is disabled
		self._security_event_count += 1
		
		if not self.enabled or not self.log_security:
			return
		
		self._logger.warning(f"[SECURITY] {event}: {details}")
	
	def log_validation_error(self, cls: Type, param_name: str, reason: str) -> None:
		"""
		Log a validation error during decoration.
		
		Args:
			cls: The class being validated
			param_name: The parameter that failed validation
			reason: Reason for validation failure
		"""
		if not self.enabled or not self.log_security:
			return
		
		self._logger.warning(
			f"[VALIDATION] Class '{cls.__name__}' parameter '{param_name}' "
			f"failed validation: {reason}"
		)
	
	def log_resource_limit_exceeded(self, limit_type: str, limit_value: int) -> None:
		"""
		Log that a resource limit was exceeded.
		
		Args:
			limit_type: Type of limit exceeded (e.g., 'max_modules', 'timeout')
			limit_value: The limit value that was exceeded
		"""
		# Always track the event, even if logging is disabled
		self._security_event_count += 1
		
		if not self.enabled or not self.log_security:
			return
		
		self._logger.error(
			f"[LIMIT] Resource limit exceeded: {limit_type}={limit_value}"
		)
	
	def get_statistics(self) -> dict:
		"""
		Get logging statistics.
		
		Returns:
			Dictionary with statistics about logged operations
		"""
		return {
			"modules_scanned": len(self._scanned_modules),
			"singletons_created": len(self._created_singletons),
			"security_events": self._security_event_count,
			"scanned_modules": sorted(list(self._scanned_modules)),
			"singleton_classes": [cls.__name__ for cls in self._created_singletons]
		}
	
	def reset_statistics(self) -> None:
		"""Reset logging statistics."""
		self._scanned_modules.clear()
		self._created_singletons.clear()
		self._security_event_count = 0


# Global default logger instance
_default_logger = DILogger(enabled=False)


def get_logger() -> DILogger:
	"""
	Get the global DI logger instance.
	
	Returns:
		The global DILogger instance
	"""
	return _default_logger


def configure_logging(
	enabled: bool = True,
	log_security: bool = True,
	log_scanning: bool = True,
	log_instantiation: bool = False,  # Can be verbose
	level: int = logging.INFO
) -> DILogger:
	"""
	Configure the global DI logger.
	
	Args:
		enabled: Whether logging is enabled
		log_security: Whether to log security-sensitive operations
		log_scanning: Whether to log module scanning operations
		log_instantiation: Whether to log instance creation (can be verbose)
		level: Python logging level
	
	Returns:
		The configured DILogger instance
	
	Example:
		>>> from di_manager.logging import configure_logging
		>>> import logging
		>>> configure_logging(enabled=True, level=logging.DEBUG)
	"""
	global _default_logger
	
	_default_logger = DILogger(
		enabled=enabled,
		log_security=log_security,
		log_scanning=log_scanning,
		log_instantiation=log_instantiation
	)
	
	# Configure Python logging
	logging.basicConfig(
		level=level,
		format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
	)
	
	return _default_logger
