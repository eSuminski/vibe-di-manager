"""
Example demonstrating automatic package scanning.

This example shows how to use scan_package() and auto_scan() 
to automatically discover all managed classes without manually
listing each module.
"""

from di_manager import DIManager, managed, Scope


# Approach 1: Using scan_package() with explicit package name
def demo_scan_package() -> None:
	"""Demonstrate scanning an entire package automatically."""
	print("=" * 60)
	print("Approach 1: scan_package()")
	print("=" * 60)
	
	manager = DIManager()
	
	# Scan the entire test_package and all its submodules
	manager.scan_package("examples.test_package")
	
	print(f"\n✓ Scanned package: examples.test_package")
	print(f"✓ Found {len(manager._registry)} managed classes:")
	for cls in manager._registry:
		print(f"  - {cls.__module__}.{cls.__name__}")
	
	# Start an application
	from examples.test_package.services import ServiceB
	instance = manager.start_application(ServiceB)
	print(f"\n✓ Started application with {instance.__class__.__name__}")
	print(f"  ServiceB.name = {instance.name}")
	print(f"  ServiceB.service_a.name = {instance.service_a.name}")
	print()


# Approach 2: Using auto_scan() for automatic detection
def demo_auto_scan_from_package() -> None:
	"""Demonstrate auto_scan() that detects the calling package."""
	print("=" * 60)
	print("Approach 2: auto_scan() from a package module")
	print("=" * 60)
	
	# Note: auto_scan() detects the calling package automatically
	# When called from a module in a package, it scans that package
	# For demonstration, we'll show what would happen
	
	print("\nNote: auto_scan() automatically detects the package of")
	print("the code that calls it. In this demo file, it would scan")
	print("the 'examples' package automatically.")
	print("\nExample usage in your myapp/main.py:")
	print("  manager = DIManager()")
	print("  manager.auto_scan()  # Automatically scans 'myapp' package")
	print()


# Approach 3: Manual module specification (original approach)
def demo_manual_scan() -> None:
	"""Demonstrate the traditional manual approach for comparison."""
	print("=" * 60)
	print("Approach 3: scan_modules() - Manual (original)")
	print("=" * 60)
	
	manager = DIManager()
	
	# Manually list each module to scan
	manager.scan_modules(
		"examples.test_package",
		"examples.test_package.services"
	)
	
	print(f"\n✓ Manually scanned modules")
	print(f"✓ Found {len(manager._registry)} managed classes")
	print("\nNote: This approach requires listing every module,")
	print("whereas scan_package() finds them all automatically.")
	print()


if __name__ == "__main__":
	print("\nDI-Manager: Automatic Package Scanning Examples")
	print("=" * 60)
	print()
	
	demo_scan_package()
	demo_auto_scan_from_package()
	demo_manual_scan()
	
	print("\n" + "=" * 60)
	print("Recommendation:")
	print("=" * 60)
	print("Use scan_package('myapp') for most cases - it's simple")
	print("and finds all @managed classes in your package tree.")
	print("\nUse auto_scan() when you want maximum convenience - it")
	print("automatically detects and scans your package.")
	print("=" * 60)
