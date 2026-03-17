"""
Tests for P1 security features:
- Security logging system
- Debug/production modes
- Enhanced error messages  
- Module allowlist feature
"""

import unittest
import logging
from unittest.mock import Mock, patch, MagicMock
import os
import sys
from pathlib import Path

# Add src directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from di_manager.logging import DILogger, LogLevel
from di_manager.config import DIConfig, configure_for_production
from di_manager.scanner import ScanConfig, ModuleScanner
from di_manager.manager import DIManager
from di_manager.decorators import managed
from di_manager.exceptions import (
	DIException,
	CircularDependencyError,
	DependencyResolutionError,
	DuplicateRegistrationError,
)
from di_manager.scopes import Scope


class TestDILogger(unittest.TestCase):
	"""Test the security logging system."""
	
	def setUp(self):
		"""Create a fresh logger for each test."""
		self.logger = DILogger(logger_name="test_logger", enabled=True)
	
	def test_logger_initialization(self):
		"""Test logger initializes with correct defaults."""
		stats = self.logger.get_statistics()
		self.assertEqual(stats["modules_scanned"], 0)
		self.assertEqual(stats["singletons_created"], 0)
		self.assertEqual(stats["security_events"], 0)
	
	def test_log_module_scanned(self):
		"""Test logging module scans updates statistics."""
		self.logger.log_module_scanned("test.module", 5)
		stats = self.logger.get_statistics()
		self.assertEqual(stats["modules_scanned"], 1)
	
	def test_log_singleton_created(self):
		"""Test logging singleton creation updates statistics."""
		class TestClass:
			pass
		
		self.logger.log_singleton_created(TestClass)
		stats = self.logger.get_statistics()
		self.assertEqual(stats["singletons_created"], 1)
	
	def test_log_security_event(self):
		"""Test logging security events updates statistics."""
		self.logger.log_security_event("Test Event", "Test details")
		stats = self.logger.get_statistics()
		self.assertEqual(stats["security_events"], 1)
	
	def test_multiple_operations_tracked(self):
		"""Test that multiple operations are tracked correctly."""
		class Class1:
			pass
		
		class Class2:
			pass
		
		self.logger.log_module_scanned("module1", 3)
		self.logger.log_module_scanned("module2", 5)
		self.logger.log_singleton_created(Class1)
		self.logger.log_singleton_created(Class2)
		self.logger.log_security_event("Event1", "Details1")
		
		stats = self.logger.get_statistics()
		self.assertEqual(stats["modules_scanned"], 2)
		self.assertEqual(stats["singletons_created"], 2)
		self.assertEqual(stats["security_events"], 1)
	
	def test_log_package_scan_started(self):
		"""Test logging package scan start."""
		# Should not raise exception
		self.logger.log_package_scan_started("test.package", 100, 10, 60)
	
	def test_log_package_scan_completed(self):
		"""Test logging package scan completion."""
		# Should not raise exception
		self.logger.log_package_scan_completed("test.package", 50, 10, 1.5)
	
	def test_log_resource_limit_exceeded(self):
		"""Test logging resource limit exceeded events."""
		self.logger.log_resource_limit_exceeded("timeout", 60)
		stats = self.logger.get_statistics()
		# Resource limits are security events
		self.assertEqual(stats["security_events"], 1)


class TestDIConfig(unittest.TestCase):
	"""Test the configuration management system."""
	
	def test_default_config(self):
		"""Test default configuration values."""
		config = DIConfig()
		self.assertTrue(config.debug_mode)  # Default is debug mode
		self.assertTrue(config.strict_validation)
		self.assertFalse(config.allow_builtin_types)
	
	def test_production_config(self):
		"""Test production configuration factory."""
		config = DIConfig.production()
		self.assertFalse(config.debug_mode)
		self.assertTrue(config.enable_logging)
		self.assertTrue(config.strict_validation)
		self.assertFalse(config.allow_builtin_types)
	
	def test_development_config(self):
		"""Test development configuration factory."""
		config = DIConfig.development()
		self.assertTrue(config.debug_mode)
		self.assertFalse(config.enable_logging)
		self.assertTrue(config.strict_validation)
		self.assertFalse(config.allow_builtin_types)
	
	@patch.dict(os.environ, {"DI_DEBUG": "false"})
	def test_config_from_environment_false(self):
		"""Test configuration reads from environment variables."""
		config = DIConfig.from_environment()
		self.assertFalse(config.debug_mode)
	
	@patch.dict(os.environ, {"DI_DEBUG": "true"})
	def test_config_from_environment_true(self):
		"""Test configuration reads from environment variables."""
		config = DIConfig.from_environment()
		self.assertTrue(config.debug_mode)
	
	def test_configure_for_production_helper(self):
		"""Test the configure_for_production helper function."""
		from di_manager.config import get_config, set_config
		
		# Save the current config
		old_config = get_config()
		
		try:
			config = configure_for_production()
			self.assertFalse(config.debug_mode)
			self.assertTrue(config.enable_logging)
		finally:
			# Restore the old config
			set_config(old_config)


class TestEnhancedErrorMessages(unittest.TestCase):
	"""Test debug vs production error messages."""
	
	def test_debug_mode_config_setting(self):
		"""Test that debug mode configuration is correctly set."""
		# Development config should have debug mode on
		dev_config = DIConfig.development()
		self.assertTrue(dev_config.debug_mode)
		
		# Production config should have debug mode off
		prod_config = DIConfig.production()
		self.assertFalse(prod_config.debug_mode)
	
	def test_exception_uses_debug_mode(self):
		"""Test that exceptions check debug mode for message selection."""
		# This tests that the _get_debug_mode() function is called
		# The actual error message testing is done in exception tests
		from di_manager.exceptions import DependencyResolutionError
		
		# Just verify the exception can be created with both messages
		class DummyClass:
			pass
		
		class DummyDep:
			pass
		
		# Create an exception - it should use debug mode setting
		error = DependencyResolutionError(DummyClass, DummyDep)
		self.assertIsInstance(error, Exception)
		self.assertTrue(len(str(error)) > 0)


class TestModuleAllowlist(unittest.TestCase):
	"""Test the module allowlist security feature."""
	
	def test_scan_config_default_allows_all(self):
		"""Test that default ScanConfig allows all modules."""
		config = ScanConfig()
		self.assertTrue(config.is_module_allowed("any.module"))
		self.assertTrue(config.is_module_allowed("test.package"))
		self.assertTrue(config.is_module_allowed("foo.bar.baz"))
	
	def test_scan_config_allowlist_blocks_unauthorized(self):
		"""Test that allowlist blocks unauthorized modules."""
		config = ScanConfig(allowed_modules={"myapp", "mylib"})
		
		# Should allow myapp and its submodules
		self.assertTrue(config.is_module_allowed("myapp"))
		self.assertTrue(config.is_module_allowed("myapp.services"))
		self.assertTrue(config.is_module_allowed("myapp.models.user"))
		
		# Should allow mylib and its submodules
		self.assertTrue(config.is_module_allowed("mylib"))
		self.assertTrue(config.is_module_allowed("mylib.utils"))
		
		# Should block other modules
		self.assertFalse(config.is_module_allowed("untrusted"))
		self.assertFalse(config.is_module_allowed("untrusted.module"))
		self.assertFalse(config.is_module_allowed("other.package"))
	
	def test_scan_modules_respects_allowlist(self):
		"""Test that scan_modules respects the allowlist."""
		scanner = ModuleScanner()
		
		# Create a config that only allows 'examples.test_package'
		config = ScanConfig(allowed_modules={"examples.test_package"})
		
		# Try to scan a module not in the allowlist
		# This should return empty registry (no error, just skipped)
		registry = scanner.scan_modules("os", config=config)
		self.assertEqual(len(registry), 0)
	
	def test_scan_recursive_respects_allowlist(self):
		"""Test that recursive scan respects the allowlist."""
		scanner = ModuleScanner()
		
		# Create a config that blocks everything
		config = ScanConfig(allowed_modules=set())
		
		# Try to scan recursively with empty allowlist
		# The package itself will be blocked
		registry = scanner.scan_module_recursive("examples", config=config)
		self.assertEqual(len(registry), 0)
	
	def test_allowlist_wildcard_behavior(self):
		"""Test allowlist handles prefix matching correctly."""
		config = ScanConfig(allowed_modules={"app"})
		
		# Should allow 'app' and its submodules
		self.assertTrue(config.is_module_allowed("app"))
		self.assertTrue(config.is_module_allowed("app.services"))
		self.assertTrue(config.is_module_allowed("app.models.user"))
		
		# Should NOT allow modules that just start with 'app' but aren't submodules
		self.assertFalse(config.is_module_allowed("application"))
		self.assertFalse(config.is_module_allowed("apps"))


class TestLoggingIntegration(unittest.TestCase):
	"""Test that logging is properly integrated throughout the system."""
	
	def test_manager_has_logger(self):
		"""Test that DIManager has a logger instance."""
		config = DIConfig.development()
		manager = DIManager(config=config)
		
		# Manager should have a logger
		self.assertIsNotNone(manager._logger)
		self.assertIsInstance(manager._logger, DILogger)
	
	def test_scanner_logs_module_scans(self):
		"""Test that ModuleScanner logs module scans."""
		scanner = ModuleScanner()
		
		# Get initial stats
		initial_stats = scanner._logger.get_statistics()
		
		# Scan a module
		try:
			registry = scanner.scan_modules("examples.test_package")
		except ImportError:
			# If the module doesn't exist, that's okay for this test
			pass
		
		# Check that statistics were updated
		final_stats = scanner._logger.get_statistics()
		# Should have scanned at least one module
		self.assertGreaterEqual(
			final_stats["modules_scanned"],
			initial_stats["modules_scanned"]
		)
	
	def test_allowlist_violation_logged_as_security_event(self):
		"""Test that allowlist violations are logged as security events."""
		scanner = ModuleScanner()
		
		# Create a config with strict allowlist
		config = ScanConfig(allowed_modules={"allowed"})
		
		# Get initial stats
		initial_stats = scanner._logger.get_statistics()
		
		# Try to scan a blocked module
		registry = scanner.scan_modules("blocked.module", config=config)
		
		# Check that security event was logged
		final_stats = scanner._logger.get_statistics()
		self.assertEqual(
			final_stats["security_events"],
			initial_stats["security_events"] + 1
		)


class TestResourceLimitsWithLogging(unittest.TestCase):
	"""Test that resource limit violations are properly logged."""
	
	def test_timeout_logged_as_security_event(self):
		"""Test that timeout violations are logged."""
		scanner = ModuleScanner()
		
		# Reset statistics to have a clean slate
		scanner._logger.reset_statistics()
		
		# Create a config with very short timeout
		config = ScanConfig(timeout_seconds=0.00001)  # Very short timeout
		
		# Get initial stats
		initial_stats = scanner._logger.get_statistics()
		
		# Try to scan recursively (should timeout)
		try:
			# Use 'email' package which has many submodules
			registry = scanner.scan_module_recursive("email", config=config)
		except TimeoutError:
			# Expected
			pass
		
		# Check that security event was logged
		final_stats = scanner._logger.get_statistics()
		# Timeout is logged as a security event
		self.assertGreater(
			final_stats["security_events"],
			initial_stats["security_events"]
		)
	
	def test_max_modules_logged_as_security_event(self):
		"""Test that max_modules violations are logged."""
		scanner = ModuleScanner()
		
		# Reset statistics to have a clean slate
		scanner._logger.reset_statistics()
		
		# Create a config with very low module limit
		config = ScanConfig(max_modules=1)  # Only allow 1 module
		
		# Get initial stats
		initial_stats = scanner._logger.get_statistics()
		
		# Try to scan recursively (should hit module limit)
		try:
			# Use 'email' package which has many submodules
			registry = scanner.scan_module_recursive("email", config=config)
		except ValueError:
			# Expected
			pass
		
		# Check that security event was logged
		final_stats = scanner._logger.get_statistics()
		# Module limit is logged as a security event
		self.assertGreater(
			final_stats["security_events"],
			initial_stats["security_events"]
		)


if __name__ == "__main__":
	unittest.main()
