# DI-Manager

A lightweight, type-safe dependency injection framework for Python projects.

## Table of Contents

- [Features](#features)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Scanning Options](#scanning-options)
- [Async Support](#async-support)
- [How It Works](#how-it-works)
- [Scopes](#scopes)
  - [Scope Lifecycle Callbacks](#scope-lifecycle-callbacks)
- [Configuration](#configuration)
- [Advanced Features](#advanced-features)
- [Error Handling](#error-handling)
- [Best Practices](#best-practices)
- [API Reference](#api-reference)
- [Troubleshooting](#troubleshooting)
- [Examples](#examples)
- [Requirements](#requirements)
- [Future Enhancements](#future-enhancements)
- [License](#license)
- [Contributing](#contributing)

## Features

- 🎯 **Type-safe**: Leverages Python type hints for automatic dependency resolution
- 🔍 **Auto-discovery**: Automatically scans modules for managed classes
- 🎭 **Decorator-based**: Simple `@managed` decorator to mark injectable classes
- 📦 **Multiple scopes**: Singleton, transient, and scoped lifecycle management
- � **Scope callbacks**: Lifecycle hooks for scoped dependencies with `__di_scope_enter__` and `__di_scope_exit__`
- �🔒 **Fail-fast validation**: Detects circular dependencies and missing types at registration time
- ⚡ **Deep chain support**: Handles arbitrarily deep dependency chains (1000+ levels) without recursion limits
- 🧵 **Thread-safe**: Safe concurrent singleton creation and dependency resolution
- 🔄 **Async support**: Full async/await support with `async_init` and async lifecycle hooks
- 🛡️ **Security features**: Resource limits, module allowlists, and security logging
- 📊 **Configurable logging**: Track scanning, instantiation, and security events
- 🔧 **Lifecycle management**: Automatic cleanup with `shutdown()` and `__di_cleanup__` hooks
- 🚀 **Extensible**: Designed for additional scopes and advanced features

## Installation

```bash
pip install di-manager
```

## Quick Start

### 1. Mark your classes with `@managed`

```python
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class Database:
	def __init__(self) -> None:
		self.connection = "Connected to DB"
	
	def query(self, sql: str) -> str:
		return f"Executing: {sql}"

@managed(scope=Scope.SINGLETON)
class UserRepository:
	def __init__(self, db: Database) -> None:
		self.db = db
	
	def get_user(self, user_id: int) -> str:
		return self.db.query(f"SELECT * FROM users WHERE id={user_id}")

@managed(scope=Scope.SINGLETON)
class UserService:
	def __init__(self, repo: UserRepository) -> None:
		self.repo = repo
	
	def get_user_info(self, user_id: int) -> str:
		return f"User info: {self.repo.get_user(user_id)}"
```

### 2. Scan your modules and start your application

You have three options for scanning:

**Option A: Automatic Package Scanning (Recommended)**
```python
from di_manager import DIManager

manager = DIManager()

# Automatically scan entire package and all submodules
manager.scan_package("myapp")

# Start your application
result = manager.start_application(UserService)
```

**Option B: Auto-Detection (Most Convenient)**
```python
# In myapp/main.py
from di_manager import DIManager

manager = DIManager()

# Automatically detects and scans the 'myapp' package
manager.auto_scan()

# Start your application
result = manager.start_application(UserService)
```

**Option C: Manual Module List (Original)**
```python
from di_manager import DIManager

manager = DIManager()

# Manually specify each module to scan
manager.scan_modules("myapp.services", "myapp.repositories", "myapp.database")

# Start your application
result = manager.start_application(UserService)
print(result.get_user_info(1))

# Or start with a function entry point
def main(service: UserService) -> None:
	print(service.get_user_info(42))

manager.start_application(main)
```

**Recommendation:** Use `scan_package()` for most cases - it automatically finds all `@managed` classes in your package tree without manually listing modules.

## Scanning Options

The framework provides three ways to discover your `@managed` classes:

### `scan_package(package_name)`
Recursively scans an entire package and all its submodules. This is the recommended approach for most applications as it requires minimal configuration and automatically discovers all managed classes.

The scanner automatically excludes common directories like virtual environments (`venv`, `.venv`, `env`), build outputs (`build`, `dist`, `__pycache__`), and version control (`.git`), ensuring fast and accurate scanning.

```python
manager.scan_package("myapp")  # Scans myapp/ and all subdirectories
```

### `auto_scan()`
Automatically detects the calling module's package and scans it. This is the most convenient option - you don't even need to specify your package name. Perfect for simple applications.

```python
# In myapp/main.py
manager.auto_scan()  # Automatically scans 'myapp'
```

### `scan_modules(*module_names)`
Manually specify individual modules to scan. Useful when you want fine-grained control or only need to scan specific modules.

```python
manager.scan_modules("myapp.services", "myapp.repositories")
```

### Excluded Directories

All scanning methods automatically skip common non-application directories to ensure fast performance:

- **Virtual Environments**: `venv`, `.venv`, `env`, `virtualenv`, `ENV`
- **Build/Distribution**: `build`, `dist`, `.eggs`, `*.egg-info`, `__pycache__`
- **Testing/Tools**: `.tox`, `.pytest_cache`, `.mypy_cache`, `.coverage`
- **Version Control**: `.git`, `.svn`, `.hg`
- **IDEs**: `.vscode`, `.idea`, `.vs`
- **Other**: `node_modules`, `site-packages`

This means you can safely use `scan_package()` on your project root without worrying about accidentally scanning your virtual environment or build outputs.

## Async Support

DI-Manager fully supports async/await patterns for modern Python applications. You can use async initialization, async dependency chains, and async lifecycle hooks.

### Async Initialization

Classes that need async setup can use the `async_init=True` parameter and define an `__async_init__()` method:

```python
from di_manager import DIManager, managed, Scope
import asyncio

@managed(scope=Scope.SINGLETON, async_init=True)
class AsyncDatabase:
	def __init__(self) -> None:
		"""Synchronous constructor - keep this lightweight."""
		self.connection = None
	
	async def __async_init__(self) -> None:
		"""Async initialization - called automatically after construction."""
		self.connection = await self._connect_async()
		print("Database connected!")
	
	async def _connect_async(self) -> str:
		await asyncio.sleep(0.1)  # Simulate async connection
		return "postgresql://localhost/mydb"

@managed(scope=Scope.SINGLETON, async_init=True)
class AsyncUserService:
	def __init__(self, db: AsyncDatabase) -> None:
		self.db = db
	
	async def __async_init__(self) -> None:
		"""Setup that requires async operations."""
		await self._initialize_cache()
	
	async def _initialize_cache(self) -> None:
		await asyncio.sleep(0.05)

# Use async application startup
async def main():
	manager = DIManager()
	manager.scan_modules("myapp")
	
	# Start with async entry point
	app = await manager.start_application_async(AsyncUserService)
	return app

# Run the async application
import asyncio
app = asyncio.run(main())
```

### Async Function Entry Points

You can also use async functions as entry points:

```python
@managed(scope=Scope.SINGLETON, async_init=True)
class AsyncEmailService:
	def __init__(self) -> None:
		self.client = None
	
	async def __async_init__(self) -> None:
		self.client = await connect_to_email_service()

# Define async main function
async def main(email_service: AsyncEmailService) -> int:
	await email_service.send_welcome_email()
	return 0

# Start application with async function
async def run_app():
	manager = DIManager()
	manager.scan_modules("myapp")
	exit_code = await manager.start_application_async(main)
	return exit_code

# Run it
import asyncio
exit_code = asyncio.run(run_app())
```

### Async Cleanup Hooks

For proper resource cleanup in async contexts:

```python
@managed(scope=Scope.SINGLETON, async_init=True)
class AsyncDatabase:
	def __init__(self) -> None:
		self.connection = None
	
	async def __async_init__(self) -> None:
		self.connection = await connect_async()
	
	async def __di_cleanup_async__(self) -> None:
		"""Called during async shutdown."""
		await self.connection.close()
		print("Database connection closed")

async def main():
	manager = DIManager()
	try:
		manager.scan_modules("myapp")
		app = await manager.start_application_async(MyApp)
		await app.run()
	finally:
		await manager.shutdown_async()  # Calls __di_cleanup_async__ on all instances

# Run it
import asyncio
asyncio.run(main())
```

### Mixed Sync/Async Dependencies

DI-Manager seamlessly handles mixed sync and async dependencies:

```python
@managed(scope=Scope.SINGLETON)  # Sync class
class Config:
	def __init__(self) -> None:
		self.api_key = "secret"

@managed(scope=Scope.SINGLETON, async_init=True)  # Async class
class AsyncAPIClient:
	def __init__(self, config: Config) -> None:  # Depends on sync class
		self.config = config
		self.client = None
	
	async def __async_init__(self) -> None:
		self.client = await create_client(self.config.api_key)

# Works seamlessly - sync Config is created first, then async AsyncAPIClient
async def main():
	manager = DIManager()
	manager.scan_modules("myapp")
	client = await manager.start_application_async(AsyncAPIClient)
	return client

import asyncio
client = asyncio.run(main())
```

### Async Concurrency Safety

Async singleton creation is safe even under concurrent access:

```python
async def main():
	manager = DIManager()
	manager.scan_modules("myapp")
	
	async def worker():
		# Multiple concurrent requests return the same singleton instance
		service = await manager.start_application_async(AsyncService)
		await service.do_work()
	
	# All workers will get the same singleton instance
	await asyncio.gather(*(worker() for _ in range(10)))

# Run it
import asyncio
asyncio.run(main())
```

### When to Use Async

Use `async_init=True` when your class needs to:
- Connect to databases or external services asynchronously
- Make async HTTP requests during initialization
- Load data from async file I/O
- Perform any `await` operations during setup

Keep using regular sync classes for:
- Pure computation
- Simple configuration objects
- Classes with no I/O in initialization

**Note**: Once any class in your dependency chain uses `async_init=True`, you must use `start_application_async()` to start your application.

## How It Works

1. **Decoration**: Mark classes with `@managed(scope=Scope.SINGLETON)` to register them for dependency injection
2. **Scanning**: Use `scan_package()`, `auto_scan()`, or `scan_modules()` to discover all `@managed` classes
3. **Validation**: Dependencies are validated immediately - the framework checks for circular dependencies and ensures all constructor parameters are managed types
4. **Resolution**: When `start_application()` is called, the framework builds a dependency graph and determines the correct instantiation order using iterative topological sorting
5. **Injection**: Classes are instantiated with their dependencies automatically injected, respecting singleton semantics

### Deep Dependency Chains

The framework uses iterative algorithms (Kahn's algorithm for topological sorting and iterative DFS for cycle detection) instead of recursion, allowing it to handle arbitrarily deep dependency chains without hitting Python's recursion limit (~1000 stack frames). This has been tested and verified with dependency chains exceeding 1500 levels.

## Scopes

The framework supports three lifecycle scopes:

### Scope.SINGLETON (default)
One instance is created and shared across the entire application. The instance is created on first use and reused for all subsequent requests.

```python
@managed(scope=Scope.SINGLETON)
class Database:
    def __init__(self) -> None:
        self.connection = "connected"
```

### Scope.TRANSIENT
A new instance is created every time the dependency is requested. No caching occurs.

```python
@managed(scope=Scope.TRANSIENT)
class Logger:
    def __init__(self) -> None:
        self.log_id = uuid.uuid4()
```

### Scope.SCOPED
One instance per logical scope context. Within a scope, the same instance is reused. Different scopes get different instances. Useful for per-request scenarios in web applications.

```python
@managed(scope=Scope.SCOPED)
class RequestContext:
    def __init__(self) -> None:
        self.request_id = uuid.uuid4()

# Use with scope context manager
manager = DIManager()
manager.scan_modules("myapp")

with manager.create_scope():
    # Within this scope, RequestContext instances are reused
    service1 = manager.start_application(MyService)
    service2 = manager.start_application(MyService)
    # service1 and service2 share the same RequestContext instance

with manager.create_scope():
    # New scope gets a new RequestContext instance
    service3 = manager.start_application(MyService)
```

Scopes can be mixed - for example, a SINGLETON service can depend on a TRANSIENT logger, and a SCOPED service can depend on both.

### Scope Lifecycle Callbacks

SCOPED dependencies support optional lifecycle hooks that are automatically called when instances are created within a scope and when the scope exits. This is useful for managing per-scope resources, tracking request duration, or implementing transaction-like patterns.

#### Available Hooks

- **`__di_scope_enter__(self)`**: Called immediately after a scoped instance is created
- **`__di_scope_exit__(self)`**: Called when the scope is exiting, before cleanup
- **`__di_scope_enter_async__(self)`**: Async version of the enter hook (for async classes)
- **`__di_scope_exit_async__(self)`**: Async version of the exit hook (for async classes)

**Note**: Scope callbacks are only called for SCOPED dependencies. SINGLETON and TRANSIENT scopes do not trigger these hooks.

#### Example: Request Tracking

```python
import time
from di_manager import managed, Scope

@managed(scope=Scope.SCOPED)
class RequestContext:
    def __init__(self) -> None:
        self.request_id = None
        self.start_time = 0.0
    
    def __di_scope_enter__(self) -> None:
        """Called when the scope starts."""
        self.request_id = f"req_{int(time.time() * 1000)}"
        self.start_time = time.time()
        print(f"[{self.request_id}] Request started")
    
    def __di_scope_exit__(self) -> None:
        """Called when the scope ends."""
        duration = time.time() - self.start_time
        print(f"[{self.request_id}] Request completed in {duration:.3f}s")

# Usage
with manager.create_scope():
    app = manager.start_application(MyApp)
    app.handle_request()
# Automatically logs request duration on scope exit
```

#### Example: Database Transaction Management

```python
@managed(scope=Scope.SCOPED)
class DatabaseTransaction:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.operations = []
        self.committed = False
    
    def __di_scope_enter__(self) -> None:
        """Begin transaction when entering scope."""
        print("BEGIN TRANSACTION")
    
    def __di_scope_exit__(self) -> None:
        """Auto-commit or rollback when exiting scope."""
        if not self.committed:
            print(f"ROLLBACK {len(self.operations)} operations")
        else:
            print("COMMIT")
    
    def execute(self, sql: str) -> None:
        self.operations.append(sql)
    
    def commit(self) -> None:
        self.committed = True

# Usage
with manager.create_scope():
    txn = manager.start_application(DatabaseTransaction)
    txn.execute("INSERT INTO users ...")
    txn.commit()  # Will commit on scope exit
# Transaction automatically commits or rolls back
```

#### Async Scope Callbacks

For async dependencies, use the async versions of the hooks:

```python
@managed(scope=Scope.SCOPED, async_init=True)
class AsyncResourcePool:
    def __init__(self) -> None:
        self.connection = None
    
    async def __async_init__(self) -> None:
        pass
    
    async def __di_scope_enter_async__(self) -> None:
        """Acquire resources asynchronously."""
        self.connection = await acquire_connection()
        print("Connection acquired")
    
    async def __di_scope_exit_async__(self) -> None:
        """Release resources asynchronously."""
        await self.connection.close()
        print("Connection released")

# Usage
async with manager.create_scope():
    pool = await manager.start_application_async(AsyncResourcePool)
    await pool.do_work()
# Connection automatically released on scope exit
```

**Fallback behavior**: If an async scoped class doesn't define `__di_scope_enter_async__`, the framework will fall back to `__di_scope_enter__` (sync version). The async version is always preferred when both are defined.

#### Error Handling

Exceptions in scope hooks are caught and logged as warnings, but do not prevent scope entry/exit or instance creation. This ensures that a failing hook doesn't break your application flow.

## Configuration

### Development vs Production

The framework provides configuration presets for different environments:

```python
from di_manager import configure_for_production, configure_for_development

# Production: Detailed logging, generic error messages for security
configure_for_production()

# Development: Debug mode enabled, detailed errors
configure_for_development()

# Custom configuration
from di_manager import DIManager, DIConfig

config = DIConfig(
	debug_mode=True,
	enable_logging=True,
	log_security=True,
	log_scanning=True,
	strict_validation=True
)
manager = DIManager(config=config)
```

### Logging

Security and operational logging help track what the framework is doing:

```python
from di_manager import configure_logging
import logging

# Enable logging
configure_logging(
	enabled=True,
	log_security=True,      # Log security events
	log_scanning=True,      # Log module scanning
	log_instantiation=False,# Log instance creation (verbose)
	level=logging.INFO
)
```

## Advanced Features

### Resource Limits and Security

Protect against accidental or malicious scanning of large directories:

```python
from di_manager import DIManager, ScanConfig

# Configure scanning limits
scan_config = ScanConfig(
	max_depth=50,           # Maximum package nesting depth
	max_modules=10000,      # Maximum modules to scan
	timeout_seconds=300,    # 5-minute timeout
	allowed_modules={'myapp', 'mylib'}  # Only scan these packages
)

manager = DIManager()
manager.scan_modules("myapp", config=scan_config)
```

### Lifecycle Management

Properly clean up resources when shutting down:

```python
from di_manager import DIManager, managed, Scope

@managed(scope=Scope.SINGLETON)
class Database:
	def __init__(self) -> None:
		self.connection = self.connect()
	
	def __di_cleanup__(self) -> None:
		"""Called automatically during shutdown"""
		self.connection.close()

manager = DIManager()
try:
	manager.scan_modules("myapp")
	app = manager.start_application(MyApp)
	app.run()
finally:
	manager.shutdown()  # Calls __di_cleanup__ on all singletons
```

### Thread Safety

The framework is thread-safe for singleton creation:

```python
# Multiple threads can safely request the same singleton
# Only one instance will be created
import threading

def worker():
	service = manager.start_application(MyService)
	service.do_work()

threads = [threading.Thread(target=worker) for _ in range(10)]
for t in threads:
	t.start()
for t in threads:
	t.join()
```

## Error Handling

The framework provides clear error messages for common issues:

```python
from di_manager import (
	DIManager,
	DependencyResolutionError,
	CircularDependencyError,
	InvalidManagedClassError
)

try:
	manager = DIManager()
	manager.scan_modules("myapp")
	manager.start_application(MyClass)
except CircularDependencyError as e:
	print(f"Circular dependency detected: {e}")
except DependencyResolutionError as e:
	print(f"Cannot resolve dependency: {e}")
except InvalidManagedClassError as e:
	print(f"Invalid managed class: {e}")
```

## Best Practices

### Choosing the Right Scope

- **SINGLETON**: Use for stateless services, database connections, configuration, and shared resources
  - ✅ Database connection pools, API clients, configuration managers
  - ❌ Request-specific data, per-user sessions

- **TRANSIENT**: Use for lightweight, stateless objects that shouldn't be cached
  - ✅ Loggers with unique IDs, temporary calculators, formatters
  - ❌ Heavy objects like database connections

- **SCOPED**: Use for per-request or per-operation state
  - ✅ HTTP request contexts, database transactions, user sessions
  - ❌ Application-wide configuration, long-lived connections

### Dependency Design

**Do's:**
- ✅ Inject interfaces/abstractions when possible
- ✅ Keep constructors lightweight (defer heavy work to `__async_init__` or lazy properties)
- ✅ Use type hints on all constructor parameters
- ✅ Favor constructor injection over property injection
- ✅ Use scope callbacks for resource cleanup

**Don'ts:**
- ❌ Don't inject primitive types (str, int, etc.) - use configuration objects instead
- ❌ Don't create circular dependencies
- ❌ Don't perform I/O in `__init__` - use `__async_init__` or `__di_scope_enter__`
- ❌ Don't manually instantiate managed classes - always use the DI container

### Testing with DI-Manager

```python
# Option 1: Override dependencies by registering mocks first
def test_my_service():
    manager = DIManager()
    
    # Register a mock before scanning
    @managed(scope=Scope.SINGLETON)
    class MockDatabase:
        def query(self, sql): return "mock result"
    
    manager._registry[Database] = get_metadata(MockDatabase)
    manager.scan_modules("myapp")
    
    service = manager.start_application(MyService)
    assert service.get_data() == "mock result"

# Option 2: Use a separate test configuration
def test_with_test_config():
    config = DIConfig(debug_mode=True)
    manager = DIManager(config=config)
    manager.scan_modules("myapp.test_doubles")  # Test implementations
    # ... run tests
```

### Performance Tips

- Use `scan_package()` over `scan_modules()` for large codebases
- Set appropriate `ScanConfig` limits to avoid scanning unnecessary directories
- Prefer SINGLETON for expensive-to-create objects
- Use async initialization for I/O-heavy setup to avoid blocking

### Organization

```
myapp/
├── __init__.py
├── config.py          # Configuration classes
├── models/            # Data models
│   └── __init__.py
├── repositories/      # Data access layer (usually SINGLETON)
│   ├── __init__.py
│   └── user_repo.py
├── services/          # Business logic (SINGLETON or SCOPED)
│   ├── __init__.py
│   └── user_service.py
└── main.py            # Application entry point
```

## API Reference

### DIManager

```python
class DIManager:
    def __init__(self, config: Optional[DIConfig] = None)
    def scan_modules(self, *module_names: str) -> None
    def scan_package(self, package_name: str) -> None
    def auto_scan(self) -> None
    def start_application(self, entry_point: Type[T] | Callable[..., T]) -> T
    async def start_application_async(self, entry_point: Type[T] | Callable[..., T]) -> T
    def create_scope(self) -> ScopeContext
    def shutdown(self) -> None
    async def shutdown_async(self) -> None
    def clear_registry(self) -> None
    def get_registry(self) -> Dict[Type, ClassMetadata]
```

### @managed Decorator

```python
@managed(scope: Scope = Scope.SINGLETON, async_init: bool = False)
```

**Parameters:**
- `scope`: Lifecycle scope (SINGLETON, TRANSIENT, or SCOPED)
- `async_init`: Whether the class uses async initialization (`__async_init__`)

### Scope

```python
class Scope(Enum):
    SINGLETON = "singleton"  # One instance for entire application
    TRANSIENT = "transient"  # New instance every time
    SCOPED = "scoped"        # One instance per scope context
```

### DIConfig

```python
@dataclass
class DIConfig:
    debug_mode: bool = True              # Detailed errors vs generic
    enable_logging: bool = False         # Enable framework logging
    log_security: bool = True            # Log security events
    log_scanning: bool = True            # Log module scanning
    log_instantiation: bool = False      # Log instance creation
    strict_validation: bool = True       # Strict type validation
    allow_builtin_types: bool = False    # Allow primitive dependencies
```

### ScanConfig

```python
@dataclass
class ScanConfig:
    max_depth: int = 50                  # Max package nesting depth
    max_modules: int = 10000             # Max modules to scan
    timeout_seconds: float = 300.0       # Scan timeout (0 = no limit)
    allowed_modules: Set[str] = None     # Module allowlist (None = allow all)
```

### Lifecycle Hooks

**Singletons:**
- `__di_cleanup__(self)`: Called on `manager.shutdown()`
- `async __di_cleanup_async__(self)`: Async version

**Async Classes:**
- `async __async_init__(self)`: Called after `__init__` for async setup

**Scoped Dependencies:**
- `__di_scope_enter__(self)`: Called when instance created in scope
- `__di_scope_exit__(self)`: Called when scope exits
- `async __di_scope_enter_async__(self)`: Async enter hook
- `async __di_scope_exit_async__(self)`: Async exit hook

## Troubleshooting

### Common Issues

**Issue: `DependencyResolutionError: Cannot resolve dependency`**
```
Cause: A managed class depends on a class that isn't decorated with @managed
Fix: Ensure all dependencies are decorated, or check for typos in type hints
```

**Issue: `CircularDependencyError: Circular dependency detected`**
```
Cause: Class A depends on B, which depends on A (directly or indirectly)
Fix: Restructure your dependencies or introduce an interface/service locator pattern
```

**Issue: `ValueError: Entry point class not found in registry`**
```
Cause: Forgot to call scan_modules() before start_application()
Fix: Always scan before starting: manager.scan_modules("myapp")
```

**Issue: Module not found during scanning**
```
Cause: PYTHONPATH not set correctly or module not in sys.path
Fix: Ensure the module is importable: python -c "import myapp"
```

**Issue: Singleton created multiple times**
```
Cause: Multiple DIManager instances, or using async with sync methods
Fix: Use single manager instance, use start_application_async() for async classes
```

**Issue: Scope callbacks not called**
```
Cause: Using wrong scope (callbacks only work with Scope.SCOPED)
Fix: Change decorator to @managed(scope=Scope.SCOPED)
```

**Issue: Type hints not working**
```
Cause: Using strings in type hints without proper import
Fix: Use actual types: def __init__(self, db: Database) not def __init__(self, db: "Database")
Or use from __future__ import annotations at top of file
```

### Debugging Tips

**Enable debug logging:**
```python
from di_manager import configure_logging
import logging

configure_logging(
    enabled=True,
    log_scanning=True,
    log_instantiation=True,
    level=logging.DEBUG
)
```

**Inspect the registry:**
```python
manager = DIManager()
manager.scan_modules("myapp")

# See what was registered
for cls, metadata in manager.get_registry().items():
    print(f"{cls.__name__}: {metadata.dependencies}")
```

**Check dependency graph:**
```python
from di_manager.resolver import DependencyResolver

resolver = DependencyResolver(manager.get_registry())
try:
    resolver.validate_dependencies()
    print("✓ All dependencies valid")
except Exception as e:
    print(f"✗ Validation failed: {e}")
```

## Examples

The repository includes several complete examples demonstrating different features:

- **[basic_example.py](examples/basic_example.py)** - Synchronous dependency injection with class and function entry points
- **[scope_example.py](examples/scope_example.py)** - Demonstrates SINGLETON, TRANSIENT, and SCOPED lifecycles
- **[scope_callbacks_example.py](examples/scope_callbacks_example.py)** - Scope lifecycle callbacks for resource management
- **[async_example.py](examples/async_example.py)** - Comprehensive async/await example with async initialization, cleanup, and mixed dependencies
- **[deep_chain_demo.py](examples/deep_chain_demo.py)** - Handling very deep dependency chains
- **[error_handling_example.py](examples/error_handling_example.py)** - Error handling and validation patterns
- **[auto_scan_example.py](examples/auto_scan_example.py)** - Automatic package scanning
- **[venv_filtering_demo.py](examples/venv_filtering_demo.py)** - Scanner filtering behavior

Run any example with:
```bash
python3 examples/scope_callbacks_example.py
```

## Requirements

- Python 3.8+
- Type hints required on all constructor parameters

## Future Enhancements

The framework is designed to support:

- **Named Dependencies**: Multiple implementations of the same interface
- **Configuration Injection**: Inject values from configuration files

## License

MIT License - see [LICENSE](LICENSE) for details.

## Contributing

Contributions are welcome! Please ensure:

- All code uses tabs for indentation
- Type hints are included everywhere
- Docstrings are added to all modules, classes, and functions
- Tests are written for both happy and sad paths using `unittest`
