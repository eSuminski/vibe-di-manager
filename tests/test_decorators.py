"""Tests for the @managed decorator."""

import unittest
from di_manager.decorators import managed, get_metadata, is_managed
from di_manager.scopes import Scope
from di_manager.exceptions import MissingTypeHintError


class TestManagedDecorator(unittest.TestCase):
	"""Test cases for the @managed decorator."""
	
	def test_decorator_with_no_dependencies(self) -> None:
		"""Test decorator on a class with no constructor dependencies."""
		@managed(scope=Scope.SINGLETON)
		class SimpleClass:
			def __init__(self) -> None:
				self.value = 42
		
		self.assertTrue(is_managed(SimpleClass))
		metadata = get_metadata(SimpleClass)
		
		self.assertEqual(metadata.cls, SimpleClass)
		self.assertEqual(metadata.scope, Scope.SINGLETON)
		self.assertEqual(len(metadata.dependencies), 0)
		self.assertEqual(len(metadata.dependency_names), 0)
	
	def test_decorator_with_single_dependency(self) -> None:
		"""Test decorator on a class with one dependency."""
		class Dependency:
			pass
		
		@managed(scope=Scope.SINGLETON)
		class ClassWithDep:
			def __init__(self, dep: Dependency) -> None:
				self.dep = dep
		
		metadata = get_metadata(ClassWithDep)
		
		self.assertEqual(len(metadata.dependencies), 1)
		self.assertEqual(metadata.dependencies[0], Dependency)
		self.assertEqual(metadata.dependency_names, ["dep"])
	
	def test_decorator_with_multiple_dependencies(self) -> None:
		"""Test decorator on a class with multiple dependencies."""
		class DepA:
			pass
		
		class DepB:
			pass
		
		class DepC:
			pass
		
		@managed(scope=Scope.SINGLETON)
		class ClassWithMultipleDeps:
			def __init__(self, a: DepA, b: DepB, c: DepC) -> None:
				self.a = a
				self.b = b
				self.c = c
		
		metadata = get_metadata(ClassWithMultipleDeps)
		
		self.assertEqual(len(metadata.dependencies), 3)
		self.assertEqual(metadata.dependencies, [DepA, DepB, DepC])
		self.assertEqual(metadata.dependency_names, ["a", "b", "c"])
	
	def test_decorator_default_scope_is_singleton(self) -> None:
		"""Test that default scope is SINGLETON when not specified."""
		@managed()
		class DefaultScopeClass:
			def __init__(self) -> None:
				pass
		
		metadata = get_metadata(DefaultScopeClass)
		self.assertEqual(metadata.scope, Scope.SINGLETON)
	
	def test_is_managed_returns_true_for_managed_class(self) -> None:
		"""Test is_managed returns True for decorated classes."""
		@managed()
		class ManagedClass:
			def __init__(self) -> None:
				pass
		
		self.assertTrue(is_managed(ManagedClass))
	
	def test_is_managed_returns_false_for_unmanaged_class(self) -> None:
		"""Test is_managed returns False for non-decorated classes."""
		class UnmanagedClass:
			def __init__(self) -> None:
				pass
		
		self.assertFalse(is_managed(UnmanagedClass))
	
	def test_get_metadata_raises_for_unmanaged_class(self) -> None:
		"""Test get_metadata raises ValueError for non-decorated classes."""
		class UnmanagedClass:
			def __init__(self) -> None:
				pass
		
		with self.assertRaises(ValueError) as context:
			get_metadata(UnmanagedClass)
		
		self.assertIn("not managed", str(context.exception))
	
	def test_missing_type_hint_raises_error(self) -> None:
		"""Test that missing type hint raises MissingTypeHintError."""
		with self.assertRaises(MissingTypeHintError) as context:
			@managed()
			class ClassWithoutHint:
				def __init__(self, param) -> None:  # Missing type hint
					self.param = param
		
		self.assertIn("param", str(context.exception))
		self.assertIn("type hint", str(context.exception))
	
	def test_decorator_preserves_class(self) -> None:
		"""Test that decorator returns the original class unmodified."""
		@managed()
		class OriginalClass:
			def __init__(self) -> None:
				self.value = 100
			
			def method(self) -> int:
				return self.value
		
		# Should be able to instantiate normally
		instance = OriginalClass()
		self.assertEqual(instance.value, 100)
		self.assertEqual(instance.method(), 100)
	
	def test_decorator_on_class_with_complex_types(self) -> None:
		"""Test decorator with complex type hints."""
		from typing import List, Dict
		
		class ComplexDep:
			pass
		
		@managed()
		class ClassWithComplexTypes:
			def __init__(self, dep: ComplexDep) -> None:
				self.dep = dep
		
		metadata = get_metadata(ClassWithComplexTypes)
		self.assertEqual(metadata.dependencies, [ComplexDep])


if __name__ == '__main__':
	unittest.main()
