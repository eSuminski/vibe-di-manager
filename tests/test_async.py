"""
Comprehensive tests for async dependency injection features.

Tests cover:
- Async initialization with __async_init__()
- Async dependency chains
- Async singleton management
- Async application startup
- Async cleanup hooks
- Mixed sync/async scenarios
- Error handling
"""

import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, patch
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from di_manager import DIManager, managed, Scope
from di_manager.exceptions import (
	DependencyResolutionError,
	InvalidManagedClassError,
)


class TestAsyncDecorator(unittest.TestCase):
	"""Test async decorator validation (sync tests)."""
	
	def test_async_init_requires_async_init_method(self) -> None:
		"""Test that async_init=True requires __async_init__ method."""
		with self.assertRaises(InvalidManagedClassError) as context:
			@managed(scope=Scope.SINGLETON, async_init=True)
			class BadAsyncClass:
				def __init__(self) -> None:
					pass
		
		self.assertIn("__async_init__", str(context.exception))
	
	def test_async_init_method_must_be_async(self) -> None:
		"""Test that __async_init__ must be an async method."""
		with self.assertRaises(InvalidManagedClassError) as context:
			@managed(scope=Scope.SINGLETON, async_init=True)
			class BadAsyncClass:
				def __init__(self) -> None:
					pass
				
				def __async_init__(self) -> None:  # Not async!
					pass
		
		self.assertIn("async def", str(context.exception))
	
	def test_valid_async_class_decoration(self) -> None:
		"""Test that valid async class is decorated successfully."""
		@managed(scope=Scope.SINGLETON, async_init=True)
		class ValidAsyncClass:
			def __init__(self) -> None:
				self.value = None
			
			async def __async_init__(self) -> None:
				self.value = 42
		
		# Should not raise
		from di_manager.decorators import is_managed, get_metadata
		self.assertTrue(is_managed(ValidAsyncClass))
		metadata = get_metadata(ValidAsyncClass)
		self.assertTrue(metadata.is_async())


class TestAsyncMetadata(unittest.TestCase):
	"""Test async metadata tracking."""
	
	def test_metadata_tracks_async_init(self) -> None:
		"""Test that metadata correctly tracks async_init flag."""
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncClass:
			def __init__(self) -> None:
				pass
			
			async def __async_init__(self) -> None:
				pass
		
		from di_manager.decorators import get_metadata
		metadata = get_metadata(AsyncClass)
		self.assertTrue(metadata.is_async())
		self.assertTrue(metadata.async_init)
	
	def test_metadata_detects_async_cleanup(self) -> None:
		"""Test that metadata can detect async cleanup hooks."""
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncClassWithCleanup:
			def __init__(self) -> None:
				pass
			
			async def __async_init__(self) -> None:
				pass
			
			async def __di_cleanup_async__(self) -> None:
				pass
		
		from di_manager.decorators import get_metadata
		metadata = get_metadata(AsyncClassWithCleanup)
		self.assertTrue(metadata.has_async_cleanup())


class TestAsyncDIManager(unittest.IsolatedAsyncioTestCase):
	"""Test async dependency injection with DIManager."""
	
	async def asyncSetUp(self) -> None:
		"""Set up async test fixtures."""
		self.manager = DIManager()
	
	async def asyncTearDown(self) -> None:
		"""Clean up async resources."""
		await self.manager.shutdown_async()
	
	async def test_async_singleton_creation(self) -> None:
		"""Test that async singleton is created and initialized."""
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncService:
			def __init__(self) -> None:
				self.initialized = False
			
			async def __async_init__(self) -> None:
				await asyncio.sleep(0.01)
				self.initialized = True
		
		# Manually add to registry since it's defined locally
		from di_manager.decorators import get_metadata
		self.manager._registry[AsyncService] = get_metadata(AsyncService)
		
		instance = await self.manager._get_or_create_instance_async(AsyncService)
		self.assertIsNotNone(instance)
		self.assertTrue(instance.initialized)
	
	async def test_async_singleton_cached(self) -> None:
		"""Test that async singleton is cached and reused."""
		creation_count = 0
		
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncService:
			def __init__(self) -> None:
				nonlocal creation_count
				creation_count += 1
			
			async def __async_init__(self) -> None:
				await asyncio.sleep(0.01)
		
		# Manually add to registry
		from di_manager.decorators import get_metadata
		self.manager._registry[AsyncService] = get_metadata(AsyncService)
		
		instance1 = await self.manager._get_or_create_instance_async(AsyncService)
		instance2 = await self.manager._get_or_create_instance_async(AsyncService)
		
		self.assertIs(instance1, instance2)
		self.assertEqual(creation_count, 1)
	
	async def test_async_dependency_chain(self) -> None:
		"""Test resolving async dependencies."""
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncDatabase:
			def __init__(self) -> None:
				self.connection = None
			
			async def __async_init__(self) -> None:
				await asyncio.sleep(0.01)
				self.connection = "connected"
		
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncRepository:
			def __init__(self, db: AsyncDatabase) -> None:
				self.db = db
				self.ready = False
			
			async def __async_init__(self) -> None:
				await asyncio.sleep(0.01)
				self.ready = True
		
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncService:
			def __init__(self, repo: AsyncRepository) -> None:
				self.repo = repo
				self.started = False
			
			async def __async_init__(self) -> None:
				await asyncio.sleep(0.01)
				self.started = True
		
		# Manually add all to registry
		from di_manager.decorators import get_metadata
		self.manager._registry[AsyncDatabase] = get_metadata(AsyncDatabase)
		self.manager._registry[AsyncRepository] = get_metadata(AsyncRepository)
		self.manager._registry[AsyncService] = get_metadata(AsyncService)
		
		service = await self.manager._get_or_create_instance_async(AsyncService)
		
		self.assertIsNotNone(service)
		self.assertTrue(service.started)
		self.assertIsNotNone(service.repo)
		self.assertTrue(service.repo.ready)
		self.assertIsNotNone(service.repo.db)
		self.assertEqual(service.repo.db.connection, "connected")
	
	async def test_mixed_sync_async_dependencies(self) -> None:
		"""Test mixing sync and async classes in dependency chain."""
		@managed(scope=Scope.SINGLETON)  # Sync class
		class SyncConfig:
			def __init__(self) -> None:
				self.value = "config"
		
		@managed(scope=Scope.SINGLETON, async_init=True)  # Async class
		class AsyncDatabase:
			def __init__(self, config: SyncConfig) -> None:
				self.config = config
				self.connected = False
			
			async def __async_init__(self) -> None:
				await asyncio.sleep(0.01)
				self.connected = True
		
		# Manually add to registry
		from di_manager.decorators import get_metadata
		self.manager._registry[SyncConfig] = get_metadata(SyncConfig)
		self.manager._registry[AsyncDatabase] = get_metadata(AsyncDatabase)
		
		db = await self.manager._get_or_create_instance_async(AsyncDatabase)
		
		self.assertTrue(db.connected)
		self.assertIsNotNone(db.config)
		self.assertEqual(db.config.value, "config")
	
	async def test_start_application_async_with_class(self) -> None:
		"""Test starting async application with class entry point."""
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncApp:
			def __init__(self) -> None:
				self.running = False
			
			async def __async_init__(self) -> None:
				await asyncio.sleep(0.01)
				self.running = True
		
		# Manually add to registry
		from di_manager.decorators import get_metadata
		self.manager._registry[AsyncApp] = get_metadata(AsyncApp)
		
		app = await self.manager.start_application_async(AsyncApp)
		
		self.assertIsNotNone(app)
		self.assertTrue(app.running)
	
	async def test_start_application_async_with_async_function(self) -> None:
		"""Test starting application with async function entry point."""
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncService:
			def __init__(self) -> None:
				self.data = None
			
			async def __async_init__(self) -> None:
				await asyncio.sleep(0.01)
				self.data = "initialized"
		
		async def main_function(service: AsyncService) -> str:
			return f"Service data: {service.data}"
		
		# Manually add to registry
		from di_manager.decorators import get_metadata
		self.manager._registry[AsyncService] = get_metadata(AsyncService)
		
		result = await self.manager.start_application_async(main_function)
		
		self.assertEqual(result, "Service data: initialized")
	
	async def test_start_application_async_with_sync_function(self) -> None:
		"""Test that async start can handle sync functions too."""
		@managed(scope=Scope.SINGLETON)
		class SyncService:
			def __init__(self) -> None:
				self.value = 42
		
		def sync_function(service: SyncService) -> int:
			return service.value
		
		# Manually add to registry
		from di_manager.decorators import get_metadata
		self.manager._registry[SyncService] = get_metadata(SyncService)
		
		result = await self.manager.start_application_async(sync_function)
		
		self.assertEqual(result, 42)


class TestAsyncCleanup(unittest.IsolatedAsyncioTestCase):
	"""Test async cleanup hooks."""
	
	async def test_async_cleanup_hook_called(self) -> None:
		"""Test that __di_cleanup_async__ is called on shutdown."""
		cleanup_called = False
		
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncResourceWithCleanup:
			def __init__(self) -> None:
				self.resource = None
			
			async def __async_init__(self) -> None:
				await asyncio.sleep(0.01)
				self.resource = "acquired"
			
			async def __di_cleanup_async__(self) -> None:
				nonlocal cleanup_called
				await asyncio.sleep(0.01)
				cleanup_called = True
				self.resource = None
		
		manager = DIManager()
		# Manually add to registry
		from di_manager.decorators import get_metadata
		manager._registry[AsyncResourceWithCleanup] = get_metadata(AsyncResourceWithCleanup)
		
		instance = await manager.start_application_async(AsyncResourceWithCleanup)
		self.assertEqual(instance.resource, "acquired")
		
		await manager.shutdown_async()
		
		self.assertTrue(cleanup_called)
	
	async def test_multiple_async_cleanup_hooks(self) -> None:
		"""Test that all async cleanup hooks are called."""
		cleanup_order = []
		
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncResource1:
			def __init__(self) -> None:
				pass
			
			async def __async_init__(self) -> None:
				await asyncio.sleep(0.01)
			
			async def __di_cleanup_async__(self) -> None:
				cleanup_order.append("resource1")
		
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncResource2:
			def __init__(self, r1: AsyncResource1) -> None:
				self.r1 = r1
			
			async def __async_init__(self) -> None:
				await asyncio.sleep(0.01)
			
			async def __di_cleanup_async__(self) -> None:
				cleanup_order.append("resource2")
		
		manager = DIManager()
		# Manually add to registry
		from di_manager.decorators import get_metadata
		manager._registry[AsyncResource1] = get_metadata(AsyncResource1)
		manager._registry[AsyncResource2] = get_metadata(AsyncResource2)
		
		await manager.start_application_async(AsyncResource2)
		await manager.shutdown_async()
		
		self.assertEqual(len(cleanup_order), 2)
		self.assertIn("resource1", cleanup_order)
		self.assertIn("resource2", cleanup_order)
	
	async def test_cleanup_continues_on_error(self) -> None:
		"""Test that cleanup continues even if one hook fails."""
		cleanup_called = []
		
		@managed(scope=Scope.SINGLETON, async_init=True)
		class FailingCleanup:
			def __init__(self) -> None:
				pass
			
			async def __async_init__(self) -> None:
				pass
			
			async def __di_cleanup_async__(self) -> None:
				cleanup_called.append("failing")
				raise RuntimeError("Cleanup failed!")
		
		@managed(scope=Scope.SINGLETON, async_init=True)
		class GoodCleanup:
			def __init__(self, fail: FailingCleanup) -> None:
				self.fail = fail
			
			async def __async_init__(self) -> None:
				pass
			
			async def __di_cleanup_async__(self) -> None:
				cleanup_called.append("good")
		
		manager = DIManager()
		# Manually add to registry
		from di_manager.decorators import get_metadata
		manager._registry[FailingCleanup] = get_metadata(FailingCleanup)
		manager._registry[GoodCleanup] = get_metadata(GoodCleanup)
		
		await manager.start_application_async(GoodCleanup)
		
		# Should not raise, but log warning
		with self.assertWarns(RuntimeWarning):
			await manager.shutdown_async()
		
		# Both cleanups should have been attempted
		self.assertIn("failing", cleanup_called)
		self.assertIn("good", cleanup_called)


class TestAsyncMocking(unittest.IsolatedAsyncioTestCase):
	"""Test async components with mocks."""
	
	async def test_mock_async_dependency(self) -> None:
		"""Test mocking async dependencies."""
		# Create async mock
		mock_service = AsyncMock()
		mock_service.fetch_data = AsyncMock(return_value={"key": "value"})
		
		# Test the mock
		result = await mock_service.fetch_data("test")
		self.assertEqual(result, {"key": "value"})
		
		# Verify async call was made
		mock_service.fetch_data.assert_awaited_once_with("test")
	
	async def test_mock_async_init(self) -> None:
		"""Test mocking __async_init__ calls."""
		init_called = False
		
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncService:
			def __init__(self) -> None:
				self.data = None
			
			async def __async_init__(self) -> None:
				nonlocal init_called
				init_called = True
				self.data = "initialized"
		
		manager = DIManager()
		# Manually add to registry
		from di_manager.decorators import get_metadata
		manager._registry[AsyncService] = get_metadata(AsyncService)
		
		instance = await manager._get_or_create_instance_async(AsyncService)
		
		self.assertTrue(init_called)
		self.assertEqual(instance.data, "initialized")


class TestAsyncConcurrency(unittest.IsolatedAsyncioTestCase):
	"""Test concurrent async operations."""
	
	async def test_concurrent_singleton_creation(self) -> None:
		"""Test that concurrent requests for singleton return same instance."""
		creation_count = 0
		
		@managed(scope=Scope.SINGLETON, async_init=True)
		class AsyncService:
			def __init__(self) -> None:
				nonlocal creation_count
				creation_count += 1
			
			async def __async_init__(self) -> None:
				await asyncio.sleep(0.1)
		
		manager = DIManager()
		# Manually add to registry
		from di_manager.decorators import get_metadata
		manager._registry[AsyncService] = get_metadata(AsyncService)
		
		# Request singleton concurrently
		results = await asyncio.gather(
			manager._get_or_create_instance_async(AsyncService),
			manager._get_or_create_instance_async(AsyncService),
			manager._get_or_create_instance_async(AsyncService),
		)
		
		# All should be the same instance
		self.assertIs(results[0], results[1])
		self.assertIs(results[1], results[2])
		
		# Should only be created once
		self.assertEqual(creation_count, 1)


class TestAsyncErrorHandling(unittest.IsolatedAsyncioTestCase):
	"""Test error handling in async scenarios."""
	
	async def test_async_init_error_propagates(self) -> None:
		"""Test that errors in __async_init__ propagate correctly."""
		@managed(scope=Scope.SINGLETON, async_init=True)
		class FailingAsyncService:
			def __init__(self) -> None:
				pass
			
			async def __async_init__(self) -> None:
				raise ValueError("Async init failed!")
		
		manager = DIManager()
		# Manually add to registry
		from di_manager.decorators import get_metadata
		manager._registry[FailingAsyncService] = get_metadata(FailingAsyncService)
		
		with self.assertRaises(ValueError) as context:
			await manager._get_or_create_instance_async(FailingAsyncService)
		
		self.assertIn("Async init failed", str(context.exception))
	
	async def test_unregistered_class_error(self) -> None:
		"""Test error when requesting unregistered async class."""
		@managed(scope=Scope.SINGLETON, async_init=True)
		class UnregisteredClass:
			def __init__(self) -> None:
				pass
			
			async def __async_init__(self) -> None:
				pass
		
		manager = DIManager()
		# Don't scan modules
		
		with self.assertRaises(ValueError) as context:
			await manager._get_or_create_instance_async(UnregisteredClass)
		
		self.assertIn("not registered", str(context.exception))


if __name__ == '__main__':
	unittest.main()
