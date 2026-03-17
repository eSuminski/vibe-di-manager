"""Services submodule for testing auto-scan."""

from di_manager import managed, Scope


@managed(scope=Scope.SINGLETON)
class ServiceA:
	"""Test service A with no dependencies."""
	
	def __init__(self) -> None:
		"""Initialize service."""
		self.name = "ServiceA"


@managed(scope=Scope.SINGLETON)
class ServiceB:
	"""Test service B with dependency on ServiceA."""
	
	def __init__(self, service_a: ServiceA) -> None:
		"""Initialize service with dependency."""
		self.service_a = service_a
		self.name = "ServiceB"
