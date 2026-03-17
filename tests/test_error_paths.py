"""
Tests for error handling paths in the DI framework.

This module tests error scenarios, edge cases, and exception handling
to ensure robustness and proper error messages.
"""

import unittest
import sys
import asyncio
from types import ModuleType
from unittest.mock import Mock, patch
from di_manager import DIManager, managed, Scope
from di_manager.exceptions import (
	InvalidManagedClassError,
	DependencyResolutionError,
	MissingTypeHintError,
)
from di_manager.metadata import ClassMetadata


class TestManagerErrorPaths(unittest.TestCase):
	"""Test error handling in DIManager."""
	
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
			if key.startswith('test_error_module')
		]
		for module_name in modules_to_remove:
			del sys.modules[module_name]
	
	def _create_test_module(self, module_name: str, content: str) -> None:
		"""Create a test module dynamically."""
		module = ModuleType(module_name)
		exec(content, module.__dict__)
		sys.modules[module_name] = module
	
	def test_auto_scan_when_frame_is_none(self) -> None:
		"""Test auto_scan() when inspect.currentframe() returns None."""
		with patch('inspect.currentframe', return_value=None):
			with self.assertRaises(ValueError) as context:
				self.manager.auto_scan()
			
			self.assertIn("calling context", str(context.exception).lower())
	
	def test_auto_scan_when_frame_back_is_none(self) -> None:
		"""Test auto_scan() when frame.f_back is None."""
		mock_frame = Mock()
		mock_frame.f_back = None
		
		with patch('inspect.currentframe', return_value=mock_frame):
			with self.assertRaises(ValueError) as context:
				self.manager.auto_scan()
			
			self.assertIn("calling context", str(context.exception).lower())
	
	def test_auto_scan_when_main_module_no_package(self) -> None:
		"""Test auto_scan() when __name__ is __main__ and __package__ is None."""
		mock_frame = Mock()
		mock_caller_frame = Mock()
		mock_caller_frame.f_globals = {
			'__name__': '__main__',
			'__package__': None
		}
		mock_frame.f_back = mock_caller_frame
		
		with patch('inspect.currentframe', return_value=mock_frame):
			with self.assertRaises(ValueError) as context:
				self.manager.auto_scan()
			
			error_msg = str(context.exception).lower()
			self.assertTrue(
				'auto-detect' in error_msg or 'package' in error_msg,
				f"Expected error about auto-detection, got: {context.exception}"
			)
	
	def test_start_application_with_function_missing_type_hint(self) -> None:
		"""Test start_application() with function parameter missing type hint."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class Service:
	def __init__(self) -> None:
		pass

def bad_function(service):  # Missing type hint
	return service
"""
		self._create_test_module('test_error_module_func', content)
		self.manager.scan_modules('test_error_module_func')
		
		module = sys.modules['test_error_module_func']
		
		with self.assertRaises(ValueError) as context:
			self.manager.start_application(module.bad_function)
		
		self.assertIn("type hint", str(context.exception))
	
	def test_start_application_with_invalid_entry_point_type(self) -> None:
		"""Test start_application() with invalid entry point type."""
		with self.assertRaises(ValueError) as context:
			self.manager.start_application("not a class or function")
		
		self.assertIn("class or function", str(context.exception))
	
	def test_start_application_with_unmanaged_class(self) -> None:
		"""Test start_application() with a class not decorated with @managed."""
		content = """
class UnmanagedClass:
	def __init__(self) -> None:
		pass
"""
		self._create_test_module('test_error_module_unmanaged', content)
		module = sys.modules['test_error_module_unmanaged']
		
		with self.assertRaises(ValueError) as context:
			self.manager.start_application(module.UnmanagedClass)
		
		self.assertIn("@managed", str(context.exception))
	
	def test_start_application_with_class_not_in_registry(self) -> None:
		"""Test start_application() with managed class not scanned."""
		@managed(scope=Scope.SINGLETON)
		class LocalManagedClass:
			def __init__(self) -> None:
				pass
		
		with self.assertRaises(ValueError) as context:
			self.manager.start_application(LocalManagedClass)
		
		error_msg = str(context.exception)
		self.assertIn("not found in registry", error_msg)
		self.assertIn("scan_modules", error_msg)
	
	def test_get_or_create_instance_with_unregistered_class(self) -> None:
		"""Test _get_or_create_instance() with class not in registry."""
		class UnregisteredClass:
			pass
		
		with self.assertRaises(ValueError) as context:
			self.manager._get_or_create_instance(UnregisteredClass)
		
		error_msg = str(context.exception)
		self.assertIn("not registered", error_msg)
		self.assertIn("@managed", error_msg)


class TestAsyncManagerErrorPaths(unittest.IsolatedAsyncioTestCase):
	"""Test async error handling in DIManager."""
	
	async def asyncSetUp(self) -> None:
		"""Set up async test fixtures."""
		self.manager = DIManager()
	
	async def test_start_application_async_with_invalid_entry_point(self) -> None:
		"""Test start_application_async() with invalid entry point type."""
		with self.assertRaises(ValueError) as context:
			await self.manager.start_application_async(12345)
		
		self.assertIn("class or", str(context.exception))
	
	async def test_start_application_async_with_unmanaged_class(self) -> None:
		"""Test start_application_async() with unmanaged class."""
		class UnmanagedAsyncClass:
			def __init__(self) -> None:
				pass
		
		with self.assertRaises(ValueError) as context:
			await self.manager.start_application_async(UnmanagedAsyncClass)
		
		self.assertIn("@managed", str(context.exception))
	
	async def test_get_or_create_instance_async_unregistered(self) -> None:
		"""Test _get_or_create_instance_async() with unregistered class."""
		class UnregisteredAsyncClass:
			pass
		
		with self.assertRaises(ValueError) as context:
			await self.manager._get_or_create_instance_async(UnregisteredAsyncClass)
		
		self.assertIn("not registered", str(context.exception))


class TestDecoratorErrorPaths(unittest.TestCase):
	"""Test error handling in @managed decorator."""
	
	def test_decorator_with_non_class_parameter_type(self) -> None:
		"""Test @managed rejects non-class types as dependencies."""
		from typing import List
		
		with self.assertRaises(InvalidManagedClassError) as context:
			@managed()
			class BadClass:
				def __init__(self, items: List[str]) -> None:  # Generic type
					self.items = items
		
		error_msg = str(context.exception)
		self.assertIn("must be a class", error_msg.lower())
	
	def test_decorator_type_hint_exception_handling(self) -> None:
		"""Test @managed handles get_type_hints() exceptions gracefully."""
		# Create a class with problematic forward reference
		with self.assertRaises((MissingTypeHintError, InvalidManagedClassError)):
			@managed()
			class ProblematicClass:
				def __init__(self, dep: 'NonExistentClass') -> None:
					self.dep = dep
	
	def test_async_init_without_method(self) -> None:
		"""Test async_init=True without __async_init__ method."""
		with self.assertRaises(InvalidManagedClassError) as context:
			@managed(async_init=True)
			class NoAsyncInit:
				def __init__(self) -> None:
					pass
		
		error_msg = str(context.exception)
		self.assertIn("__async_init__", error_msg)
		self.assertIn("requires", error_msg.lower())
	
	def test_async_init_with_non_async_method(self) -> None:
		"""Test async_init=True with non-async __async_init__ method."""
		with self.assertRaises(InvalidManagedClassError) as context:
			@managed(async_init=True)
			class SyncAsyncInit:
				def __init__(self) -> None:
					pass
				
				def __async_init__(self) -> None:  # Not async!
					pass
		
		error_msg = str(context.exception)
		self.assertIn("async def", error_msg)


class TestMetadataErrorPaths(unittest.TestCase):
	"""Test error handling in ClassMetadata."""
	
	def test_set_instance_on_non_singleton(self) -> None:
		"""Test set_instance() raises error for non-singleton scope."""
		class TestClass:
			pass
		
		metadata = ClassMetadata(
			cls=TestClass,
			scope=Scope.TRANSIENT,
			dependencies=[],
			dependency_names=[]
		)
		
		instance = TestClass()
		
		with self.assertRaises(ValueError) as context:
			metadata.set_instance(instance)
		
		error_msg = str(context.exception)
		self.assertIn("singleton", error_msg.lower())
	
	def test_set_instance_with_wrong_type(self) -> None:
		"""Test set_instance() raises error for wrong instance type."""
		class TestClass:
			pass
		
		class OtherClass:
			pass
		
		metadata = ClassMetadata(
			cls=TestClass,
			scope=Scope.SINGLETON,
			dependencies=[],
			dependency_names=[]
		)
		
		wrong_instance = OtherClass()
		
		with self.assertRaises(TypeError) as context:
			metadata.set_instance(wrong_instance)
		
		error_msg = str(context.exception)
		self.assertIn("type", error_msg.lower())
	
	def test_metadata_mismatched_dependencies_and_names(self) -> None:
		"""Test ClassMetadata validates dependency/name length match."""
		class TestClass:
			pass
		
		class DepClass:
			pass
		
		with self.assertRaises(ValueError) as context:
			ClassMetadata(
				cls=TestClass,
				scope=Scope.SINGLETON,
				dependencies=[DepClass],
				dependency_names=[]  # Mismatch!
			)
		
		self.assertIn("same length", str(context.exception))


class TestCleanupHooks(unittest.TestCase):
	"""Test cleanup hook functionality."""
	
	def setUp(self) -> None:
		"""Set up test fixtures."""
		self.manager = DIManager()
		self.cleanup_called = []
	
	def test_sync_cleanup_hook_called(self) -> None:
		"""Test that __di_cleanup__ is called on shutdown."""
		@managed(scope=Scope.SINGLETON)
		class ServiceWithCleanup:
			def __init__(self) -> None:
				self.value = 42
			
			def __di_cleanup__(self) -> None:
				self.cleanup_called = True
		
		from di_manager.decorators import get_metadata
		self.manager._registry[ServiceWithCleanup] = get_metadata(ServiceWithCleanup)
		
		# Create instance
		instance = self.manager._get_or_create_instance(ServiceWithCleanup)
		instance.cleanup_called = False
		
		# Shutdown should call cleanup
		self.manager.shutdown()
		
		self.assertTrue(instance.cleanup_called, "Cleanup hook was not called")
	
	def test_cleanup_hook_error_handling(self) -> None:
		"""Test that cleanup hook errors are handled gracefully."""
		@managed(scope=Scope.SINGLETON)
		class ServiceWithBadCleanup:
			def __init__(self) -> None:
				self.value = 42
			
			def __di_cleanup__(self) -> None:
				raise RuntimeError("Cleanup failed!")
		
		from di_manager.decorators import get_metadata
		self.manager._registry[ServiceWithBadCleanup] = get_metadata(ServiceWithBadCleanup)
		
		# Create instance
		instance = self.manager._get_or_create_instance(ServiceWithBadCleanup)
		
		# Shutdown should not raise even if cleanup fails
		try:
			self.manager.shutdown()
		except RuntimeError:
			self.fail("Shutdown should handle cleanup errors gracefully")


class TestCleanupHooksAsync(unittest.IsolatedAsyncioTestCase):
	"""Test async cleanup hook functionality."""
	
	async def asyncSetUp(self) -> None:
		"""Set up async test fixtures."""
		self.manager = DIManager()
	
	async def test_async_cleanup_hook_called(self) -> None:
		"""Test that __di_cleanup_async__ is called on async shutdown."""
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncServiceWithCleanup:
			def __init__(self) -> None:
				self.value = None
			
			async def __async_init__(self) -> None:
				self.value = 42
			
			async def __di_cleanup_async__(self) -> None:
				self.cleanup_called = True
		
		from di_manager.decorators import get_metadata
		self.manager._registry[AsyncServiceWithCleanup] = get_metadata(AsyncServiceWithCleanup)
		
		# Create instance
		instance = await self.manager._get_or_create_instance_async(AsyncServiceWithCleanup)
		instance.cleanup_called = False
		
		# Async shutdown should call cleanup
		await self.manager.shutdown_async()
		
		self.assertTrue(instance.cleanup_called, "Async cleanup hook was not called")
	
	async def test_async_cleanup_hook_error_handling(self) -> None:
		"""Test that async cleanup hook errors are handled gracefully."""
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncServiceWithBadCleanup:
			def __init__(self) -> None:
				self.value = None
			
			async def __async_init__(self) -> None:
				self.value = 42
			
			async def __di_cleanup_async__(self) -> None:
				raise RuntimeError("Async cleanup failed!")
		
		from di_manager.decorators import get_metadata
		self.manager._registry[AsyncServiceWithBadCleanup] = get_metadata(AsyncServiceWithBadCleanup)
		
		# Create instance
		instance = await self.manager._get_or_create_instance_async(AsyncServiceWithBadCleanup)
		
		# Async shutdown should not raise even if cleanup fails
		try:
			await self.manager.shutdown_async()
		except RuntimeError:
			self.fail("Async shutdown should handle cleanup errors gracefully")


if __name__ == '__main__':
	unittest.main()
