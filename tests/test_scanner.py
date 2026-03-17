"""Tests for the ModuleScanner."""

import unittest
import sys
from types import ModuleType
from di_manager.scanner import ModuleScanner
from di_manager.decorators import managed
from di_manager.scopes import Scope
from di_manager.exceptions import DuplicateRegistrationError


class TestModuleScanner(unittest.TestCase):
	"""Test cases for the ModuleScanner."""
	
	def setUp(self) -> None:
		"""Set up test fixtures."""
		self.scanner = ModuleScanner()
		# Clean up any test modules from previous runs
		self._cleanup_test_modules()
	
	def tearDown(self) -> None:
		"""Clean up test modules after each test."""
		self._cleanup_test_modules()
	
	def _cleanup_test_modules(self) -> None:
		"""Remove test modules from sys.modules."""
		modules_to_remove = [
			key for key in sys.modules.keys()
			if key.startswith('test_scan_module')
		]
		for module_name in modules_to_remove:
			del sys.modules[module_name]
	
	def _create_test_module(self, module_name: str, content: str) -> None:
		"""Create a test module dynamically."""
		module = ModuleType(module_name)
		exec(content, module.__dict__)
		sys.modules[module_name] = module
	
	def test_scan_empty_module(self) -> None:
		"""Test scanning a module with no managed classes."""
		# Create an empty module
		self._create_test_module('test_scan_module_empty', '')
		
		registry = self.scanner.scan_modules('test_scan_module_empty')
		
		self.assertEqual(len(registry), 0)
	
	def test_scan_module_with_managed_class(self) -> None:
		"""Test scanning a module with a managed class."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class ServiceClass:
	def __init__(self) -> None:
		pass
"""
		self._create_test_module('test_scan_module_with_class', content)
		
		registry = self.scanner.scan_modules('test_scan_module_with_class')
		
		self.assertEqual(len(registry), 1)
		
		# Get the class from the module
		module = sys.modules['test_scan_module_with_class']
		service_class = module.ServiceClass
		
		self.assertIn(service_class, registry)
		self.assertEqual(registry[service_class].scope, Scope.SINGLETON)
	
	def test_scan_module_with_multiple_managed_classes(self) -> None:
		"""Test scanning a module with multiple managed classes."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class ClassA:
	def __init__(self) -> None:
		pass

@managed(scope=Scope.SINGLETON)
class ClassB:
	def __init__(self) -> None:
		pass

@managed(scope=Scope.SINGLETON)
class ClassC:
	def __init__(self) -> None:
		pass
"""
		self._create_test_module('test_scan_module_multi', content)
		
		registry = self.scanner.scan_modules('test_scan_module_multi')
		
		self.assertEqual(len(registry), 3)
	
	def test_scan_module_ignores_unmanaged_classes(self) -> None:
		"""Test that scanner ignores classes not decorated with @managed."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class ManagedClass:
	def __init__(self) -> None:
		pass

class UnmanagedClass:
	def __init__(self) -> None:
		pass
"""
		self._create_test_module('test_scan_module_mixed', content)
		
		registry = self.scanner.scan_modules('test_scan_module_mixed')
		
		# Should only find the managed class
		self.assertEqual(len(registry), 1)
		
		module = sys.modules['test_scan_module_mixed']
		self.assertIn(module.ManagedClass, registry)
		self.assertNotIn(module.UnmanagedClass, registry)
	
	def test_scan_multiple_modules(self) -> None:
		"""Test scanning multiple modules at once."""
		content1 = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class Module1Class:
	def __init__(self) -> None:
		pass
"""
		content2 = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class Module2Class:
	def __init__(self) -> None:
		pass
"""
		self._create_test_module('test_scan_module_1', content1)
		self._create_test_module('test_scan_module_2', content2)
		
		registry = self.scanner.scan_modules('test_scan_module_1', 'test_scan_module_2')
		
		self.assertEqual(len(registry), 2)
	
	def test_scan_nonexistent_module_raises_import_error(self) -> None:
		"""Test that scanning a non-existent module raises ImportError."""
		with self.assertRaises(ImportError) as context:
			self.scanner.scan_modules('nonexistent_module_12345')
		
		self.assertIn("Failed to import", str(context.exception))
	
	def test_duplicate_class_raises_error(self) -> None:
		"""Test that finding the same class twice raises DuplicateRegistrationError."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class DuplicateClass:
	def __init__(self) -> None:
		pass
"""
		self._create_test_module('test_scan_module_dup1', content)
		self._create_test_module('test_scan_module_dup2', content)
		
		# Manually add the same class to both modules (normally wouldn't happen)
		# But we can test by scanning the same module twice
		with self.assertRaises(DuplicateRegistrationError):
			# First scan the module to register it
			registry = self.scanner.scan_modules('test_scan_module_dup1')
			# Try to manually add duplicate (simulating duplicate scan)
			module = sys.modules['test_scan_module_dup1']
			if module.DuplicateClass in registry:
				# Manually trigger duplicate error by re-adding
				from di_manager.decorators import get_metadata
				test_registry = {module.DuplicateClass: get_metadata(module.DuplicateClass)}
				# Scan will find it again
				self.scanner.scan_modules('test_scan_module_dup1', 'test_scan_module_dup1')


if __name__ == '__main__':
	unittest.main()
