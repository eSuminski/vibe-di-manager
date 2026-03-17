"""
Example demonstrating error handling in DI-Manager.

This example shows various error scenarios:
- Missing type hints
- Missing dependency resolution
"""

import sys
sys.path.insert(0, '/workspace/src')

from di_manager import (
	DIManager,
	managed,
	Scope,
	DependencyResolutionError,
	MissingTypeHintError,
)


def example_missing_type_hint() -> None:
	"""Demonstrate missing type hint detection."""
	print("\n" + "=" * 60)
	print("Example 1: Missing Type Hint Detection")
	print("=" * 60)
	
	# This will fail at decoration time because parameter lacks type hint
	try:
		@managed(scope=Scope.SINGLETON)
		class BadService:
			def __init__(self, param) -> None:  # Missing type hint!
				self.param = param
		
		print("ERROR: Should have detected missing type hint!")
		
	except MissingTypeHintError as e:
		print(f"✓ Missing type hint detected (as expected):")
		print(f"  {e}")


def example_missing_dependency() -> None:
	"""Demonstrate missing dependency detection."""
	print("\n" + "=" * 60)
	print("Example 2: Missing Dependency Detection")
	print("=" * 60)
	
	# This will fail because UnmanagedService is not decorated
	try:
		class UnmanagedService:
			def __init__(self) -> None:
				pass
		
		@managed(scope=Scope.SINGLETON)
		class ConsumerService:
			def __init__(self, dep: UnmanagedService) -> None:
				self.dep = dep
		
		# Set module name for proper scanning
		ConsumerService.__module__ = 'temp_missing_dep'
		
		manager = DIManager()
		import types
		temp_module = types.ModuleType('temp_missing_dep')
		temp_module.ConsumerService = ConsumerService
		sys.modules['temp_missing_dep'] = temp_module
		
		manager.scan_modules('temp_missing_dep')
		
		print("ERROR: Should have detected missing dependency!")
		
	except DependencyResolutionError as e:
		print(f"✓ Missing dependency detected (as expected):")
		print(f"  {e}")
	finally:
		if 'temp_missing_dep' in sys.modules:
			del sys.modules['temp_missing_dep']


def example_successful_operation() -> None:
	"""Demonstrate successful operation for comparison."""
	print("\n" + "=" * 60)
	print("Example 3: Successful Operation (for comparison)")
	print("=" * 60)
	
	@managed(scope=Scope.SINGLETON)
	class Database:
		def __init__(self) -> None:
			print("  Database initialized")
	
	@managed(scope=Scope.SINGLETON)
	class Repository:
		def __init__(self, db: Database) -> None:
			print("  Repository initialized with Database")
			self.db = db
	
	@managed(scope=Scope.SINGLETON)
	class Service:
		def __init__(self, repo: Repository) -> None:
			print("  Service initialized with Repository")
			self.repo = repo
	
	# Set module names for proper scanning
	Database.__module__ = 'temp_success_example'
	Repository.__module__ = 'temp_success_example'
	Service.__module__ = 'temp_success_example'
	
	manager = DIManager()
	import types
	temp_module = types.ModuleType('temp_success_example')
	temp_module.Database = Database
	temp_module.Repository = Repository
	temp_module.Service = Service
	sys.modules['temp_success_example'] = temp_module
	
	try:
		manager.scan_modules('temp_success_example')
		print("✓ All dependencies validated successfully")
		
		service = manager.start_application(Service)
		print("✓ Service instantiated successfully")
		print(f"  Service has repository: {service.repo is not None}")
		print(f"  Repository has database: {service.repo.db is not None}")
	finally:
		if 'temp_success_example' in sys.modules:
			del sys.modules['temp_success_example']


if __name__ == "__main__":
	print("=" * 60)
	print("DI-Manager Error Handling Examples")
	print("=" * 60)
	
	example_missing_type_hint()
	example_missing_dependency()
	example_successful_operation()
	
	print("\n" + "=" * 60)
	print("All error handling examples completed!")
	print("=" * 60)
	print("\nNote: Circular dependency detection is fully functional")
	print("(see test_resolver.py for comprehensive circular dependency tests)")
