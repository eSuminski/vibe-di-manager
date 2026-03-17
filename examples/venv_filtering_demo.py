"""
Example demonstrating that virtual environments are automatically excluded.

This example shows that even if your project contains a venv/ directory,
the scanner will skip it automatically during package scanning.
"""

from di_manager import DIManager
from di_manager.scanner import _EXCLUDED_DIRS


def main() -> None:
	"""Demonstrate virtual environment filtering."""
	print("=" * 70)
	print("Virtual Environment Filtering Demo")
	print("=" * 70)
	
	print("\nThe scanner automatically excludes these directories:")
	print("-" * 70)
	
	# Group by category
	venvs = [d for d in _EXCLUDED_DIRS if 'env' in d.lower() or d == 'ENV']
	builds = [d for d in _EXCLUDED_DIRS if d in {'build', 'dist', '__pycache__', '.eggs'} or 'egg-info' in d]
	vcs = [d for d in _EXCLUDED_DIRS if d in {'.git', '.svn', '.hg'}]
	tools = [d for d in _EXCLUDED_DIRS if d.startswith('.') and d not in vcs and 'env' not in d]
	other = [d for d in _EXCLUDED_DIRS if d not in venvs + builds + vcs + tools]
	
	print("\n📦 Virtual Environments:")
	for d in sorted(venvs):
		print(f"   • {d}")
	
	print("\n🏗️  Build/Distribution:")
	for d in sorted(builds):
		print(f"   • {d}")
	
	print("\n🔧 Testing/Tools:")
	for d in sorted(tools):
		print(f"   • {d}")
	
	print("\n📁 Version Control:")
	for d in sorted(vcs):
		print(f"   • {d}")
	
	if other:
		print("\n🔹 Other:")
		for d in sorted(other):
			print(f"   • {d}")
	
	print("\n" + "=" * 70)
	print("Practical Impact:")
	print("=" * 70)
	print("""
When you run:
    manager.scan_package("myapp")

The scanner will:
  ✓ Scan myapp/__init__.py
  ✓ Scan myapp/services/
  ✓ Scan myapp/models/
  ✗ Skip myapp/venv/              (virtual environment)
  ✗ Skip myapp/build/             (build output)
  ✗ Skip myapp/.git/              (version control)
  ✗ Skip myapp/__pycache__/       (Python cache)

This ensures:
  • Fast scanning (no unnecessary imports)
  • No accidental registration of library code
  • Works even if venv is inside your project
	""")
	
	print("=" * 70)
	print(f"Total excluded directories: {len(_EXCLUDED_DIRS)}")
	print("=" * 70)


if __name__ == "__main__":
	main()
