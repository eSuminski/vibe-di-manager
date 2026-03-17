"""Tests for the DIManager."""

import unittest
import sys
from types import ModuleType
from di_manager import DIManager, managed, Scope
from di_manager.exceptions import (
	DependencyResolutionError,
	CircularDependencyError,
)


class TestDIManager(unittest.TestCase):
	"""Test cases for the DIManager."""
	
	def setUp(self) -> None:
		"""Set up test fixtures."""
		self.manager = DIManager()
		self._cleanup_test_modules()
	
	def tearDown(self) -> None:
		"""Clean up after tests."""
		self._cleanup_test_modules()
	
	def _cleanup_test_modules(self) -> None:
		"""Remove test modules from sys.modules."""
		modules_to_remove = [
			key for key in sys.modules.keys()
			if key.startswith('test_di_module')
		]
		for module_name in modules_to_remove:
			del sys.modules[module_name]
	
	def _create_test_module(self, module_name: str, content: str) -> None:
		"""Create a test module dynamically."""
		module = ModuleType(module_name)
		exec(content, module.__dict__)
		sys.modules[module_name] = module
	
	def test_scan_modules_populates_registry(self) -> None:
		"""Test that scan_modules populates the registry."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class TestService:
	def __init__(self) -> None:
		self.value = 42
"""
		self._create_test_module('test_di_module_1', content)
		
		self.manager.scan_modules('test_di_module_1')
		
		registry = self.manager.get_registry()
		self.assertEqual(len(registry), 1)
	
	def test_scan_modules_validates_dependencies(self) -> None:
		"""Test that scan_modules validates dependencies immediately."""
		content = """
from di_manager import managed, Scope

class UnmanagedDep:
	pass

@managed(scope=Scope.SINGLETON)
class ServiceWithBadDep:
	def __init__(self, dep: UnmanagedDep) -> None:
		self.dep = dep
"""
		self._create_test_module('test_di_module_bad', content)
		
		# Should raise DependencyResolutionError because UnmanagedDep is not managed
		with self.assertRaises(DependencyResolutionError):
			self.manager.scan_modules('test_di_module_bad')
	
	def test_start_application_with_class_no_dependencies(self) -> None:
		"""Test starting application with a class that has no dependencies."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class SimpleApp:
	def __init__(self) -> None:
		self.initialized = True
"""
		self._create_test_module('test_di_module_simple', content)
		
		self.manager.scan_modules('test_di_module_simple')
		
		module = sys.modules['test_di_module_simple']
		result = self.manager.start_application(module.SimpleApp)
		
		self.assertIsNotNone(result)
		self.assertTrue(result.initialized)
	
	def test_start_application_with_dependencies(self) -> None:
		"""Test starting application with a class that has dependencies."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class Database:
	def __init__(self) -> None:
		self.connection = "connected"

@managed(scope=Scope.SINGLETON)
class Service:
	def __init__(self, db: Database) -> None:
		self.db = db

@managed(scope=Scope.SINGLETON)
class App:
	def __init__(self, service: Service) -> None:
		self.service = service
"""
		self._create_test_module('test_di_module_deps', content)
		
		self.manager.scan_modules('test_di_module_deps')
		
		module = sys.modules['test_di_module_deps']
		result = self.manager.start_application(module.App)
		
		self.assertIsNotNone(result)
		self.assertIsNotNone(result.service)
		self.assertIsNotNone(result.service.db)
		self.assertEqual(result.service.db.connection, "connected")
	
	def test_singleton_returns_same_instance(self) -> None:
		"""Test that singleton scope returns the same instance."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class SingletonService:
	instance_count = 0
	
	def __init__(self) -> None:
		SingletonService.instance_count += 1
		self.id = SingletonService.instance_count

@managed(scope=Scope.SINGLETON)
class ConsumerA:
	def __init__(self, service: SingletonService) -> None:
		self.service = service

@managed(scope=Scope.SINGLETON)
class ConsumerB:
	def __init__(self, service: SingletonService) -> None:
		self.service = service
"""
		self._create_test_module('test_di_module_singleton', content)
		
		self.manager.scan_modules('test_di_module_singleton')
		
		module = sys.modules['test_di_module_singleton']
		consumer_a = self.manager.start_application(module.ConsumerA)
		consumer_b = self.manager.start_application(module.ConsumerB)
		
		# Both should have the same singleton instance
		self.assertIs(consumer_a.service, consumer_b.service)
		self.assertEqual(consumer_a.service.id, 1)
		self.assertEqual(consumer_b.service.id, 1)
	
	def test_start_application_with_function(self) -> None:
		"""Test starting application with a function entry point."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class Service:
	def __init__(self) -> None:
		self.value = 100

def main(service: Service) -> int:
	return service.value * 2
"""
		self._create_test_module('test_di_module_func', content)
		
		self.manager.scan_modules('test_di_module_func')
		
		module = sys.modules['test_di_module_func']
		result = self.manager.start_application(module.main)
		
		self.assertEqual(result, 200)
	
	def test_start_application_with_unmanaged_class_raises_error(self) -> None:
		"""Test that starting with an unmanaged class raises ValueError."""
		class UnmanagedClass:
			def __init__(self) -> None:
				pass
		
		with self.assertRaises(ValueError) as context:
			self.manager.start_application(UnmanagedClass)
		
		self.assertIn("must be decorated", str(context.exception))
	
	def test_start_application_with_unscanned_class_raises_error(self) -> None:
		"""Test that starting with a class not in registry raises ValueError."""
		@managed()
		class ManagedButNotScanned:
			def __init__(self) -> None:
				pass
		
		# Class is managed but not scanned
		with self.assertRaises(ValueError) as context:
			self.manager.start_application(ManagedButNotScanned)
		
		self.assertIn("not found in registry", str(context.exception))
	
	def test_clear_registry(self) -> None:
		"""Test clearing the registry."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class Service:
	def __init__(self) -> None:
		self.value = 42
"""
		self._create_test_module('test_di_module_clear', content)
		
		self.manager.scan_modules('test_di_module_clear')
		self.assertEqual(len(self.manager.get_registry()), 1)
		
		self.manager.clear_registry()
		self.assertEqual(len(self.manager.get_registry()), 0)
	
	def test_function_without_type_hints_raises_error(self) -> None:
		"""Test that function entry point without type hints raises error."""
		def bad_function(param):  # No type hint
			return param
		
		with self.assertRaises(ValueError) as context:
			self.manager.start_application(bad_function)
		
		self.assertIn("must have a type hint", str(context.exception))


if __name__ == '__main__':
	unittest.main()
