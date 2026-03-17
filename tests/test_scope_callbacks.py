"""
Tests for scope lifecycle callbacks.

Tests the __di_scope_enter__ and __di_scope_exit__ hooks for SCOPED dependencies.
"""

import unittest
import asyncio
from di_manager import DIManager, managed, Scope


# Module-level tracking for test assertions
test_calls = []


def reset_calls():
	"""Reset the test calls tracker."""
	global test_calls
	test_calls = []


# Test fixtures: SCOPED classes with callbacks
@managed(scope=Scope.SCOPED)
class ScopedWithEnter:
	"""Scoped class with enter hook."""
	def __init__(self) -> None:
		self.value = "initial"
	
	def __di_scope_enter__(self) -> None:
		test_calls.append("enter")
		self.value = "entered"


@managed(scope=Scope.SCOPED)
class ScopedWithExit:
	"""Scoped class with exit hook."""
	def __init__(self) -> None:
		pass
	
	def __di_scope_exit__(self) -> None:
		test_calls.append("exit")


@managed(scope=Scope.SCOPED)
class ScopedWithBoth:
	"""Scoped class with both enter and exit hooks."""
	def __init__(self) -> None:
		pass
	
	def __di_scope_enter__(self) -> None:
		test_calls.append("enter")
	
	def __di_scope_exit__(self) -> None:
		test_calls.append("exit")


@managed(scope=Scope.SCOPED)
class ScopedDependency:
	"""A scoped dependency."""
	def __init__(self) -> None:
		pass
	
	def __di_scope_enter__(self) -> None:
		test_calls.append("dep_enter")
	
	def __di_scope_exit__(self) -> None:
		test_calls.append("dep_exit")


@managed(scope=Scope.SCOPED)
class ScopedWithDependency:
	"""Scoped class that depends on another scoped class."""
	def __init__(self, dep: ScopedDependency) -> None:
		self.dep = dep
	
	def __di_scope_enter__(self) -> None:
		test_calls.append("main_enter")
	
	def __di_scope_exit__(self) -> None:
		test_calls.append("main_exit")


@managed(scope=Scope.SINGLETON)
class SingletonWithHooks:
	"""Singleton class with scope hooks (should not be called)."""
	def __init__(self) -> None:
		pass
	
	def __di_scope_enter__(self) -> None:
		test_calls.append("singleton_enter")
	
	def __di_scope_exit__(self) -> None:
		test_calls.append("singleton_exit")


@managed(scope=Scope.TRANSIENT)
class TransientWithHooks:
	"""Transient class with scope hooks (should not be called)."""
	def __init__(self) -> None:
		pass
	
	def __di_scope_enter__(self) -> None:
		test_calls.append("transient_enter")
	
	def __di_scope_exit__(self) -> None:
		test_calls.append("transient_exit")


@managed(scope=Scope.SCOPED)
class ScopedEnterThrows:
	"""Scoped class where enter hook throws."""
	def __init__(self) -> None:
		self.created = True
	
	def __di_scope_enter__(self) -> None:
		raise RuntimeError("Enter failed")


@managed(scope=Scope.SCOPED)
class ScopedExitThrows:
	"""Scoped class where exit hook throws."""
	def __init__(self) -> None:
		pass
	
	def __di_scope_exit__(self) -> None:
		raise RuntimeError("Exit failed")


# Async test fixtures
@managed(scope=Scope.SCOPED, async_init=True)
class AsyncScopedWithEnter:
	"""Async scoped class with async enter hook."""
	def __init__(self) -> None:
		self.value = "initial"
	
	async def __async_init__(self) -> None:
		pass
	
	async def __di_scope_enter_async__(self) -> None:
		test_calls.append("async_enter")
		self.value = "async_entered"


@managed(scope=Scope.SCOPED, async_init=True)
class AsyncScopedWithExit:
	"""Async scoped class with async exit hook."""
	def __init__(self) -> None:
		pass
	
	async def __async_init__(self) -> None:
		pass
	
	async def __di_scope_exit_async__(self) -> None:
		test_calls.append("async_exit")


@managed(scope=Scope.SCOPED, async_init=True)
class AsyncScopedWithSyncHooks:
	"""Async scoped class with sync hooks (fallback)."""
	def __init__(self) -> None:
		pass
	
	async def __async_init__(self) -> None:
		pass
	
	def __di_scope_enter__(self) -> None:
		test_calls.append("sync_enter_fallback")
	
	def __di_scope_exit__(self) -> None:
		test_calls.append("sync_exit_fallback")


@managed(scope=Scope.SCOPED, async_init=True)
class AsyncScopedWithBothHooks:
	"""Async scoped class with both sync and async hooks."""
	def __init__(self) -> None:
		pass
	
	async def __async_init__(self) -> None:
		pass
	
	def __di_scope_enter__(self) -> None:
		test_calls.append("sync_enter")
	
	async def __di_scope_enter_async__(self) -> None:
		test_calls.append("async_enter_preferred")
	
	def __di_scope_exit__(self) -> None:
		test_calls.append("sync_exit")
	
	async def __di_scope_exit_async__(self) -> None:
		test_calls.append("async_exit_preferred")


class TestScopeCallbacks(unittest.TestCase):
	"""Test scope lifecycle callbacks."""
	
	def setUp(self) -> None:
		"""Set up a fresh manager for each test."""
		reset_calls()
		self.manager = DIManager()
		self.manager.scan_modules(__name__)
	
	def test_scope_enter_hook_called(self) -> None:
		"""Test that __di_scope_enter__ is called when a scoped instance is created."""
		with self.manager.create_scope():
			instance = self.manager.start_application(ScopedWithEnter)
			self.assertEqual(["enter"], test_calls)
			self.assertEqual(instance.value, "entered")
	
	def test_scope_exit_hook_called(self) -> None:
		"""Test that __di_scope_exit__ is called when the scope exits."""
		with self.manager.create_scope():
			instance = self.manager.start_application(ScopedWithExit)
		
		self.assertEqual(["exit"], test_calls)
	
	def test_scope_enter_exit_order(self) -> None:
		"""Test that enter is called before exit."""
		with self.manager.create_scope():
			instance = self.manager.start_application(ScopedWithBoth)
		
		self.assertEqual(["enter", "exit"], test_calls)
	
	def test_multiple_scoped_instances_get_hooks_called(self) -> None:
		"""Test that all scoped instances get their hooks called."""
		with self.manager.create_scope():
			instance = self.manager.start_application(ScopedWithDependency)
		
		# Both dependency and main instance should have hooks called
		self.assertIn("dep_enter", test_calls)
		self.assertIn("dep_exit", test_calls)
		self.assertIn("main_enter", test_calls)
		self.assertIn("main_exit", test_calls)
	
	def test_scope_hooks_not_called_on_singleton(self) -> None:
		"""Test that scope hooks are not called on SINGLETON instances."""
		with self.manager.create_scope():
			instance = self.manager.start_application(SingletonWithHooks)
		
		# No hooks should be called for singletons
		self.assertEqual([], test_calls)
	
	def test_scope_hooks_not_called_on_transient(self) -> None:
		"""Test that scope hooks are not called on TRANSIENT instances."""
		with self.manager.create_scope():
			instance = self.manager.start_application(TransientWithHooks)
		
		# No hooks should be called for transients
		self.assertEqual([], test_calls)
	
	def test_scope_enter_called_once_per_instance(self) -> None:
		"""Test that __di_scope_enter__ is only called once per instance in a scope."""
		with self.manager.create_scope():
			instance1 = self.manager.start_application(ScopedWithEnter)
			instance2 = self.manager.start_application(ScopedWithEnter)
			# Should be the same instance
			self.assertIs(instance1, instance2)
		
		# Enter should only be called once
		self.assertEqual(["enter"], test_calls)
	
	def test_scope_hooks_isolated_between_scopes(self) -> None:
		"""Test that different scopes get separate instances and hook calls."""
		reset_calls()
		
		with self.manager.create_scope():
			instance1 = self.manager.start_application(ScopedWithEnter)
			id1 = id(instance1)
		
		self.assertEqual(["enter"], test_calls)
		reset_calls()
		
		with self.manager.create_scope():
			instance2 = self.manager.start_application(ScopedWithEnter)
			id2 = id(instance2)
		
		# Different instances
		self.assertNotEqual(id1, id2)
		# Enter called again for new scope
		self.assertEqual(["enter"], test_calls)
	
	def test_scope_exit_called_even_on_exception(self) -> None:
		"""Test that __di_scope_exit__ is called even when an exception occurs."""
		try:
			with self.manager.create_scope():
				instance = self.manager.start_application(ScopedWithExit)
				raise ValueError("Test exception")
		except ValueError:
			pass
		
		# Exit should still be called
		self.assertEqual(["exit"], test_calls)
	
	def test_scope_enter_exception_handled(self) -> None:
		"""Test that exceptions in __di_scope_enter__ are caught and logged."""
		# Should not raise, exception should be caught
		with self.manager.create_scope():
			instance = self.manager.start_application(ScopedEnterThrows)
			# Instance should still be created
			self.assertTrue(instance.created)
	
	def test_scope_exit_exception_handled(self) -> None:
		"""Test that exceptions in __di_scope_exit__ are caught and logged."""
		# Should not raise, exception should be caught
		with self.manager.create_scope():
			instance = self.manager.start_application(ScopedExitThrows)
		# Should exit cleanly despite exception in hook


class TestAsyncScopeCallbacks(unittest.TestCase):
	"""Test async scope lifecycle callbacks."""
	
	def setUp(self) -> None:
		"""Set up a fresh manager for each test."""
		reset_calls()
		self.manager = DIManager()
		self.manager.scan_modules(__name__)
	
	def test_async_scope_enter_hook_called(self) -> None:
		"""Test that __di_scope_enter_async__ is called."""
		async def run_test():
			async with self.manager.create_scope():
				instance = await self.manager.start_application_async(AsyncScopedWithEnter)
				self.assertEqual(["async_enter"], test_calls)
				self.assertEqual(instance.value, "async_entered")
		
		asyncio.run(run_test())
	
	def test_async_scope_exit_hook_called(self) -> None:
		"""Test that __di_scope_exit_async__ is called on scope exit."""
		async def run_test():
			async with self.manager.create_scope():
				instance = await self.manager.start_application_async(AsyncScopedWithExit)
			
			self.assertEqual(["async_exit"], test_calls)
		
		asyncio.run(run_test())
	
	def test_async_scope_fallback_to_sync_hooks(self) -> None:
		"""Test that sync hooks are called if async hooks are not defined."""
		async def run_test():
			async with self.manager.create_scope():
				instance = await self.manager.start_application_async(AsyncScopedWithSyncHooks)
			
			# Sync hooks should be called
			self.assertEqual(["sync_enter_fallback", "sync_exit_fallback"], test_calls)
		
		asyncio.run(run_test())
	
	def test_async_scope_prefer_async_over_sync(self) -> None:
		"""Test that async hooks are preferred over sync hooks when both exist."""
		async def run_test():
			async with self.manager.create_scope():
				instance = await self.manager.start_application_async(AsyncScopedWithBothHooks)
			
			# Only async hooks should be called
			self.assertEqual(["async_enter_preferred", "async_exit_preferred"], test_calls)
		
		asyncio.run(run_test())


if __name__ == "__main__":
	unittest.main()
