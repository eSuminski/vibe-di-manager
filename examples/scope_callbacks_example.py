"""
Example demonstrating scope lifecycle callbacks.

This example shows how to use __di_scope_enter__ and __di_scope_exit__
hooks to manage per-scope resources and track scope lifetimes.
"""

import time
import asyncio
from di_manager import DIManager, managed, Scope


# Example 1: Request tracking with scope callbacks
@managed(scope=Scope.SCOPED)
class RequestContext:
	"""Tracks per-request timing and metadata."""
	
	def __init__(self) -> None:
		self.request_id: str = ""
		self.start_time: float = 0.0
		self.end_time: float = 0.0
	
	def __di_scope_enter__(self) -> None:
		"""Called when the scope is entered and this instance is created."""
		self.request_id = f"req_{int(time.time() * 1000)}"
		self.start_time = time.time()
		print(f"[{self.request_id}] Request started at {self.start_time:.3f}")
	
	def __di_scope_exit__(self) -> None:
		"""Called when the scope is exiting."""
		self.end_time = time.time()
		duration = self.end_time - self.start_time
		print(f"[{self.request_id}] Request completed in {duration:.3f}s")


@managed(scope=Scope.SCOPED)
class DatabaseTransaction:
	"""Simulates a database transaction that should be committed or rolled back."""
	
	def __init__(self, context: RequestContext) -> None:
		self.context = context
		self.operations: list[str] = []
		self.committed = False
	
	def __di_scope_enter__(self) -> None:
		"""Begin the transaction when entering the scope."""
		print(f"[{self.context.request_id}] Database transaction started")
	
	def __di_scope_exit__(self) -> None:
		"""Commit or rollback the transaction when exiting the scope."""
		if not self.committed:
			print(f"[{self.context.request_id}] Rolling back {len(self.operations)} operations")
		else:
			print(f"[{self.context.request_id}] Transaction committed with {len(self.operations)} operations")
	
	def execute(self, operation: str) -> None:
		"""Execute a database operation."""
		self.operations.append(operation)
		print(f"[{self.context.request_id}] Executed: {operation}")
	
	def commit(self) -> None:
		"""Commit the transaction."""
		self.committed = True


@managed(scope=Scope.SCOPED)
class ServiceHandler:
	"""Service that uses the database transaction."""
	
	def __init__(self, db: DatabaseTransaction, context: RequestContext) -> None:
		self.db = db
		self.context = context
	
	def handle_request(self, should_succeed: bool) -> None:
		"""Handle a request that may succeed or fail."""
		print(f"[{self.context.request_id}] Handling request...")
		
		self.db.execute("INSERT INTO users VALUES (1, 'Alice')")
		self.db.execute("INSERT INTO orders VALUES (101, 1, 'Widget')")
		
		if should_succeed:
			self.db.commit()
			print(f"[{self.context.request_id}] Request succeeded")
		else:
			print(f"[{self.context.request_id}] Request failed, transaction will rollback")


# Example 2: Async scope callbacks
@managed(scope=Scope.SCOPED, async_init=True)
class AsyncResourcePool:
	"""Manages async resources with lifecycle hooks."""
	
	def __init__(self) -> None:
		self.connection = None
		self.pool_id = None
	
	async def __async_init__(self) -> None:
		"""Async initialization."""
		await asyncio.sleep(0.01)  # Simulate async setup
	
	async def __di_scope_enter_async__(self) -> None:
		"""Called when scope is entered - acquire resources."""
		self.pool_id = f"pool_{int(time.time() * 1000)}"
		print(f"[{self.pool_id}] Acquiring connection...")
		await asyncio.sleep(0.02)  # Simulate async connection
		self.connection = "Connected"
		print(f"[{self.pool_id}] Connection acquired")
	
	async def __di_scope_exit_async__(self) -> None:
		"""Called when scope is exiting - release resources."""
		print(f"[{self.pool_id}] Releasing connection...")
		await asyncio.sleep(0.01)  # Simulate async cleanup
		self.connection = None
		print(f"[{self.pool_id}] Connection released")


@managed(scope=Scope.SCOPED, async_init=True)
class AsyncWorker:
	"""Worker that uses the async resource pool."""
	
	def __init__(self, pool: AsyncResourcePool) -> None:
		self.pool = pool
	
	async def __async_init__(self) -> None:
		"""Async initialization."""
		pass
	
	async def do_work(self) -> str:
		"""Perform some work using the pool."""
		print(f"[{self.pool.pool_id}] Worker performing task...")
		await asyncio.sleep(0.05)
		return f"Work completed using {self.pool.connection}"


def example_sync_scope_callbacks() -> None:
	"""Demonstrate synchronous scope callbacks."""
	print("=" * 60)
	print("Example 1: Synchronous Scope Callbacks")
	print("=" * 60)
	
	manager = DIManager()
	manager.scan_modules(__name__)
	
	# Successful request
	print("\n--- Successful Request ---")
	with manager.create_scope():
		handler = manager.start_application(ServiceHandler)
		handler.handle_request(should_succeed=True)
	# Scope exit automatically calls __di_scope_exit__ on all scoped instances
	
	print("\n" + "-" * 60)
	time.sleep(0.1)  # Small delay to show different timestamps
	
	# Failed request (transaction will rollback)
	print("\n--- Failed Request (Rollback) ---")
	with manager.create_scope():
		handler = manager.start_application(ServiceHandler)
		handler.handle_request(should_succeed=False)
	# Transaction rolls back automatically in __di_scope_exit__
	
	print()


async def example_async_scope_callbacks() -> None:
	"""Demonstrate asynchronous scope callbacks."""
	print("=" * 60)
	print("Example 2: Asynchronous Scope Callbacks")
	print("=" * 60)
	
	manager = DIManager()
	manager.scan_modules(__name__)
	
	print("\n--- Async Scope with Resource Management ---")
	async with manager.create_scope():
		worker = await manager.start_application_async(AsyncWorker)
		result = await worker.do_work()
		print(f"Result: {result}")
	# Async scope exit automatically calls __di_scope_exit_async__
	
	print()


def main() -> None:
	"""Run all examples."""
	# Synchronous example
	example_sync_scope_callbacks()
	
	# Asynchronous example
	asyncio.run(example_async_scope_callbacks())
	
	print("=" * 60)
	print("All examples completed!")
	print("=" * 60)


if __name__ == "__main__":
	main()
