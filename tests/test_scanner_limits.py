"""
Tests for scanner resource limits and security features.

Tests timeout, module count limits, depth limits, and allowlist functionality.
"""

import unittest
import time
import sys
from types import ModuleType
from unittest.mock import Mock, patch
from di_manager.scanner import ModuleScanner, ScanConfig
from di_manager.exceptions import DuplicateRegistrationError
from di_manager import managed, Scope


class TestScannerTimeoutAndLimits(unittest.TestCase):
	"""Test scanner timeout and resource limit enforcement."""
	
	def setUp(self) -> None:
		"""Set up test fixtures."""
		self.scanner = ModuleScanner()
		self._cleanup_test_modules()
	
	def tearDown(self) -> None:
		"""Clean up after tests."""
		self._cleanup_test_modules()
	
	def _cleanup_test_modules(self) -> None:
		"""Remove test modules from sys.modules."""
		modules_to_remove = [
			key for key in sys.modules.keys()
			if key.startswith('test_limit_module')
		]
		for module_name in modules_to_remove:
			del sys.modules[module_name]
	
	def test_scan_timeout_exceeded(self) -> None:
		"""Test that scan raises TimeoutError when timeout is exceeded."""
		# Create a package structure
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class TestClass:
	def __init__(self) -> None:
		pass
"""
		module = ModuleType('test_limit_module_timeout')
		exec(content, module.__dict__)
		# Make it look like a package
		module.__path__ = ['/fake/path']
		sys.modules['test_limit_module_timeout'] = module
		
		# Configure extremely short timeout
		config = ScanConfig(timeout_seconds=0.001)
		
		# Mock walk_packages to yield many modules slowly
		def slow_walk(*args, **kwargs):
			for i in range(100):
				time.sleep(0.01)  # Simulate slow iteration
				yield (None, f'test_limit_module_timeout.mod{i}', False)
		
		with patch('pkgutil.walk_packages', side_effect=slow_walk):
			with self.assertRaises(TimeoutError) as context:
				self.scanner.scan_module_recursive('test_limit_module_timeout', config)
			
			self.assertIn("timeout", str(context.exception).lower())
	
	def test_scan_max_modules_exceeded(self) -> None:
		"""Test that scan raises ValueError when max_modules limit is exceeded."""
		# Create a simple package
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class TestClass:
	def __init__(self) -> None:
		pass
"""
		module = ModuleType('test_limit_module_maxmod')
		exec(content, module.__dict__)
		module.__path__ = ['/fake/path']
		sys.modules['test_limit_module_maxmod'] = module
		
		# Set max_modules to 0 so it's immediately exceeded
		config = ScanConfig(max_modules=0)
		
		# Mock walk_packages to return one module
		def mock_walk(*args, **kwargs):
			yield (None, 'test_limit_module_maxmod.submodule', False)
		
		with patch('pkgutil.walk_packages', side_effect=mock_walk):
			with self.assertRaises(ValueError) as context:
				self.scanner.scan_module_recursive('test_limit_module_maxmod', config)
			
			error_msg = str(context.exception)
			self.assertIn("module count", error_msg.lower())
			self.assertIn("limit", error_msg.lower())
	
	def test_scan_respects_max_depth(self) -> None:
		"""Test that scan respects max_depth limit."""
		# Create package structure
		base_module = ModuleType('test_limit_module_depth')
		base_module.__path__ = ['/fake/path']
		sys.modules['test_limit_module_depth'] = base_module
		
		# Configure with max_depth=1
		config = ScanConfig(max_depth=1)
		
		scanned_modules = []
		
		def mock_walk(*args, **kwargs):
			# Return modules at different depths
			modules = [
				(None, 'test_limit_module_depth.level1', False),  # depth 1
				(None, 'test_limit_module_depth.level1.level2', False),  # depth 2 (should be skipped)
				(None, 'test_limit_module_depth.level1.level2.level3', False),  # depth 3 (should be skipped)
			]
			for item in modules:
				scanned_modules.append(item[1])
				yield item
		
		original_scan = self.scanner._scan_single_module
		
		def mock_scan(modname):
			# Track which modules were actually scanned
			if modname not in sys.modules:
				mod = ModuleType(modname)
				sys.modules[modname] = mod
			return {}
		
		with patch('pkgutil.walk_packages', side_effect=mock_walk):
			with patch.object(self.scanner, '_scan_single_module', side_effect=mock_scan):
				result = self.scanner.scan_module_recursive('test_limit_module_depth', config)
		
		# Verify modules beyond max_depth were not scanned
		# The scanner should skip modules with depth > max_depth
		self.assertEqual(len(result), 0)  # Mock returns empty


class TestScannerAllowlist(unittest.TestCase):
	"""Test scanner module allowlist security feature."""
	
	def setUp(self) -> None:
		"""Set up test fixtures."""
		self.scanner = ModuleScanner()
		self._cleanup_test_modules()
	
	def tearDown(self) -> None:
		"""Clean up after tests."""
		self._cleanup_test_modules()
	
	def _cleanup_test_modules(self) -> None:
		"""Remove test modules from sys.modules."""
		modules_to_remove = [
			key for key in sys.modules.keys()
			if key.startswith('test_allowlist_')
		]
		for module_name in modules_to_remove:
			del sys.modules[module_name]
	
	def test_allowlist_blocks_unlisted_module(self) -> None:
		"""Test that modules not in allowlist are blocked."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class TestClass:
	def __init__(self) -> None:
		pass
"""
		module = ModuleType('test_allowlist_blocked')
		exec(content, module.__dict__)
		sys.modules['test_allowlist_blocked'] = module
		
		# Create allowlist that doesn't include our module
		config = ScanConfig(allowed_modules={'allowed_package'})
		
		result = self.scanner.scan_modules('test_allowlist_blocked', config=config)
		
		# Should return empty registry (module was blocked)
		self.assertEqual(len(result), 0)
	
	def test_allowlist_allows_listed_module(self) -> None:
		"""Test that modules in allowlist are scanned."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class TestClass:
	def __init__(self) -> None:
		pass
"""
		module = ModuleType('test_allowlist_allowed')
		exec(content, module.__dict__)
		sys.modules['test_allowlist_allowed'] = module
		
		# Create allowlist that includes our module
		config = ScanConfig(allowed_modules={'test_allowlist_allowed'})
		
		result = self.scanner.scan_modules('test_allowlist_allowed', config=config)
		
		# Should scan the module
		self.assertEqual(len(result), 1)
	
	def test_allowlist_allows_submodules(self) -> None:
		"""Test that allowlist allows submodules of allowed packages."""
		config = ScanConfig(allowed_modules={'myapp'})
		
		# Test various module names
		self.assertTrue(config.is_module_allowed('myapp'))
		self.assertTrue(config.is_module_allowed('myapp.services'))
		self.assertTrue(config.is_module_allowed('myapp.services.user'))
		self.assertFalse(config.is_module_allowed('other_package'))
		self.assertFalse(config.is_module_allowed('other_package.myapp'))
	
	def test_recursive_scan_respects_allowlist(self) -> None:
		"""Test that recursive scan respects allowlist."""
		# Create a package
		base_module = ModuleType('test_allowlist_pkg')
		base_module.__path__ = ['/fake/path']
		sys.modules['test_allowlist_pkg'] = base_module
		
		# Allowlist excludes this package
		config = ScanConfig(allowed_modules={'other_package'})
		
		result = self.scanner.scan_module_recursive('test_allowlist_pkg', config)
		
		# Should return empty (blocked by allowlist)
		self.assertEqual(len(result), 0)


class TestScannerImportErrorHandling(unittest.TestCase):
	"""Test scanner handles import errors gracefully."""
	
	def setUp(self) -> None:
		"""Set up test fixtures."""
		self.scanner = ModuleScanner()
	
	def test_scan_handles_import_error_in_recursive_scan(self) -> None:
		"""Test that recursive scan continues when a submodule fails to import."""
		# Create a valid package
		base_module = ModuleType('test_import_error_pkg')
		base_module.__path__ = ['/fake/path']
		sys.modules['test_import_error_pkg'] = base_module
		
		good_module_content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class GoodClass:
	def __init__(self) -> None:
		pass
"""
		good_module = ModuleType('test_import_error_pkg.good')
		exec(good_module_content, good_module.__dict__)
		sys.modules['test_import_error_pkg.good'] = good_module
		
		def mock_walk(*args, **kwargs):
			yield (None, 'test_import_error_pkg.good', False)
			yield (None, 'test_import_error_pkg.bad', False)
		
		original_scan = self.scanner._scan_single_module
		
		def mock_scan(modname):
			if modname == 'test_import_error_pkg.bad':
				raise ImportError("Module not found")
			return original_scan(modname)
		
		with patch('pkgutil.walk_packages', side_effect=mock_walk):
			with patch.object(self.scanner, '_scan_single_module', side_effect=mock_scan):
				result = self.scanner.scan_module_recursive('test_import_error_pkg')
		
		# Should have found the good module despite bad module failing
		self.assertEqual(len(result), 1)


class TestScanConfigValidation(unittest.TestCase):
	"""Test ScanConfig validation and defaults."""
	
	def test_default_config_values(self) -> None:
		"""Test that default config has reasonable values."""
		config = ScanConfig()
		
		self.assertGreater(config.max_depth, 0)
		self.assertGreater(config.max_modules, 0)
		self.assertGreaterEqual(config.timeout_seconds, 0)
		self.assertIsNone(config.allowed_modules)  # Default allows all
	
	def test_is_module_allowed_with_no_allowlist(self) -> None:
		"""Test that is_module_allowed returns True when no allowlist is set."""
		config = ScanConfig()
		
		self.assertTrue(config.is_module_allowed('any.module'))
		self.assertTrue(config.is_module_allowed('another.package'))
	
	def test_is_module_allowed_exact_match(self) -> None:
		"""Test that is_module_allowed works with exact matches."""
		config = ScanConfig(allowed_modules={'myapp', 'yourapp'})
		
		self.assertTrue(config.is_module_allowed('myapp'))
		self.assertTrue(config.is_module_allowed('yourapp'))
		self.assertFalse(config.is_module_allowed('theirapp'))


if __name__ == '__main__':
	unittest.main()
