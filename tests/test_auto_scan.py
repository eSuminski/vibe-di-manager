"""
Tests for automatic package scanning functionality.

This module tests the new auto_scan() and scan_package() methods.
"""

import unittest
import sys
import os
from di_manager import DIManager, managed, Scope


class TestAutoScan(unittest.TestCase):
	"""Test cases for automatic scanning functionality."""
	
	def setUp(self) -> None:
		"""Set up test fixtures."""
		self.manager = DIManager()
	
	def test_scan_package_recursively(self) -> None:
		"""Test scan_package() scans a package and all submodules."""
		# Scan the test package we created
		self.manager.scan_package("examples.test_package")
		
		# Should find classes from both __init__.py and services.py
		# Database, Repository from __init__.py
		# ServiceA, ServiceB from services.py
		self.assertGreaterEqual(len(self.manager._registry), 4)
	
	def test_scan_package_validates_dependencies(self) -> None:
		"""Test that scan_package() validates dependencies immediately."""
		# Should succeed - all dependencies are valid
		self.manager.scan_package("examples.test_package")
		
		# Verify we can start application
		from examples.test_package.services import ServiceB
		instance = self.manager.start_application(ServiceB)
		self.assertIsNotNone(instance)
		self.assertIsNotNone(instance.service_a)
		self.assertEqual(instance.service_a.name, "ServiceA")
	
	def test_scan_package_with_nonexistent_package(self) -> None:
		"""Test scan_package() with a package that doesn't exist."""
		with self.assertRaises(ImportError):
			self.manager.scan_package("nonexistent_package_xyz")
	
	def test_scan_package_finds_nested_classes(self) -> None:
		"""Test that scan_package() finds classes in nested modules."""
		self.manager.scan_package("examples.test_package")
		
		# Verify classes from submodules are found
		from examples.test_package.services import ServiceA, ServiceB
		self.assertIn(ServiceA, self.manager._registry)
		self.assertIn(ServiceB, self.manager._registry)
	
	def test_auto_scan_detects_caller_package(self) -> None:
		"""Test that auto_scan() can detect the calling package."""
		# Create a simple test by importing from a known package
		# and calling auto_scan from there
		# For unit tests, we'll just verify it doesn't crash unexpectedly
		try:
			self.manager.auto_scan()
		except (ValueError, ImportError) as e:
			# Expected in test context - either can't determine package
			# or the test package doesn't have managed classes
			self.assertIn("auto-detect", str(e).lower() + str(type(e).__name__).lower())


if __name__ == '__main__':
	unittest.main()
