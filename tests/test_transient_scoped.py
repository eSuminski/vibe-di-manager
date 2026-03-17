"""Tests for TRANSIENT and SCOPED scope functionality."""

import unittest
from di_manager import DIManager, managed, Scope


@managed(scope=Scope.TRANSIENT)
class TransientService:
	"""A service with transient scope - new instance each time."""
	
	def __init__(self) -> None:
		"""Initialize the service."""
		self.value = "transient"


@managed(scope=Scope.SCOPED)
class ScopedService:
	"""A service with scoped scope - one instance per scope."""
	
	def __init__(self) -> None:
		"""Initialize the service."""
		self.value = "scoped"


@managed(scope=Scope.SINGLETON)
class SingletonService:
	"""A service with singleton scope - one instance globally."""
	
	def __init__(self) -> None:
		"""Initialize the service."""
		self.value = "singleton"


@managed(scope=Scope.TRANSIENT)
class TransientWithDependency:
	"""A transient service that depends on a singleton."""
	
	def __init__(self, singleton: SingletonService) -> None:
		"""Initialize with dependency."""
		self.singleton = singleton


@managed(scope=Scope.SCOPED)
class ScopedWithDependency:
	"""A scoped service that depends on a singleton."""
	
	def __init__(self, singleton: SingletonService) -> None:
		"""Initialize with dependency."""
		self.singleton = singleton


@managed(scope=Scope.SINGLETON)
class SingletonWithTransient:
	"""A singleton service that depends on a transient."""
	
	def __init__(self, transient: TransientService) -> None:
		"""Initialize with transient dependency."""
		self.transient = transient


class TestTransientScope(unittest.TestCase):
	"""Test cases for TRANSIENT scope."""
	
	def setUp(self) -> None:
		"""Set up test dependencies."""
		self.manager = DIManager()
		self.manager.scan_modules(__name__)
	
	def test_transient_creates_new_instance_each_time(self) -> None:
		"""Test that transient scope creates a new instance each time."""
		instance1 = self.manager._get_or_create_instance(TransientService)
		instance2 = self.manager._get_or_create_instance(TransientService)
		
		# Should be different instances
		self.assertIsNot(instance1, instance2)
		self.assertEqual(instance1.value, "transient")
		self.assertEqual(instance2.value, "transient")
	
	def test_transient_with_singleton_dependency(self) -> None:
		"""Test that transient with singleton dependency works correctly."""
		instance1 = self.manager._get_or_create_instance(TransientWithDependency)
		instance2 = self.manager._get_or_create_instance(TransientWithDependency)
		
		# Transient instances should be different
		self.assertIsNot(instance1, instance2)
		
		# But their singleton dependencies should be the same
		self.assertIs(instance1.singleton, instance2.singleton)
	
	def test_singleton_with_transient_dependency(self) -> None:
		"""Test that singleton with transient dependency captures the transient."""
		instance1 = self.manager._get_or_create_instance(SingletonWithTransient)
		instance2 = self.manager._get_or_create_instance(SingletonWithTransient)
		
		# Singleton instances should be the same
		self.assertIs(instance1, instance2)
		
		# The transient dependency is captured once in the singleton
		self.assertIs(instance1.transient, instance2.transient)


class TestScopedScope(unittest.TestCase):
	"""Test cases for SCOPED scope."""
	
	def setUp(self) -> None:
		"""Set up test dependencies."""
		self.manager = DIManager()
		self.manager.scan_modules(__name__)
	
	def test_scoped_creates_one_instance_per_scope(self) -> None:
		"""Test that scoped scope creates one instance per scope."""
		# First scope
		with self.manager.create_scope():
			instance1 = self.manager._get_or_create_instance(ScopedService)
			instance2 = self.manager._get_or_create_instance(ScopedService)
			
			# Within same scope, should be same instance
			self.assertIs(instance1, instance2)
		
		# Second scope
		with self.manager.create_scope():
			instance3 = self.manager._get_or_create_instance(ScopedService)
			instance4 = self.manager._get_or_create_instance(ScopedService)
			
			# Within same scope, should be same instance
			self.assertIs(instance3, instance4)
			
			# But different from first scope
			self.assertIsNot(instance1, instance3)
	
	def test_scoped_without_scope_uses_default_scope(self) -> None:
		"""Test that scoped without a scope context uses the default scope."""
		instance1 = self.manager._get_or_create_instance(ScopedService)
		instance2 = self.manager._get_or_create_instance(ScopedService)
		
		# Without an explicit scope, the default scope is used (ContextVar default)
		# Within this default scope, instances are cached
		self.assertIs(instance1, instance2)
	
	def test_scoped_explicit_scope_differs_from_default(self) -> None:
		"""Test that explicit scope creates different instances from default scope."""
		# Get instance in default scope
		default_instance = self.manager._get_or_create_instance(ScopedService)
		
		# Get instance in explicit scope
		with self.manager.create_scope():
			scoped_instance = self.manager._get_or_create_instance(ScopedService)
			
			# Explicit scope should have different instance from default
			self.assertIsNot(default_instance, scoped_instance)
	
	def test_scoped_with_singleton_dependency(self) -> None:
		"""Test that scoped with singleton dependency works correctly."""
		with self.manager.create_scope():
			instance1 = self.manager._get_or_create_instance(ScopedWithDependency)
			instance2 = self.manager._get_or_create_instance(ScopedWithDependency)
			
			# Scoped instances should be the same within scope
			self.assertIs(instance1, instance2)
			
			# Singleton dependencies should be the same
			self.assertIs(instance1.singleton, instance2.singleton)
		
		with self.manager.create_scope():
			instance3 = self.manager._get_or_create_instance(ScopedWithDependency)
			
			# Different scope, different scoped instance
			self.assertIsNot(instance1, instance3)
			
			# But same singleton dependency
			self.assertIs(instance1.singleton, instance3.singleton)
	
	def test_nested_scopes(self) -> None:
		"""Test that nested scopes work correctly."""
		with self.manager.create_scope():
			instance1 = self.manager._get_or_create_instance(ScopedService)
			
			with self.manager.create_scope():
				instance2 = self.manager._get_or_create_instance(ScopedService)
				
				# Inner scope should have different instance
				self.assertIsNot(instance1, instance2)
				
				instance2_again = self.manager._get_or_create_instance(ScopedService)
				self.assertIs(instance2, instance2_again)
			
			# Back to outer scope
			instance1_again = self.manager._get_or_create_instance(ScopedService)
			self.assertIs(instance1, instance1_again)


class TestMixedScopes(unittest.TestCase):
	"""Test cases for mixing different scopes."""
	
	def setUp(self) -> None:
		"""Set up test dependencies."""
		self.manager = DIManager()
		self.manager.scan_modules(__name__)
	
	def test_all_scopes_together(self) -> None:
		"""Test that all three scopes work correctly together."""
		# Get singleton
		singleton1 = self.manager._get_or_create_instance(SingletonService)
		singleton2 = self.manager._get_or_create_instance(SingletonService)
		self.assertIs(singleton1, singleton2)
		
		# Get transient
		transient1 = self.manager._get_or_create_instance(TransientService)
		transient2 = self.manager._get_or_create_instance(TransientService)
		self.assertIsNot(transient1, transient2)
		
		# Get scoped
		with self.manager.create_scope():
			scoped1 = self.manager._get_or_create_instance(ScopedService)
			scoped2 = self.manager._get_or_create_instance(ScopedService)
			self.assertIs(scoped1, scoped2)
		
		with self.manager.create_scope():
			scoped3 = self.manager._get_or_create_instance(ScopedService)
			self.assertIsNot(scoped1, scoped3)


if __name__ == '__main__':
	unittest.main()
