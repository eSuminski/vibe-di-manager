"""
Configuration for the DI framework.

This module provides configuration options for controlling framework behavior,
including debug mode, logging, and error verbosity.
"""

from dataclasses import dataclass
from typing import Optional
import os


@dataclass
class DIConfig:
	"""
	Configuration for DI framework behavior.
	
	Attributes:
		debug_mode: If True, provides detailed error messages and stack traces.
			If False, provides generic error messages for security.
		enable_logging: Whether to enable security and operational logging
		log_security: Whether to log security-sensitive operations
		log_scanning: Whether to log module scanning operations
		log_instantiation: Whether to log instance creation (can be verbose)
		strict_validation: Whether to perform strict type validation
		allow_builtin_types: Whether to allow primitive types as dependencies (not recommended)
	"""
	
	debug_mode: bool = True  # Default to True for development
	enable_logging: bool = False
	log_security: bool = True
	log_scanning: bool = True
	log_instantiation: bool = False  # Can be very verbose
	strict_validation: bool = True
	allow_builtin_types: bool = False  # Security: don't allow primitives
	
	@classmethod
	def from_environment(cls) -> 'DIConfig':
		"""
		Create configuration from environment variables.
		
		Environment variables:
		- DI_DEBUG: Set to '1', 'true', or 'yes' to enable debug mode
		- DI_LOGGING: Set to '1', 'true', or 'yes' to enable logging
		- DI_LOG_SECURITY: Set to '0', 'false', or 'no' to disable
		- DI_LOG_SCANNING: Set to '0', 'false', or 'no' to disable
		- DI_LOG_INSTANTIATION: Set to '1', 'true', or 'yes' to enable
		
		Returns:
			DIConfig instance configured from environment
		
		Example:
			>>> import os
			>>> os.environ['DI_DEBUG'] = '0'
			>>> config = DIConfig.from_environment()
			>>> config.debug_mode
			False
		"""
		def parse_bool(value: Optional[str], default: bool) -> bool:
			if value is None:
				return default
			return value.lower() in ('1', 'true', 'yes', 'on')
		
		return cls(
			debug_mode=parse_bool(os.environ.get('DI_DEBUG'), True),
			enable_logging=parse_bool(os.environ.get('DI_LOGGING'), False),
			log_security=parse_bool(os.environ.get('DI_LOG_SECURITY'), True),
			log_scanning=parse_bool(os.environ.get('DI_LOG_SCANNING'), True),
			log_instantiation=parse_bool(os.environ.get('DI_LOG_INSTANTIATION'), False),
		)
	
	@classmethod
	def production(cls) -> 'DIConfig':
		"""
		Create a production-ready configuration.
		
		Production mode:
		- Debug mode disabled (generic error messages)
		- Logging enabled
		- Security logging enabled
		- Scan logging enabled
		- Instantiation logging disabled (too verbose)
		
		Returns:
			DIConfig instance optimized for production
		
		Example:
			>>> config = DIConfig.production()
			>>> config.debug_mode
			False
		"""
		return cls(
			debug_mode=False,
			enable_logging=True,
			log_security=True,
			log_scanning=True,
			log_instantiation=False,
			strict_validation=True,
			allow_builtin_types=False,
		)
	
	@classmethod
	def development(cls) -> 'DIConfig':
		"""
		Create a development-oriented configuration.
		
		Development mode:
		- Debug mode enabled (detailed error messages)
		- Logging disabled by default (less noise)
		- All validations enabled
		
		Returns:
			DIConfig instance optimized for development
		
		Example:
			>>> config = DIConfig.development()
			>>> config.debug_mode
			True
		"""
		return cls(
			debug_mode=True,
			enable_logging=False,
			log_security=True,
			log_scanning=False,
			log_instantiation=False,
			strict_validation=True,
			allow_builtin_types=False,
		)


# Global configuration instance
_config = DIConfig.development()


def get_config() -> DIConfig:
	"""
	Get the global DI framework configuration.
	
	Returns:
		The current global DIConfig instance
	"""
	return _config


def set_config(config: DIConfig) -> None:
	"""
	Set the global DI framework configuration.
	
	Args:
		config: The new configuration to use
	
	Example:
		>>> from di_manager.config import set_config, DIConfig
		>>> set_config(DIConfig.production())
	"""
	global _config
	_config = config


def configure_for_production() -> DIConfig:
	"""
	Configure the framework for production use.
	
	This is a convenience function that sets production-appropriate
	defaults and returns the configuration.
	
	Returns:
		The production DIConfig instance
	
	Example:
		>>> from di_manager import configure_for_production
		>>> configure_for_production()
	"""
	config = DIConfig.production()
	set_config(config)
	
	# Also configure logging
	from .logging import configure_logging
	import logging
	configure_logging(
		enabled=True,
		log_security=True,
		log_scanning=True,
		log_instantiation=False,
		level=logging.WARNING  # Only warnings and errors in production
	)
	
	return config


def configure_for_development() -> DIConfig:
	"""
	Configure the framework for development use.
	
	This is a convenience function that sets development-appropriate
	defaults and returns the configuration.
	
	Returns:
		The development DIConfig instance
	
	Example:
		>>> from di_manager import configure_for_development
		>>> configure_for_development()
	"""
	config = DIConfig.development()
	set_config(config)
	return config
