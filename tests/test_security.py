"""Tests for P0 security fixes."""

import unittest
import threading
import sys
import weakref
from types import ModuleType
from di_manager import DIManager, managed, Scope, ScanConfig
from di_manager.exceptions import InvalidManagedClassError, DependencyResolutionError


class TestThreadSafety(unittest.TestCase):
	"""Test thread safety of singleton creation."""
	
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
			if key.startswith('test_security_module')
		]
		for module_name in modules_to_remove:
			del sys.modules[module_name]
	
	def test_concurrent_singleton_creation(self) -> None:
		"""Test that concurrent requests for singleton only create one instance."""
		# Create a test module with a singleton
		content = """
from di_manager import managed, Scope

creation_count = 0

@managed(scope=Scope.SINGLETON)
class ConcurrentSingleton:
	def __init__(self) -> None:
		global creation_count
		creation_count += 1
		self.id = creation_count
"""
		module = ModuleType('test_security_module_concurrent')
		exec(content, module.__dict__)
		sys.modules['test_security_module_concurrent'] = module
		
		# Scan the module
		self.manager.scan_modules('test_security_module_concurrent')
		
		# Create multiple threads that all request the singleton
		instances = []
		lock = threading.Lock()
		
		def get_singleton():
			instance = self.manager._get_or_create_instance(module.ConcurrentSingleton)
			with lock:
				instances.append(instance)
		
		# Create 10 threads
		threads = [threading.Thread(target=get_singleton) for _ in range(10)]
		
		# Start all threads
		for t in threads:
			t.start()
		
		# Wait for all to complete
		for t in threads:
			t.join()
		
		# Verify all instances are the same object
		self.assertEqual(len(instances), 10)
		first_instance = instances[0]
		for instance in instances:
			self.assertIs(instance, first_instance)
		
		# Verify singleton was only created once
		self.assertEqual(module.creation_count, 1)


class TestMemoryManagement(unittest.TestCase):
	"""Test memory management with weak references."""
	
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
			if key.startswith('test_memory_module')
		]
		for module_name in modules_to_remove:
			del sys.modules[module_name]
	
	def test_weak_references_in_metadata(self) -> None:
		"""Test that metadata uses weak references."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class WeakRefTest:
	def __init__(self) -> None:
		self.data = "test"
"""
		module = ModuleType('test_memory_module_weak')
		exec(content, module.__dict__)
		sys.modules['test_memory_module_weak'] = module
		
		# Scan and create instance
		self.manager.scan_modules('test_memory_module_weak')
		instance = self.manager.start_application(module.WeakRefTest)
		
		# Get the metadata
		metadata = self.manager._registry[module.WeakRefTest]
		
		# Verify weak reference is used
		self.assertIsNotNone(metadata._instance_ref)
		self.assertIsInstance(metadata._instance_ref, weakref.ref)
		
		# Verify we can still get the instance
		self.assertIs(metadata.get_instance(), instance)
	
	def test_shutdown_clears_references(self) -> None:
		"""Test that shutdown properly clears all references."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class ShutdownTest:
	def __init__(self) -> None:
		self.data = "test"
"""
		module = ModuleType('test_memory_module_shutdown')
		exec(content, module.__dict__)
		sys.modules['test_memory_module_shutdown'] = module
		
		# Scan and create instance
		self.manager.scan_modules('test_memory_module_shutdown')
		instance = self.manager.start_application(module.ShutdownTest)
		
		# Verify instance exists
		self.assertIsNotNone(instance)
		
		# Shutdown
		self.manager.shutdown()
		
		# Verify registry is cleared
		self.assertEqual(len(self.manager._registry), 0)
		self.assertEqual(len(self.manager._singletons), 0)


class TestTypeValidation(unittest.TestCase):
	"""Test type validation against injection attacks."""
	
	def setUp(self) -> None:
		"""Set up test fixtures."""
		self._cleanup_test_modules()
	
	def tearDown(self) -> None:
		"""Clean up after tests."""
		self._cleanup_test_modules()
	
	def _cleanup_test_modules(self) -> None:
		"""Remove test modules from sys.modules."""
		modules_to_remove = [
			key for key in sys.modules.keys()
			if key.startswith('test_type_module')
		]
		for module_name in modules_to_remove:
			del sys.modules[module_name]
	
	def test_reject_builtin_types(self) -> None:
		"""Test that builtin types are rejected as dependencies."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class InvalidBuiltin:
	def __init__(self, count: int) -> None:
		self.count = count
"""
		module = ModuleType('test_type_module_builtin')
		
		# Should raise InvalidManagedClassError
		with self.assertRaises(InvalidManagedClassError) as context:
			exec(content, module.__dict__)
		
		error_msg = str(context.exception)
		self.assertIn("builtin", error_msg.lower())
		self.assertIn("int", error_msg)
	
	def test_reject_non_class_types(self) -> None:
		"""Test that non-class types are rejected as dependencies."""
		from typing import List
		
		content = """
from typing import List
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class InvalidGeneric:
	def __init__(self, items: List[str]) -> None:
		self.items = items
"""
		module = ModuleType('test_type_module_generic')
		
		# Should raise InvalidManagedClassError
		with self.assertRaises(InvalidManagedClassError) as context:
			exec(content, module.__dict__)
		
		error_msg = str(context.exception)
		self.assertIn("must be a class type", error_msg.lower())
	
	def test_type_validation_in_set_instance(self) -> None:
		"""Test that set_instance validates instance type."""
		from di_manager.metadata import ClassMetadata
		from di_manager.scopes import Scope
		
		class TestClass:
			pass
		
		class WrongClass:
			pass
		
		metadata = ClassMetadata(
			cls=TestClass,
			scope=Scope.SINGLETON,
			dependencies=[],
			dependency_names=[]
		)
		
		# Should work with correct type
		instance = TestClass()
		metadata.set_instance(instance)
		
		# Should fail with wrong type
		wrong_instance = WrongClass()
		with self.assertRaises(TypeError) as context:
			metadata.set_instance(wrong_instance)
		
		error_msg = str(context.exception)
		self.assertIn("TestClass", error_msg)
		self.assertIn("WrongClass", error_msg)


class TestResourceLimits(unittest.TestCase):
	"""Test resource limit protections."""
	
	def test_scan_config_limits_modules(self) -> None:
		"""Test that ScanConfig can limit number of modules scanned."""
		config = ScanConfig(max_modules=5, timeout_seconds=10)
		
		# Verify config attributes
		self.assertEqual(config.max_modules, 5)
		self.assertEqual(config.timeout_seconds, 10)
	
	def test_scan_config_default_values(self) -> None:
		"""Test that ScanConfig has reasonable defaults."""
		config = ScanConfig()
		
		# Verify reasonable defaults
		self.assertGreater(config.max_modules, 0)
		self.assertGreater(config.max_depth, 0)
		self.assertGreaterEqual(config.timeout_seconds, 0)


class TestLifecycleManagement(unittest.TestCase):
	"""Test lifecycle management and cleanup."""
	
	def setUp(self) -> None:
		"""Set up test fixtures."""
		self.manager = DIManager()
		self._cleanup_test_modules()
	
	def tearDown(self) -> None:
		"""Clean up after tests."""
		self._cleanup_test_modules()
		self.manager.shutdown()
	
	def _cleanup_test_modules(self) -> None:
		"""Remove test modules from sys.modules."""
		modules_to_remove = [
			key for key in sys.modules.keys()
			if key.startswith('test_lifecycle_module')
		]
		for module_name in modules_to_remove:
			del sys.modules[module_name]
	
	def test_cleanup_hook_called_on_shutdown(self) -> None:
		"""Test that __di_cleanup__ is called during shutdown."""
		content = """
from di_manager import managed, Scope

cleanup_called = []

@managed(scope=Scope.SINGLETON)
class CleanupTest:
	def __init__(self) -> None:
		self.data = "test"
	
	def __di_cleanup__(self) -> None:
		cleanup_called.append(True)
"""
		module = ModuleType('test_lifecycle_module_cleanup')
		exec(content, module.__dict__)
		sys.modules['test_lifecycle_module_cleanup'] = module
		
		# Scan and create instance
		self.manager.scan_modules('test_lifecycle_module_cleanup')
		instance = self.manager.start_application(module.CleanupTest)
		
		# Verify cleanup not called yet
		self.assertEqual(len(module.cleanup_called), 0)
		
		# Shutdown
		self.manager.shutdown()
		
		# Verify cleanup was called
		self.assertEqual(len(module.cleanup_called), 1)
	
	def test_shutdown_continues_on_cleanup_error(self) -> None:
		"""Test that shutdown continues even if cleanup raises an error."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class BadCleanup:
	def __init__(self) -> None:
		self.data = "test"
	
	def __di_cleanup__(self) -> None:
		raise RuntimeError("Cleanup error")

@managed(scope=Scope.SINGLETON)
class GoodCleanup:
	def __init__(self) -> None:
		self.data = "test"
	
	def __di_cleanup__(self) -> None:
		pass
"""
		module = ModuleType('test_lifecycle_module_error')
		exec(content, module.__dict__)
		sys.modules['test_lifecycle_module_error'] = module
		
		# Scan and create instances
		self.manager.scan_modules('test_lifecycle_module_error')
		self.manager.start_application(module.BadCleanup)
		self.manager.start_application(module.GoodCleanup)
		
		# Shutdown should not raise even though BadCleanup raises
		import warnings
		with warnings.catch_warnings():
			warnings.simplefilter("ignore")
			self.manager.shutdown()  # Should not raise
		
		# Registry should still be cleared
		self.assertEqual(len(self.manager._registry), 0)


if __name__ == '__main__':
	unittest.main()
