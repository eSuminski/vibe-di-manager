"""Tests for the ClassMetadata dataclass."""

import unittest
from di_manager.metadata import ClassMetadata
from di_manager.scopes import Scope


class DummyClass:
	"""Dummy class for testing."""
	pass


class DummyDependency:
	"""Dummy dependency class for testing."""
	pass


class TestClassMetadata(unittest.TestCase):
	"""Test cases for the ClassMetadata dataclass."""
	
	def test_create_metadata_without_dependencies(self) -> None:
		"""Test creating metadata for a class with no dependencies."""
		metadata = ClassMetadata(
			cls=DummyClass,
			scope=Scope.SINGLETON,
			dependencies=[],
			dependency_names=[]
		)
		
		self.assertEqual(metadata.cls, DummyClass)
		self.assertEqual(metadata.scope, Scope.SINGLETON)
		self.assertEqual(len(metadata.dependencies), 0)
		self.assertEqual(len(metadata.dependency_names), 0)
		self.assertIsNone(metadata.singleton_instance)
	
	def test_create_metadata_with_dependencies(self) -> None:
		"""Test creating metadata for a class with dependencies."""
		metadata = ClassMetadata(
			cls=DummyClass,
			scope=Scope.SINGLETON,
			dependencies=[DummyDependency],
			dependency_names=["dep"]
		)
		
		self.assertEqual(metadata.cls, DummyClass)
		self.assertEqual(metadata.dependencies, [DummyDependency])
		self.assertEqual(metadata.dependency_names, ["dep"])
	
	def test_has_dependencies_returns_true(self) -> None:
		"""Test has_dependencies returns True when dependencies exist."""
		metadata = ClassMetadata(
			cls=DummyClass,
			scope=Scope.SINGLETON,
			dependencies=[DummyDependency],
			dependency_names=["dep"]
		)
		
		self.assertTrue(metadata.has_dependencies())
	
	def test_has_dependencies_returns_false(self) -> None:
		"""Test has_dependencies returns False when no dependencies."""
		metadata = ClassMetadata(
			cls=DummyClass,
			scope=Scope.SINGLETON,
			dependencies=[],
			dependency_names=[]
		)
		
		self.assertFalse(metadata.has_dependencies())
	
	def test_is_singleton_returns_true(self) -> None:
		"""Test is_singleton returns True for SINGLETON scope."""
		metadata = ClassMetadata(
			cls=DummyClass,
			scope=Scope.SINGLETON,
			dependencies=[],
			dependency_names=[]
		)
		
		self.assertTrue(metadata.is_singleton())
		self.assertFalse(metadata.is_transient())
		self.assertFalse(metadata.is_scoped())
	
	def test_is_transient_returns_true(self) -> None:
		"""Test is_transient returns True for TRANSIENT scope."""
		metadata = ClassMetadata(
			cls=DummyClass,
			scope=Scope.TRANSIENT,
			dependencies=[],
			dependency_names=[]
		)
		
		self.assertTrue(metadata.is_transient())
		self.assertFalse(metadata.is_singleton())
		self.assertFalse(metadata.is_scoped())
	
	def test_is_scoped_returns_true(self) -> None:
		"""Test is_scoped returns True for SCOPED scope."""
		metadata = ClassMetadata(
			cls=DummyClass,
			scope=Scope.SCOPED,
			dependencies=[],
			dependency_names=[]
		)
		
		self.assertTrue(metadata.is_scoped())
		self.assertFalse(metadata.is_singleton())
		self.assertFalse(metadata.is_transient())
	
	def test_get_instance_returns_none_initially(self) -> None:
		"""Test get_instance returns None before instance is set."""
		metadata = ClassMetadata(
			cls=DummyClass,
			scope=Scope.SINGLETON,
			dependencies=[],
			dependency_names=[]
		)
		
		self.assertIsNone(metadata.get_instance())
	
	def test_set_and_get_instance(self) -> None:
		"""Test setting and getting singleton instance."""
		metadata = ClassMetadata(
			cls=DummyClass,
			scope=Scope.SINGLETON,
			dependencies=[],
			dependency_names=[]
		)
		
		instance = DummyClass()
		metadata.set_instance(instance)
		
		self.assertIs(metadata.get_instance(), instance)
		self.assertIs(metadata.singleton_instance, instance)
	
	def test_mismatched_dependencies_and_names_raises_error(self) -> None:
		"""Test that mismatched dependencies and names raises ValueError."""
		with self.assertRaises(ValueError) as context:
			ClassMetadata(
				cls=DummyClass,
				scope=Scope.SINGLETON,
				dependencies=[DummyDependency],
				dependency_names=[]  # Mismatch: 1 dependency, 0 names
			)
		
		self.assertIn("same length", str(context.exception))


if __name__ == '__main__':
	unittest.main()
