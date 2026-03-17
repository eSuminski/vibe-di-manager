"""Tests for TRANSIENT and SCOPED scopes with async initialization."""

import unittest
import asyncio
from di_manager import DIManager, managed, Scope


@managed(scope=Scope.TRANSIENT, async_init=True)
class AsyncTransientService:
	"""An async transient service."""
	
	def __init__(self) -> None:
		"""Initialize the service."""
		self.value = None
	
	async def __async_init__(self) -> None:
		"""Async initialization."""
		await asyncio.sleep(0.01)  # Simulate async work
		self.value = "async_transient"


@managed(scope=Scope.SCOPED, async_init=True)
class AsyncScopedService:
	"""An async scoped service."""
	
	def __init__(self) -> None:
		"""Initialize the service."""
		self.value = None
	
	async def __async_init__(self) -> None:
		"""Async initialization."""
		await asyncio.sleep(0.01)  # Simulate async work
		self.value = "async_scoped"


@managed(scope=Scope.SINGLETON, async_init=True)
class AsyncSingletonService:
	"""An async singleton service."""
	
	def __init__(self) -> None:
		"""Initialize the service."""
		self.value = None
	
	async def __async_init__(self) -> None:
		"""Async initialization."""
		await asyncio.sleep(0.01)  # Simulate async work
		self.value = "async_singleton"


class TestAsyncTransientScope(unittest.TestCase):
	"""Test cases for async TRANSIENT scope."""
	
	def setUp(self) -> None:
		"""Set up test dependencies."""
		self.manager = DIManager()
		self.manager.scan_modules(__name__)
	
	def test_async_transient_creates_new_instance_each_time(self) -> None:
		"""Test that async transient scope creates a new instance each time."""
		async def run_test() -> None:
			instance1 = await self.manager._get_or_create_instance_async(AsyncTransientService)
			instance2 = await self.manager._get_or_create_instance_async(AsyncTransientService)
			
			# Should be different instances
			self.assertIsNot(instance1, instance2)
			self.assertEqual(instance1.value, "async_transient")
			self.assertEqual(instance2.value, "async_transient")
		
		asyncio.run(run_test())


class TestAsyncScopedScope(unittest.TestCase):
	"""Test cases for async SCOPED scope."""
	
	def setUp(self) -> None:
		"""Set up test dependencies."""
		self.manager = DIManager()
		self.manager.scan_modules(__name__)
	
	def test_async_scoped_creates_one_instance_per_scope(self) -> None:
		"""Test that async scoped scope creates one instance per scope."""
		async def run_test() -> None:
			# First scope
			async with self.manager.create_scope():
				instance1 = await self.manager._get_or_create_instance_async(AsyncScopedService)
				instance2 = await self.manager._get_or_create_instance_async(AsyncScopedService)
				
				# Within same scope, should be same instance
				self.assertIs(instance1, instance2)
				self.assertEqual(instance1.value, "async_scoped")
			
			# Second scope
			async with self.manager.create_scope():
				instance3 = await self.manager._get_or_create_instance_async(AsyncScopedService)
				instance4 = await self.manager._get_or_create_instance_async(AsyncScopedService)
				
				# Within same scope, should be same instance
				self.assertIs(instance3, instance4)
				
				# But different from first scope
				self.assertIsNot(instance1, instance3)
		
		asyncio.run(run_test())
	
	def test_async_singleton_remains_singleton(self) -> None:
		"""Test that async singleton scope still creates only one instance."""
		async def run_test() -> None:
			instance1 = await self.manager._get_or_create_instance_async(AsyncSingletonService)
			instance2 = await self.manager._get_or_create_instance_async(AsyncSingletonService)
			
			# Should be same instance
			self.assertIs(instance1, instance2)
			self.assertEqual(instance1.value, "async_singleton")
		
		asyncio.run(run_test())


if __name__ == '__main__':
	unittest.main()
