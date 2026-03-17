"""Tests for the Scope enumeration."""

import unittest
from di_manager.scopes import Scope


class TestScope(unittest.TestCase):
	"""Test cases for the Scope enum."""
	
	def test_singleton_scope_exists(self) -> None:
		"""Test that SINGLETON scope is defined."""
		self.assertEqual(Scope.SINGLETON, Scope.SINGLETON)
		self.assertIsNotNone(Scope.SINGLETON)
	
	def test_singleton_scope_value(self) -> None:
		"""Test that SINGLETON scope has the correct value."""
		self.assertEqual(Scope.SINGLETON.value, "singleton")
	
	def test_transient_scope_exists(self) -> None:
		"""Test that TRANSIENT scope is defined."""
		self.assertEqual(Scope.TRANSIENT, Scope.TRANSIENT)
		self.assertIsNotNone(Scope.TRANSIENT)
	
	def test_transient_scope_value(self) -> None:
		"""Test that TRANSIENT scope has the correct value."""
		self.assertEqual(Scope.TRANSIENT.value, "transient")
	
	def test_scoped_scope_exists(self) -> None:
		"""Test that SCOPED scope is defined."""
		self.assertEqual(Scope.SCOPED, Scope.SCOPED)
		self.assertIsNotNone(Scope.SCOPED)
	
	def test_scoped_scope_value(self) -> None:
		"""Test that SCOPED scope has the correct value."""
		self.assertEqual(Scope.SCOPED.value, "scoped")
	
	def test_scope_string_representation(self) -> None:
		"""Test the string representation of scopes."""
		self.assertEqual(str(Scope.SINGLETON), "singleton")
		self.assertEqual(str(Scope.TRANSIENT), "transient")
		self.assertEqual(str(Scope.SCOPED), "scoped")
	
	def test_scope_equality(self) -> None:
		"""Test that scope instances are equal to themselves."""
		self.assertEqual(Scope.SINGLETON, Scope.SINGLETON)
		self.assertIs(Scope.SINGLETON, Scope.SINGLETON)
		self.assertEqual(Scope.TRANSIENT, Scope.TRANSIENT)
		self.assertIs(Scope.TRANSIENT, Scope.TRANSIENT)
		self.assertEqual(Scope.SCOPED, Scope.SCOPED)
		self.assertIs(Scope.SCOPED, Scope.SCOPED)
	
	def test_scope_is_enum(self) -> None:
		"""Test that Scope is an enumeration."""
		from enum import Enum
		self.assertTrue(issubclass(Scope, Enum))


if __name__ == '__main__':
	unittest.main()
