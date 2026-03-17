"""
Async example demonstrating DI-Manager's async support.

This example shows:
- Classes with async initialization using __async_init__()
- Async dependency injection
- Mixed sync/async dependency chains
- Async application startup
- Async cleanup hooks
"""

import asyncio
import sys
sys.path.insert(0, '/workspace/src')

from di_manager import DIManager, managed, Scope


# Async managed classes
@managed(scope=Scope.SINGLETON, async_init=True)
class AsyncDatabaseConnection:
	"""Database connection with async initialization."""
	
	def __init__(self) -> None:
		"""Synchronous constructor - no async operations here."""
		print("  [DB] Constructing AsyncDatabaseConnection...")
		self.connection = None
		self.connected = False
	
	async def __async_init__(self) -> None:
		"""Async initialization - called automatically by DI framework."""
		print("  [DB] Async initializing database connection...")
		# Simulate async connection
		await asyncio.sleep(0.1)
		self.connection = "postgresql://localhost:5432/async_db"
		self.connected = True
		print(f"  [DB] Connected to: {self.connection}")
	
	async def query(self, sql: str) -> str:
		"""Execute an async query."""
		await asyncio.sleep(0.05)  # Simulate async I/O
		return f"Result of: {sql}"
	
	async def __di_cleanup_async__(self) -> None:
		"""Async cleanup hook - called by shutdown_async()."""
		print("  [DB] Closing async database connection...")
		await asyncio.sleep(0.05)
		self.connected = False
		self.connection = None
		print("  [DB] Connection closed")


@managed(scope=Scope.SINGLETON, async_init=True)
class AsyncCacheService:
	"""Cache service with async initialization."""
	
	def __init__(self) -> None:
		"""Synchronous constructor."""
		print("  [CACHE] Constructing AsyncCacheService...")
		self.cache = None
	
	async def __async_init__(self) -> None:
		"""Async initialization."""
		print("  [CACHE] Connecting to async cache (Redis)...")
		await asyncio.sleep(0.1)
		self.cache = {}  # Simulated cache
		print("  [CACHE] Cache connected")
	
	async def get(self, key: str) -> str | None:
		"""Get value from cache."""
		await asyncio.sleep(0.01)
		return self.cache.get(key)
	
	async def set(self, key: str, value: str) -> None:
		"""Set value in cache."""
		await asyncio.sleep(0.01)
		self.cache[key] = value
	
	async def __di_cleanup_async__(self) -> None:
		"""Async cleanup."""
		print("  [CACHE] Disconnecting from cache...")
		await asyncio.sleep(0.05)
		self.cache = None
		print("  [CACHE] Cache disconnected")


@managed(scope=Scope.SINGLETON, async_init=True)
class AsyncUserRepository:
	"""Repository with both sync and async dependencies."""
	
	def __init__(self, db: AsyncDatabaseConnection, cache: AsyncCacheService) -> None:
		"""Constructor with injected dependencies."""
		print("  [REPO] Constructing AsyncUserRepository...")
		self.db = db
		self.cache = cache
	
	async def __async_init__(self) -> None:
		"""Async initialization."""
		print("  [REPO] Initializing user repository...")
		await asyncio.sleep(0.05)
		print("  [REPO] Repository ready")
	
	async def get_user(self, user_id: int) -> dict:
		"""Get a user by ID with caching."""
		cache_key = f"user:{user_id}"
		
		# Try cache first
		cached = await self.cache.get(cache_key)
		if cached:
			print(f"  [REPO] Cache hit for user {user_id}")
			return {"id": user_id, "name": cached, "source": "cache"}
		
		# Query database
		result = await self.db.query(f"SELECT * FROM users WHERE id={user_id}")
		user_name = f"User {user_id}"
		
		# Store in cache
		await self.cache.set(cache_key, user_name)
		
		return {
			"id": user_id,
			"name": user_name,
			"query_result": result,
			"source": "database"
		}


@managed(scope=Scope.SINGLETON, async_init=True)
class AsyncEmailService:
	"""Email service with async operations."""
	
	def __init__(self, db: AsyncDatabaseConnection) -> None:
		print("  [EMAIL] Constructing AsyncEmailService...")
		self.db = db
	
	async def __async_init__(self) -> None:
		print("  [EMAIL] Initializing email service...")
		await asyncio.sleep(0.05)
		print("  [EMAIL] Email service ready")
	
	async def send_email(self, to: str, subject: str) -> None:
		"""Send an async email."""
		print(f"  [EMAIL] Sending async email to {to}: {subject}")
		await asyncio.sleep(0.1)  # Simulate async send
		print(f"  [EMAIL] Email sent successfully")


@managed(scope=Scope.SINGLETON, async_init=True)
class AsyncUserService:
	"""Business logic for user operations."""
	
	def __init__(self, repo: AsyncUserRepository, email: AsyncEmailService) -> None:
		print("  [SERVICE] Constructing AsyncUserService...")
		self.repo = repo
		self.email = email
	
	async def __async_init__(self) -> None:
		print("  [SERVICE] Initializing user service...")
		await asyncio.sleep(0.05)
		print("  [SERVICE] Service ready")
	
	async def register_user(self, user_id: int, email_addr: str) -> dict:
		"""Register a new user."""
		user = await self.repo.get_user(user_id)
		await self.email.send_email(email_addr, f"Welcome {user['name']}!")
		return user


@managed(scope=Scope.SINGLETON, async_init=True)
class AsyncApplication:
	"""Main async application."""
	
	def __init__(self, user_service: AsyncUserService) -> None:
		print("  [APP] Constructing AsyncApplication...")
		self.user_service = user_service
	
	async def __async_init__(self) -> None:
		print("  [APP] Async initializing application...")
		await asyncio.sleep(0.05)
		print("  [APP] Application ready")
	
	async def run(self) -> None:
		"""Run the async application."""
		print("\n[APP] Running async application...\n")
		
		# First user - will hit database
		user1 = await self.user_service.register_user(42, "user42@example.com")
		print(f"[APP] Registered user: {user1['name']} (from {user1['source']})")
		
		# Same user - will hit cache
		user2 = await self.user_service.register_user(42, "user42@example.com")
		print(f"[APP] Retrieved user: {user2['name']} (from {user2['source']})")
		
		print("\n[APP] Application completed successfully")


async def main() -> None:
	"""Main async entry point using async function."""
	print("=== DI-Manager Async Example ===\n")
	print("Initializing DI Manager and scanning modules...\n")
	
	manager = DIManager()
	
	# Scan current module for managed classes
	manager.scan_modules('__main__')
	
	print("Starting async application...\n")
	
	try:
		# Start application using async entry point
		app = await manager.start_application_async(AsyncApplication)
		await app.run()
	finally:
		print("\nShutting down...\n")
		await manager.shutdown_async()
		print("\n=== Shutdown complete ===")


async def main_with_function() -> None:
	"""Alternative: Using async function as entry point."""
	print("\n\n=== DI-Manager Async Function Entry Point Example ===\n")
	
	manager = DIManager()
	manager.scan_modules('__main__')
	
	# Define async function that receives dependencies
	async def app_function(service: AsyncUserService) -> str:
		"""Application logic as async function."""
		print("[FUNC] Running application function...")
		user = await service.register_user(99, "func@example.com")
		return f"Processed user: {user['name']}"
	
	try:
		# Start using async function as entry point
		result = await manager.start_application_async(app_function)
		print(f"[FUNC] Result: {result}")
	finally:
		await manager.shutdown_async()


if __name__ == '__main__':
	# Run the class-based example
	asyncio.run(main())
	
	# Uncomment to run the function-based example
	# asyncio.run(main_with_function())
