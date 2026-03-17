"""Example package for testing auto-scan functionality."""

from di_manager import managed, Scope


@managed(scope=Scope.SINGLETON)
class Database:
	"""Test database class."""
	
	def __init__(self) -> None:
		"""Initialize database."""
		self.connected = True


@managed(scope=Scope.SINGLETON)
class Repository:
	"""Test repository class."""
	
	def __init__(self, db: Database) -> None:
		"""Initialize repository with database."""
		self.db = db
