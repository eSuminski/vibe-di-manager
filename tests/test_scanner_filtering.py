"""
Tests for scanner path filtering (virtual environments, build dirs, etc.).

This module tests that the scanner properly excludes common directories
like virtual environments, build outputs, and version control.
"""

import unittest
import os
import tempfile
import shutil
import sys
from pathlib import Path
from di_manager.scanner import ModuleScanner, _EXCLUDED_DIRS


class TestScannerFiltering(unittest.TestCase):
	"""Test cases for path filtering in the scanner."""
	
	def test_excluded_dirs_contains_common_venvs(self) -> None:
		"""Test that common virtual environment directories are in exclusion list."""
		common_venvs = {'venv', '.venv', 'env', 'virtualenv'}
		for venv_name in common_venvs:
			self.assertIn(venv_name, _EXCLUDED_DIRS)
	
	def test_excluded_dirs_contains_build_directories(self) -> None:
		"""Test that build and distribution directories are excluded."""
		build_dirs = {'build', 'dist', '__pycache__'}
		for build_dir in build_dirs:
			self.assertIn(build_dir, _EXCLUDED_DIRS)
	
	def test_excluded_dirs_contains_vcs_directories(self) -> None:
		"""Test that version control directories are excluded."""
		vcs_dirs = {'.git', '.svn', '.hg'}
		for vcs_dir in vcs_dirs:
			self.assertIn(vcs_dir, _EXCLUDED_DIRS)
	
	def test_should_exclude_path_with_venv(self) -> None:
		"""Test that paths containing 'venv' are excluded."""
		scanner = ModuleScanner()
		
		test_paths = [
			'/home/user/project/venv/lib/python3.11/site-packages',
			'/workspace/.venv/lib/python3.11',
			'C:\\Users\\project\\env\\Lib',
			'/opt/myapp/virtualenv/bin',
		]
		
		for path in test_paths:
			result = scanner._should_exclude_path(path)
			self.assertTrue(
				result, 
				f"Path '{path}' should be excluded but wasn't"
			)
	
	def test_should_exclude_path_with_build_dirs(self) -> None:
		"""Test that paths containing build directories are excluded."""
		scanner = ModuleScanner()
		
		test_paths = [
			'/home/user/project/build/lib',
			'/workspace/dist/mypackage',
			'/app/__pycache__/module.pyc',
			'/project/myapp.egg-info/PKG-INFO',
		]
		
		for path in test_paths:
			result = scanner._should_exclude_path(path)
			self.assertTrue(
				result, 
				f"Path '{path}' should be excluded but wasn't"
			)
	
	def test_should_not_exclude_normal_paths(self) -> None:
		"""Test that normal application paths are not excluded."""
		scanner = ModuleScanner()
		
		test_paths = [
			'/home/user/project/myapp/services',
			'/workspace/src/myapp/__init__.py',
			'C:\\Users\\project\\myapp\\models',
			'/opt/myapp/core/utils.py',
		]
		
		for path in test_paths:
			result = scanner._should_exclude_path(path)
			self.assertFalse(
				result, 
				f"Path '{path}' should NOT be excluded but was"
			)
	
	def test_should_exclude_dot_directories(self) -> None:
		"""Test that hidden/dot directories for tools are excluded."""
		scanner = ModuleScanner()
		
		test_paths = [
			'/project/.git/hooks',
			'/workspace/.pytest_cache/v',
			'/app/.mypy_cache/3.11',
			'/project/.tox/py311',
		]
		
		for path in test_paths:
			result = scanner._should_exclude_path(path)
			self.assertTrue(
				result, 
				f"Path '{path}' should be excluded but wasn't"
			)
	
	def test_module_name_filtering_in_scan(self) -> None:
		"""Test that module names containing excluded parts are skipped."""
		# This tests the logic in scan_module_recursive that checks module names
		# We can't easily test the full integration without creating actual packages,
		# but we can verify the exclusion logic works on module name parts
		
		excluded_module_parts = [
			'myapp.venv.lib.package',
			'project.build.output',
			'app.__pycache__.module',
		]
		
		for modname in excluded_module_parts:
			parts = modname.split('.')
			should_skip = any(
				part in _EXCLUDED_DIRS or part.endswith('.egg-info')
				for part in parts
			)
			self.assertTrue(
				should_skip,
				f"Module '{modname}' should be skipped but filter didn't catch it"
			)
	
	def test_normal_module_names_not_filtered(self) -> None:
		"""Test that normal module names are not filtered out."""
		normal_modules = [
			'myapp.services.user',
			'project.core.database',
			'app.models.customer',
		]
		
		for modname in normal_modules:
			parts = modname.split('.')
			should_skip = any(
				part in _EXCLUDED_DIRS or part.endswith('.egg-info')
				for part in parts
			)
			self.assertFalse(
				should_skip,
				f"Module '{modname}' should NOT be skipped but was filtered"
			)


if __name__ == '__main__':
	unittest.main()
