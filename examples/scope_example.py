"""
Example demonstrating SINGLETON, TRANSIENT, and SCOPED lifecycles.

This example shows how different scopes behave:
- SINGLETON: One instance for the entire application
- TRANSIENT: New instance every time
- SCOPED: One instance per scope context
"""

from di_manager import DIManager, managed, Scope


@managed(scope=Scope.SINGLETON)
class Database:
	"""Singleton database connection - one instance shared globally."""
	
	_instance_count = 0
	
	def __init__(self) -> None:
		"""Initialize the database."""
		Database._instance_count += 1
		self.instance_id = Database._instance_count
		print(f"Database instance #{self.instance_id} created")


@managed(scope=Scope.TRANSIENT)
class Logger:
	"""Transient logger - new instance every time it's requested."""
	
	_instance_count = 0
	
	def __init__(self) -> None:
		"""Initialize the logger."""
		Logger._instance_count += 1
		self.instance_id = Logger._instance_count
		print(f"Logger instance #{self.instance_id} created")
	
	def log(self, message: str) -> None:
		"""Log a message."""
		print(f"[Logger #{self.instance_id}] {message}")


@managed(scope=Scope.SCOPED)
class RequestContext:
	"""Scoped request context - one instance per request/scope."""
	
	_instance_count = 0
	
	def __init__(self) -> None:
		"""Initialize the request context."""
		RequestContext._instance_count += 1
		self.instance_id = RequestContext._instance_count
		print(f"RequestContext instance #{self.instance_id} created")


@managed(scope=Scope.TRANSIENT)
class UserService:
	"""User service with mixed dependencies (transient to show fresh dependencies)."""
	
	def __init__(self, db: Database, logger: Logger, context: RequestContext) -> None:
		"""Initialize with dependencies."""
		self.db = db
		self.logger = logger
		self.context = context
		print(f"UserService created with DB #{db.instance_id}, Logger #{logger.instance_id}, Context #{context.instance_id}")
	
	def get_user(self, user_id: int) -> str:
		"""Get a user by ID."""
		self.logger.log(f"Getting user {user_id} from DB #{self.db.instance_id} in context #{self.context.instance_id}")
		return f"User {user_id}"


def main() -> None:
	"""Demonstrate the different scopes."""
	print("=== DI-Manager Scope Example ===\n")
	
	manager = DIManager()
	manager.scan_modules(__name__)
	
	# 1. Singleton behavior
	print("1. SINGLETON Scope (Database):")
	print("   Getting Database twice - should reuse same instance")
	db1 = manager._get_or_create_instance(Database)
	db2 = manager._get_or_create_instance(Database)
	print(f"   Same instance? {db1 is db2} (both are #{db1.instance_id})\n")
	
	# 2. Transient behavior
	print("2. TRANSIENT Scope (Logger):")
	print("   Getting Logger twice - should create new instances")
	logger1 = manager._get_or_create_instance(Logger)
	logger2 = manager._get_or_create_instance(Logger)
	print(f"   Same instance? {logger1 is logger2} (#{logger1.instance_id} vs #{logger2.instance_id})\n")
	
	# 3. Scoped behavior
	print("3. SCOPED Scope (RequestContext):")
	print("   Without explicit scope - uses default scope:")
	ctx1 = manager._get_or_create_instance(RequestContext)
	ctx2 = manager._get_or_create_instance(RequestContext)
	print(f"   Same instance? {ctx1 is ctx2} (both are #{ctx1.instance_id})")
	
	print("\n   With explicit scopes - different instances per scope:")
	with manager.create_scope():
		print("   Scope 1:")
		ctx3 = manager._get_or_create_instance(RequestContext)
		ctx4 = manager._get_or_create_instance(RequestContext)
		print(f"   Within scope 1, same instance? {ctx3 is ctx4} (both are #{ctx3.instance_id})")
	
	with manager.create_scope():
		print("   Scope 2:")
		ctx5 = manager._get_or_create_instance(RequestContext)
		ctx6 = manager._get_or_create_instance(RequestContext)
		print(f"   Within scope 2, same instance? {ctx5 is ctx6} (both are #{ctx5.instance_id})")
		print(f"   Different from scope 1? {ctx3 is not ctx5} (#{ctx3.instance_id} vs #{ctx5.instance_id})\n")
	
	# 4. Mixed scopes in action
	print("4. Mixed Scopes (UserService with all three scopes):")
	print("   Creating UserService in two different scopes:")
	
	with manager.create_scope():
		print("   Request 1:")
		service1 = manager.start_application(UserService)
		result1 = service1.get_user(123)
	
	with manager.create_scope():
		print("\n   Request 2:")
		service2 = manager.start_application(UserService)
		result2 = service2.get_user(456)
		
		print("\n   Analysis:")
		print(f"   - Same Database? {service1.db is service2.db} (SINGLETON)")
		print(f"   - Same Logger? {service1.logger is service2.logger} (TRANSIENT - each gets new)")
		print(f"   - Same Context? {service1.context is service2.context} (SCOPED - different scopes)")


if __name__ == "__main__":
	main()
