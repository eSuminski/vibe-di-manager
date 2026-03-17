"""Integration tests for the DI framework."""

import unittest
import sys
from types import ModuleType
from di_manager import DIManager, managed, Scope


class TestIntegration(unittest.TestCase):
	"""End-to-end integration tests."""
	
	def setUp(self) -> None:
		"""Set up test fixtures."""
		self.manager = DIManager()
		self._cleanup_test_modules()
	
	def tearDown(self) -> None:
		"""Clean up after tests."""
		self._cleanup_test_modules()
	
	def _cleanup_test_modules(self) -> None:
		"""Remove test modules from sys.modules."""
		modules_to_remove = [
			key for key in sys.modules.keys()
			if key.startswith('test_integration_module')
		]
		for module_name in modules_to_remove:
			del sys.modules[module_name]
	
	def _create_test_module(self, module_name: str, content: str) -> None:
		"""Create a test module dynamically."""
		module = ModuleType(module_name)
		exec(content, module.__dict__)
		sys.modules[module_name] = module
	
	def test_complete_application_workflow(self) -> None:
		"""Test a complete application workflow with multiple layers."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class DatabaseConnection:
	def __init__(self) -> None:
		self.connection_string = "db://localhost"
		self.connected = True
	
	def query(self, sql: str) -> str:
		return f"Result of: {sql}"

@managed(scope=Scope.SINGLETON)
class UserRepository:
	def __init__(self, db: DatabaseConnection) -> None:
		self.db = db
	
	def get_user(self, user_id: int) -> str:
		return self.db.query(f"SELECT * FROM users WHERE id={user_id}")

@managed(scope=Scope.SINGLETON)
class AuthService:
	def __init__(self, db: DatabaseConnection) -> None:
		self.db = db
	
	def authenticate(self, username: str) -> bool:
		result = self.db.query(f"SELECT * FROM users WHERE username='{username}'")
		return "Result" in result

@managed(scope=Scope.SINGLETON)
class UserService:
	def __init__(self, repo: UserRepository, auth: AuthService) -> None:
		self.repo = repo
		self.auth = auth
	
	def get_authenticated_user(self, user_id: int, username: str) -> str:
		if self.auth.authenticate(username):
			return self.repo.get_user(user_id)
		return "Unauthorized"

@managed(scope=Scope.SINGLETON)
class Application:
	def __init__(self, user_service: UserService) -> None:
		self.user_service = user_service
	
	def run(self) -> str:
		return self.user_service.get_authenticated_user(1, "admin")
"""
		self._create_test_module('test_integration_module_app', content)
		
		# Scan and start application
		self.manager.scan_modules('test_integration_module_app')
		
		module = sys.modules['test_integration_module_app']
		app = self.manager.start_application(module.Application)
		
		# Verify the application works
		result = app.run()
		self.assertIsNotNone(result)
		self.assertIn("Result of:", result)
	
	def test_diamond_dependency_pattern(self) -> None:
		"""Test handling of diamond dependency pattern."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class Config:
	def __init__(self) -> None:
		self.settings = {"key": "value"}

@managed(scope=Scope.SINGLETON)
class ServiceA:
	def __init__(self, config: Config) -> None:
		self.config = config

@managed(scope=Scope.SINGLETON)
class ServiceB:
	def __init__(self, config: Config) -> None:
		self.config = config

@managed(scope=Scope.SINGLETON)
class Application:
	def __init__(self, service_a: ServiceA, service_b: ServiceB) -> None:
		self.service_a = service_a
		self.service_b = service_b
"""
		self._create_test_module('test_integration_module_diamond', content)
		
		self.manager.scan_modules('test_integration_module_diamond')
		
		module = sys.modules['test_integration_module_diamond']
		app = self.manager.start_application(module.Application)
		
		# Both services should share the same Config singleton
		self.assertIs(app.service_a.config, app.service_b.config)
		self.assertEqual(app.service_a.config.settings["key"], "value")
	
	def test_function_entry_point_with_complex_dependencies(self) -> None:
		"""Test function entry point with complex dependency tree."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class Logger:
	def __init__(self) -> None:
		self.logs = []
	
	def log(self, message: str) -> None:
		self.logs.append(message)

@managed(scope=Scope.SINGLETON)
class DataProcessor:
	def __init__(self, logger: Logger) -> None:
		self.logger = logger
	
	def process(self, data: str) -> str:
		self.logger.log(f"Processing: {data}")
		return data.upper()

@managed(scope=Scope.SINGLETON)
class Validator:
	def __init__(self, logger: Logger) -> None:
		self.logger = logger
	
	def validate(self, data: str) -> bool:
		self.logger.log(f"Validating: {data}")
		return len(data) > 0

def main_function(processor: DataProcessor, validator: Validator) -> str:
	data = "test data"
	if validator.validate(data):
		return processor.process(data)
	return "Invalid"
"""
		self._create_test_module('test_integration_module_func', content)
		
		self.manager.scan_modules('test_integration_module_func')
		
		module = sys.modules['test_integration_module_func']
		result = self.manager.start_application(module.main_function)
		
		self.assertEqual(result, "TEST DATA")
	
	def test_multiple_module_scanning(self) -> None:
		"""Test scanning and coordinating dependencies across multiple modules."""
		content_db = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class Database:
	def __init__(self) -> None:
		self.name = "PostgreSQL"
"""
		content_repo = """
from di_manager import managed, Scope
from test_integration_module_db import Database

@managed(scope=Scope.SINGLETON)
class Repository:
	def __init__(self, db: Database) -> None:
		self.db = db
"""
		content_service = """
from di_manager import managed, Scope
from test_integration_module_repo import Repository

@managed(scope=Scope.SINGLETON)
class Service:
	def __init__(self, repo: Repository) -> None:
		self.repo = repo
	
	def get_db_name(self) -> str:
		return self.repo.db.name
"""
		self._create_test_module('test_integration_module_db', content_db)
		self._create_test_module('test_integration_module_repo', content_repo)
		self._create_test_module('test_integration_module_service', content_service)
		
		# Scan all modules
		self.manager.scan_modules(
			'test_integration_module_db',
			'test_integration_module_repo',
			'test_integration_module_service'
		)
		
		# Start with the service
		service_module = sys.modules['test_integration_module_service']
		service = self.manager.start_application(service_module.Service)
		
		# Verify the chain works
		self.assertEqual(service.get_db_name(), "PostgreSQL")
	
	def test_deep_dependency_chain(self) -> None:
		"""Test a deep dependency chain (5+ levels)."""
		content = """
from di_manager import managed, Scope

@managed(scope=Scope.SINGLETON)
class Level0:
	def __init__(self) -> None:
		self.level = 0

@managed(scope=Scope.SINGLETON)
class Level1:
	def __init__(self, l0: Level0) -> None:
		self.prev = l0
		self.level = 1

@managed(scope=Scope.SINGLETON)
class Level2:
	def __init__(self, l1: Level1) -> None:
		self.prev = l1
		self.level = 2

@managed(scope=Scope.SINGLETON)
class Level3:
	def __init__(self, l2: Level2) -> None:
		self.prev = l2
		self.level = 3

@managed(scope=Scope.SINGLETON)
class Level4:
	def __init__(self, l3: Level3) -> None:
		self.prev = l3
		self.level = 4

@managed(scope=Scope.SINGLETON)
class Level5:
	def __init__(self, l4: Level4) -> None:
		self.prev = l4
		self.level = 5
"""
		self._create_test_module('test_integration_module_deep', content)
		
		self.manager.scan_modules('test_integration_module_deep')
		
		module = sys.modules['test_integration_module_deep']
		result = self.manager.start_application(module.Level5)
		
		# Trace back through the chain
		self.assertEqual(result.level, 5)
		self.assertEqual(result.prev.level, 4)
		self.assertEqual(result.prev.prev.level, 3)
		self.assertEqual(result.prev.prev.prev.level, 2)
		self.assertEqual(result.prev.prev.prev.prev.level, 1)
		self.assertEqual(result.prev.prev.prev.prev.prev.level, 0)


if __name__ == '__main__':
	unittest.main()
