"""Tests for the DependencyResolver."""

import unittest
from di_manager.resolver import DependencyResolver
from di_manager.metadata import ClassMetadata
from di_manager.scopes import Scope
from di_manager.exceptions import CircularDependencyError, DependencyResolutionError


class A:
	"""Test class A."""
	pass


class B:
	"""Test class B."""
	pass


class C:
	"""Test class C."""
	pass


class D:
	"""Test class D."""
	pass


class TestDependencyResolver(unittest.TestCase):
	"""Test cases for the DependencyResolver."""
	
	def test_validate_dependencies_with_no_dependencies(self) -> None:
		"""Test validation succeeds for classes with no dependencies."""
		registry = {
			A: ClassMetadata(cls=A, scope=Scope.SINGLETON, dependencies=[], dependency_names=[]),
			B: ClassMetadata(cls=B, scope=Scope.SINGLETON, dependencies=[], dependency_names=[]),
		}
		
		resolver = DependencyResolver(registry)
		# Should not raise any exception
		resolver.validate_dependencies()
	
	def test_validate_dependencies_with_valid_chain(self) -> None:
		"""Test validation succeeds for valid dependency chain."""
		# A -> B -> C (A depends on B, B depends on C, C has no deps)
		registry = {
			C: ClassMetadata(cls=C, scope=Scope.SINGLETON, dependencies=[], dependency_names=[]),
			B: ClassMetadata(cls=B, scope=Scope.SINGLETON, dependencies=[C], dependency_names=["c"]),
			A: ClassMetadata(cls=A, scope=Scope.SINGLETON, dependencies=[B], dependency_names=["b"]),
		}
		
		resolver = DependencyResolver(registry)
		resolver.validate_dependencies()
	
	def test_validate_dependencies_with_missing_dependency(self) -> None:
		"""Test validation fails when a dependency is not registered."""
		# A depends on B, but B is not in registry
		registry = {
			A: ClassMetadata(cls=A, scope=Scope.SINGLETON, dependencies=[B], dependency_names=["b"]),
		}
		
		resolver = DependencyResolver(registry)
		
		with self.assertRaises(DependencyResolutionError) as context:
			resolver.validate_dependencies()
		
		self.assertIn("B", str(context.exception))
		self.assertIn("A", str(context.exception))
	
	def test_detect_circular_dependency_direct(self) -> None:
		"""Test detection of direct circular dependency (A -> B -> A)."""
		# A depends on B, B depends on A
		registry = {
			A: ClassMetadata(cls=A, scope=Scope.SINGLETON, dependencies=[B], dependency_names=["b"]),
			B: ClassMetadata(cls=B, scope=Scope.SINGLETON, dependencies=[A], dependency_names=["a"]),
		}
		
		resolver = DependencyResolver(registry)
		
		with self.assertRaises(CircularDependencyError) as context:
			resolver.validate_dependencies()
		
		error_msg = str(context.exception)
		self.assertIn("Circular dependency", error_msg)
	
	def test_detect_circular_dependency_indirect(self) -> None:
		"""Test detection of indirect circular dependency (A -> B -> C -> A)."""
		# A depends on B, B depends on C, C depends on A
		registry = {
			A: ClassMetadata(cls=A, scope=Scope.SINGLETON, dependencies=[B], dependency_names=["b"]),
			B: ClassMetadata(cls=B, scope=Scope.SINGLETON, dependencies=[C], dependency_names=["c"]),
			C: ClassMetadata(cls=C, scope=Scope.SINGLETON, dependencies=[A], dependency_names=["a"]),
		}
		
		resolver = DependencyResolver(registry)
		
		with self.assertRaises(CircularDependencyError) as context:
			resolver.validate_dependencies()
		
		self.assertIn("Circular dependency", str(context.exception))
	
	def test_get_instantiation_order_simple(self) -> None:
		"""Test instantiation order for simple dependency chain."""
		# A depends on B, B has no deps
		# Expected order: [B, A]
		registry = {
			B: ClassMetadata(cls=B, scope=Scope.SINGLETON, dependencies=[], dependency_names=[]),
			A: ClassMetadata(cls=A, scope=Scope.SINGLETON, dependencies=[B], dependency_names=["b"]),
		}
		
		resolver = DependencyResolver(registry)
		order = resolver.get_instantiation_order()
		
		# B must come before A
		self.assertEqual(len(order), 2)
		self.assertIn(B, order)
		self.assertIn(A, order)
		self.assertLess(order.index(B), order.index(A))
	
	def test_get_instantiation_order_complex(self) -> None:
		"""Test instantiation order for complex dependency graph."""
		# D has no deps
		# C depends on D
		# B depends on C and D
		# A depends on B
		# Expected: D before C, C before B, B before A
		registry = {
			D: ClassMetadata(cls=D, scope=Scope.SINGLETON, dependencies=[], dependency_names=[]),
			C: ClassMetadata(cls=C, scope=Scope.SINGLETON, dependencies=[D], dependency_names=["d"]),
			B: ClassMetadata(cls=B, scope=Scope.SINGLETON, dependencies=[C, D], dependency_names=["c", "d"]),
			A: ClassMetadata(cls=A, scope=Scope.SINGLETON, dependencies=[B], dependency_names=["b"]),
		}
		
		resolver = DependencyResolver(registry)
		order = resolver.get_instantiation_order()
		
		# Verify all classes are in the order
		self.assertEqual(len(order), 4)
		
		# Verify dependencies come before dependents
		self.assertLess(order.index(D), order.index(C))
		self.assertLess(order.index(C), order.index(B))
		self.assertLess(order.index(D), order.index(B))
		self.assertLess(order.index(B), order.index(A))
	
	def test_get_dependencies_for(self) -> None:
		"""Test getting dependencies for a specific class."""
		registry = {
			B: ClassMetadata(cls=B, scope=Scope.SINGLETON, dependencies=[], dependency_names=[]),
			C: ClassMetadata(cls=C, scope=Scope.SINGLETON, dependencies=[], dependency_names=[]),
			A: ClassMetadata(cls=A, scope=Scope.SINGLETON, dependencies=[B, C], dependency_names=["b", "c"]),
		}
		
		resolver = DependencyResolver(registry)
		deps = resolver.get_dependencies_for(A)
		
		self.assertEqual(deps, [B, C])
	
	def test_get_dependencies_for_unregistered_class(self) -> None:
		"""Test getting dependencies for unregistered class raises error."""
		registry = {
			A: ClassMetadata(cls=A, scope=Scope.SINGLETON, dependencies=[], dependency_names=[]),
		}
		
		resolver = DependencyResolver(registry)
		
		with self.assertRaises(ValueError) as context:
			resolver.get_dependencies_for(B)
		
		self.assertIn("not registered", str(context.exception))
	
	def test_deep_dependency_chain(self) -> None:
		"""Test that resolver handles very deep dependency chains without recursion errors."""
		# Create a chain of 150 classes: Class0 -> Class1 -> Class2 -> ... -> Class149
		# This tests that the iterative algorithm can handle deep chains without hitting
		# Python's recursion limit (typically 1000)
		registry = {}
		
		prev_cls = None
		for i in range(150):
			# Generate unique class name
			cls_name = f"DeepChainClass{i}"
			
			if prev_cls is None:
				# First class has no dependencies
				cls = type(cls_name, (), {})
				metadata = ClassMetadata(
					cls=cls,
					scope=Scope.SINGLETON,
					dependencies=[],
					dependency_names=[]
				)
			else:
				# Each subsequent class depends on the previous one
				cls = type(cls_name, (), {})
				metadata = ClassMetadata(
					cls=cls,
					scope=Scope.SINGLETON,
					dependencies=[prev_cls],
					dependency_names=['dep']
				)
			
			registry[cls] = metadata
			prev_cls = cls
		
		# Should not raise RecursionError
		resolver = DependencyResolver(registry)
		resolver.validate_dependencies()
		
		# Get instantiation order
		order = resolver.get_instantiation_order()
		
		# Verify all classes are in the order
		self.assertEqual(len(order), 150)
		
		# Verify dependencies come before their dependents
		for i in range(1, len(order)):
			# Each class should appear after its dependency
			cls = order[i]
			metadata = registry[cls]
			if metadata.dependencies:
				dep_cls = metadata.dependencies[0]
				dep_index = order.index(dep_cls)
				self.assertLess(dep_index, i, 
					f"Dependency {dep_cls.__name__} should come before {cls.__name__}")


if __name__ == '__main__':
	unittest.main()
