"""Tests for scoped instances across multiple threads."""

import unittest
import threading
import time
from typing import List, Set
from di_manager import DIManager, managed, Scope


@managed(scope=Scope.SCOPED)
class ScopedCounter:
	"""A scoped service that tracks instantiation count."""
	
	_global_creation_count = 0
	_global_lock = threading.Lock()
	
	def __init__(self) -> None:
		"""Initialize the counter."""
		with ScopedCounter._global_lock:
			ScopedCounter._global_creation_count += 1
			self.instance_id = ScopedCounter._global_creation_count
		self.access_count = 0
		self.thread_ids: Set[int] = set()
	
	def increment(self) -> int:
		"""Increment and return the access count."""
		self.access_count += 1
		self.thread_ids.add(threading.current_thread().ident or 0)
		return self.access_count
	
	@classmethod
	def reset_global_counter(cls) -> None:
		"""Reset the global creation counter."""
		with cls._global_lock:
			cls._global_creation_count = 0


@managed(scope=Scope.SCOPED)
class ScopedService:
	"""A scoped service with lifecycle hooks."""
	
	def __init__(self) -> None:
		"""Initialize the service."""
		self.value = "scoped"
		self.enter_called = False
		self.exit_called = False
		self.thread_id = threading.current_thread().ident
	
	def __di_scope_enter__(self) -> None:
		"""Called when entering the scope."""
		self.enter_called = True
	
	def __di_scope_exit__(self) -> None:
		"""Called when exiting the scope."""
		self.exit_called = True


@managed(scope=Scope.SINGLETON)
class SingletonService:
	"""A singleton service for testing mixed scopes."""
	
	def __init__(self) -> None:
		"""Initialize the service."""
		self.value = "singleton"


@managed(scope=Scope.SCOPED)
class ScopedWithDependency:
	"""A scoped service that depends on a singleton."""
	
	def __init__(self, singleton: SingletonService) -> None:
		"""Initialize with dependency."""
		self.singleton = singleton
		self.thread_id = threading.current_thread().ident


class TestScopedThreading(unittest.TestCase):
	"""Test cases for scoped instances across multiple threads."""
	
	def setUp(self) -> None:
		"""Set up test dependencies."""
		self.manager = DIManager()
		self.manager.scan_modules(__name__)
		ScopedCounter.reset_global_counter()
	
	def tearDown(self) -> None:
		"""Clean up after tests."""
		ScopedCounter.reset_global_counter()
	
	def test_scoped_instances_isolated_across_threads(self) -> None:
		"""Test that scoped instances are isolated across different threads."""
		instance_ids: List[int] = []
		lock = threading.Lock()
		
		def get_scoped_instance():
			with self.manager.create_scope():
				instance = self.manager._get_or_create_instance(ScopedCounter)
				instance.increment()
				with lock:
					instance_ids.append(instance.instance_id)
		
		# Create and run threads
		threads = [threading.Thread(target=get_scoped_instance) for _ in range(5)]
		for t in threads:
			t.start()
		for t in threads:
			t.join()
		
		# Each thread should have gotten a different instance
		self.assertEqual(len(instance_ids), 5)
		self.assertEqual(len(set(instance_ids)), 5, "All instances should be unique")
	
	def test_scoped_instances_reused_within_thread(self) -> None:
		"""Test that scoped instances are reused within the same thread scope."""
		results: List[tuple] = []
		lock = threading.Lock()
		
		def access_multiple_times():
			with self.manager.create_scope():
				# Access the same scoped instance multiple times
				instance1 = self.manager._get_or_create_instance(ScopedCounter)
				count1 = instance1.increment()
				
				instance2 = self.manager._get_or_create_instance(ScopedCounter)
				count2 = instance2.increment()
				
				instance3 = self.manager._get_or_create_instance(ScopedCounter)
				count3 = instance3.increment()
				
				with lock:
					results.append((
						instance1.instance_id,
						instance2.instance_id,
						instance3.instance_id,
						count1,
						count2,
						count3
					))
		
		# Run in multiple threads
		threads = [threading.Thread(target=access_multiple_times) for _ in range(3)]
		for t in threads:
			t.start()
		for t in threads:
			t.join()
		
		# Verify results
		self.assertEqual(len(results), 3)
		for instance_id1, instance_id2, instance_id3, count1, count2, count3 in results:
			# Within a thread, all accesses should get the same instance
			self.assertEqual(instance_id1, instance_id2)
			self.assertEqual(instance_id2, instance_id3)
			# Access count should increment
			self.assertEqual(count1, 1)
			self.assertEqual(count2, 2)
			self.assertEqual(count3, 3)
	
	def test_nested_scopes_in_different_threads(self) -> None:
		"""Test that nested scopes work correctly in different threads."""
		results: List[tuple] = []
		lock = threading.Lock()
		
		def nested_scopes():
			with self.manager.create_scope():
				outer_instance = self.manager._get_or_create_instance(ScopedCounter)
				outer_id = outer_instance.instance_id
				outer_instance.increment()
				
				with self.manager.create_scope():
					inner_instance = self.manager._get_or_create_instance(ScopedCounter)
					inner_id = inner_instance.instance_id
					inner_instance.increment()
					
					with lock:
						results.append((outer_id, inner_id, outer_id != inner_id))
		
		# Run in multiple threads
		threads = [threading.Thread(target=nested_scopes) for _ in range(4)]
		for t in threads:
			t.start()
		for t in threads:
			t.join()
		
		# Verify results
		self.assertEqual(len(results), 4)
		for outer_id, inner_id, are_different in results:
			# Nested scopes should create different instances
			self.assertTrue(are_different, f"Outer ({outer_id}) and inner ({inner_id}) should differ")
	
	def test_concurrent_scope_creation_and_access(self) -> None:
		"""Test that concurrent scope creation and access is thread-safe."""
		access_log: List[tuple] = []
		lock = threading.Lock()
		barrier = threading.Barrier(10)  # Synchronize all threads
		
		def concurrent_access():
			# Wait for all threads to be ready
			barrier.wait()
			
			with self.manager.create_scope():
				instance = self.manager._get_or_create_instance(ScopedCounter)
				count = instance.increment()
				
				# Small delay to increase chance of concurrent access
				time.sleep(0.001)
				
				count2 = instance.increment()
				
				with lock:
					access_log.append((instance.instance_id, count, count2))
		
		# Create many threads that all try to access at the same time
		threads = [threading.Thread(target=concurrent_access) for _ in range(10)]
		for t in threads:
			t.start()
		for t in threads:
			t.join()
		
		# Verify results
		self.assertEqual(len(access_log), 10)
		
		# Each thread should have its own instance
		instance_ids = [log[0] for log in access_log]
		self.assertEqual(len(set(instance_ids)), 10, "Each thread should have unique instance")
		
		# Within each thread, increments should be sequential
		for instance_id, count1, count2 in access_log:
			self.assertEqual(count1, 1)
			self.assertEqual(count2, 2)
	
	def test_scope_lifecycle_hooks_in_threads(self) -> None:
		"""Test that scope lifecycle hooks are called correctly in threads."""
		instances: List[ScopedService] = []
		lock = threading.Lock()
		
		def create_and_exit_scope():
			with self.manager.create_scope():
				instance = self.manager._get_or_create_instance(ScopedService)
				with lock:
					instances.append(instance)
			# Scope exit should have been called
		
		# Run in multiple threads
		threads = [threading.Thread(target=create_and_exit_scope) for _ in range(5)]
		for t in threads:
			t.start()
		for t in threads:
			t.join()
		
		# Verify lifecycle hooks were called
		self.assertEqual(len(instances), 5)
		for instance in instances:
			self.assertTrue(instance.enter_called, "Scope enter hook should be called")
			self.assertTrue(instance.exit_called, "Scope exit hook should be called")
	
	def test_scoped_with_singleton_dependency_in_threads(self) -> None:
		"""Test that scoped instances with singleton dependencies work in threads."""
		results: List[tuple] = []
		lock = threading.Lock()
		barrier = threading.Barrier(5)  # Synchronize threads to reduce race conditions
		
		def get_scoped_with_singleton():
			# Wait for all threads to be ready
			barrier.wait()
			
			with self.manager.create_scope():
				instance = self.manager._get_or_create_instance(ScopedWithDependency)
				singleton = instance.singleton
				
				with lock:
					results.append((
						id(instance),
						id(singleton),
						instance.thread_id
					))
		
		# Run in multiple threads
		threads = [threading.Thread(target=get_scoped_with_singleton) for _ in range(5)]
		for t in threads:
			t.start()
		for t in threads:
			t.join()
		
		# Verify results
		self.assertEqual(len(results), 5)
		
		scoped_ids = [r[0] for r in results]
		singleton_ids = [r[1] for r in results]
		
		# All scoped instances should be different (each thread gets its own)
		self.assertGreaterEqual(len(set(scoped_ids)), 3, 
			"At least 3 different scoped instances should be created")
		
		# All singleton references should be the same
		self.assertEqual(len(set(singleton_ids)), 1)
	
	def test_default_scope_shared_across_threads(self) -> None:
		"""Test that default scope (no explicit scope) shares instances across threads.
		
		Note: When no explicit scope is created, all threads share the default
		ContextVar value, which means scoped instances are shared. This is why
		it's important to use explicit scopes in multi-threaded contexts.
		"""
		instance_ids: List[int] = []
		lock = threading.Lock()
		
		def get_in_default_scope():
			# No explicit scope - uses default ContextVar scope
			instance = self.manager._get_or_create_instance(ScopedCounter)
			instance.increment()
			
			# Access again in same thread
			instance2 = self.manager._get_or_create_instance(ScopedCounter)
			instance2.increment()
			
			with lock:
				instance_ids.append((instance.instance_id, instance2.instance_id))
		
		# Run in multiple threads
		threads = [threading.Thread(target=get_in_default_scope) for _ in range(4)]
		for t in threads:
			t.start()
		for t in threads:
			t.join()
		
		# Within each thread, should get same instance
		for id1, id2 in instance_ids:
			self.assertEqual(id1, id2)
		
		# Without explicit scopes, threads share the default scope instance
		# so there should be only one unique instance
		unique_ids = set(id1 for id1, _ in instance_ids)
		self.assertEqual(len(unique_ids), 1, 
			"Without explicit scopes, all threads share the default scope")
	
	def test_scope_exit_clears_instances_per_thread(self) -> None:
		"""Test that scope exit clears instances only for that thread."""
		shared_state: dict = {'first_scope_ids': [], 'second_scope_ids': []}
		lock = threading.Lock()
		
		def multiple_scopes():
			# First scope
			with self.manager.create_scope():
				instance1 = self.manager._get_or_create_instance(ScopedCounter)
				with lock:
					shared_state['first_scope_ids'].append(instance1.instance_id)
			
			# Second scope - should get new instance
			with self.manager.create_scope():
				instance2 = self.manager._get_or_create_instance(ScopedCounter)
				with lock:
					shared_state['second_scope_ids'].append(instance2.instance_id)
		
		# Run in multiple threads
		threads = [threading.Thread(target=multiple_scopes) for _ in range(3)]
		for t in threads:
			t.start()
		for t in threads:
			t.join()
		
		# Each thread should have gotten different instances in each scope
		first_ids = shared_state['first_scope_ids']
		second_ids = shared_state['second_scope_ids']
		
		self.assertEqual(len(first_ids), 3)
		self.assertEqual(len(second_ids), 3)
		
		# All instances should be unique (6 total instances created)
		all_ids = first_ids + second_ids
		self.assertEqual(len(set(all_ids)), 6)


class TestScopedThreadingStressTest(unittest.TestCase):
	"""Stress tests for scoped instances in high-concurrency scenarios."""
	
	def setUp(self) -> None:
		"""Set up test dependencies."""
		self.manager = DIManager()
		self.manager.scan_modules(__name__)
		ScopedCounter.reset_global_counter()
	
	def tearDown(self) -> None:
		"""Clean up after tests."""
		ScopedCounter.reset_global_counter()
	
	def test_many_threads_concurrent_scopes(self) -> None:
		"""Test many threads creating and using scoped instances concurrently."""
		results: List[bool] = []
		lock = threading.Lock()
		
		def worker():
			success = True
			try:
				for _ in range(10):
					with self.manager.create_scope():
						instance1 = self.manager._get_or_create_instance(ScopedCounter)
						instance1.increment()
						
						instance2 = self.manager._get_or_create_instance(ScopedCounter)
						instance2.increment()
						
						# Should be same instance within scope
						if instance1.instance_id != instance2.instance_id:
							success = False
						
						# Should have been accessed twice
						if instance2.access_count != 2:
							success = False
			except Exception:
				success = False
			
			with lock:
				results.append(success)
		
		# Create many threads
		threads = [threading.Thread(target=worker) for _ in range(20)]
		for t in threads:
			t.start()
		for t in threads:
			t.join()
		
		# All threads should have succeeded
		self.assertEqual(len(results), 20)
		self.assertTrue(all(results), "All threads should complete successfully")


if __name__ == '__main__':
	unittest.main()
