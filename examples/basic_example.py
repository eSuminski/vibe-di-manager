"""
Example application demonstrating the DI-Manager framework.

This example shows:
- Marking classes with @managed
- Module scanning
- Dependency injection
- Singleton scope behavior
- Both class and function entry points
"""

import sys
sys.path.insert(0, '/workspace/src')

from di_manager import DIManager, managed, Scope


# Define managed classes
@managed(scope=Scope.SINGLETON)
class DatabaseConnection:
	"""Simulated database connection."""
	
	def __init__(self) -> None:
		print("  [DB] Initializing database connection...")
		self.connection_string = "postgresql://localhost:5432/mydb"
		self.connected = True
		print(f"  [DB] Connected to: {self.connection_string}")
	
	def query(self, sql: str) -> str:
		"""Execute a query."""
		return f"Result of: {sql}"


@managed(scope=Scope.SINGLETON)
class UserRepository:
	"""Repository for user data access."""
	
	def __init__(self, db: DatabaseConnection) -> None:
		print("  [REPO] Initializing UserRepository...")
		self.db = db
		print("  [REPO] UserRepository ready")
	
	def get_user(self, user_id: int) -> dict:
		"""Get a user by ID."""
		result = self.db.query(f"SELECT * FROM users WHERE id={user_id}")
		return {
			"id": user_id,
			"name": f"User {user_id}",
			"query_result": result
		}


@managed(scope=Scope.SINGLETON)
class EmailService:
	"""Service for sending emails."""
	
	def __init__(self, db: DatabaseConnection) -> None:
		print("  [EMAIL] Initializing EmailService...")
		self.db = db
		print("  [EMAIL] EmailService ready")
	
	def send_email(self, to: str, subject: str) -> None:
		"""Send an email."""
		print(f"  [EMAIL] Sending email to {to}: {subject}")


@managed(scope=Scope.SINGLETON)
class UserService:
	"""Business logic for user operations."""
	
	def __init__(self, repo: UserRepository, email: EmailService) -> None:
		print("  [SERVICE] Initializing UserService...")
		self.repo = repo
		self.email = email
		print("  [SERVICE] UserService ready")
	
	def register_user(self, user_id: int, email_addr: str) -> dict:
		"""Register a new user."""
		user = self.repo.get_user(user_id)
		self.email.send_email(email_addr, f"Welcome {user['name']}!")
		return user


@managed(scope=Scope.SINGLETON)
class Application:
	"""Main application class."""
	
	def __init__(self, user_service: UserService) -> None:
		print("  [APP] Initializing Application...")
		self.user_service = user_service
		print("  [APP] Application ready")
	
	def run(self) -> None:
		"""Run the application."""
		print("\n[APP] Running application...")
		user = self.user_service.register_user(42, "user@example.com")
		print(f"[APP] Registered user: {user['name']}")
		print(f"[APP] Query result: {user['query_result']}")


def main_function(service: UserService) -> str:
	"""Alternative entry point using a function."""
	print("\n[MAIN_FUNC] Running function entry point...")
	user = service.register_user(100, "function@example.com")
	return f"Function completed: {user['name']}"


if __name__ == "__main__":
	print("=" * 60)
	print("DI-Manager Example Application")
	print("=" * 60)
	
	# Create the DI manager
	manager = DIManager()
	
	# Scan this module for managed classes
	print("\n[DI-Manager] Scanning modules...")
	manager.scan_modules("__main__")
	print(f"[DI-Manager] Found {len(manager.get_registry())} managed classes")
	
	# Example 1: Start with a class entry point
	print("\n" + "=" * 60)
	print("Example 1: Class Entry Point")
	print("=" * 60)
	print("\n[DI-Manager] Instantiating Application...")
	app = manager.start_application(Application)
	app.run()
	
	# Example 2: Start with a function entry point
	print("\n" + "=" * 60)
	print("Example 2: Function Entry Point")
	print("=" * 60)
	print("\n[DI-Manager] Calling main_function...")
	result = manager.start_application(main_function)
	print(f"[RESULT] {result}")
	
	# Example 3: Demonstrate singleton behavior
	print("\n" + "=" * 60)
	print("Example 3: Singleton Behavior")
	print("=" * 60)
	print("\n[DI-Manager] Creating another Application instance...")
	app2 = manager.start_application(Application)
	
	print(f"\n[SINGLETON CHECK]")
	print(f"  app is app2: {app is app2}")
	print(f"  app.user_service is app2.user_service: {app.user_service is app2.user_service}")
	print(f"  app.user_service.repo is app2.user_service.repo: {app.user_service.repo is app2.user_service.repo}")
	print(f"  app.user_service.repo.db is app2.user_service.repo.db: {app.user_service.repo.db is app2.user_service.repo.db}")
	
	print("\n" + "=" * 60)
	print("All examples completed successfully!")
	print("=" * 60)
