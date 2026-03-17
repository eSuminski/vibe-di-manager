"""
Dependency resolution and validation for the DI framework.

This module provides functionality to validate dependency graphs, detect
circular dependencies, and determine the correct instantiation order.

Uses iterative algorithms to avoid recursion depth limits and handle
arbitrarily deep dependency chains.
"""

from typing import Type, Dict, List, Set, Tuple
from .metadata import ClassMetadata
from .exceptions import CircularDependencyError, DependencyResolutionError


class DependencyResolver:
	"""
	Resolves and validates dependencies between managed classes.
	
	This class analyzes the dependency graph to ensure all dependencies can
	be resolved and there are no circular references. It also provides
	topological sorting to determine the correct instantiation order.
	
	Uses iterative algorithms to avoid Python's recursion depth limit,
	allowing handling of arbitrarily deep dependency chains.
	"""
	
	def __init__(self, registry: Dict[Type, ClassMetadata]) -> None:
		"""
		Initialize the resolver with a registry of managed classes.
		
		Args:
			registry: Dictionary mapping class types to their metadata
		"""
		self.registry = registry
	
	def validate_dependencies(self) -> None:
		"""
		Validate that all dependencies can be resolved and no cycles exist.
		
		This method checks:
		1. All required dependencies are registered (decorated with @managed)
		2. No circular dependencies exist in the dependency graph
		
		Raises:
			DependencyResolutionError: If a required dependency is not registered
			CircularDependencyError: If a circular dependency is detected
		"""
		# Check that all dependencies are registered
		for cls, metadata in self.registry.items():
			for dep_type in metadata.dependencies:
				if dep_type not in self.registry:
					raise DependencyResolutionError(cls, dep_type)
		
		# Check for circular dependencies using iterative DFS
		self._detect_circular_dependency_iterative()
	
	def _detect_circular_dependency_iterative(self) -> None:
		"""
		Detect circular dependencies using iterative depth-first search.
		
		Uses an explicit stack instead of recursion to avoid stack overflow
		on deep dependency chains. This allows handling of arbitrarily deep
		dependency graphs without hitting Python's recursion limit.
		
		Raises:
			CircularDependencyError: If a circular dependency is detected
		"""
		# Track globally visited nodes across all DFS traversals
		globally_visited: Set[Type] = set()
		
		# Check each connected component of the graph
		for start_cls in self.registry:
			if start_cls in globally_visited:
				continue
			
			# Stack entries: (class, path_from_start)
			stack: List[Tuple[Type, List[Type]]] = [(start_cls, [])]
			
			while stack:
				cls, path = stack.pop()
				
				# Check for cycle - if class is already in the path, we have a cycle
				if cls in path:
					# Build the cycle for error message
					circular_chain = path[path.index(cls):] + [cls]
					raise CircularDependencyError(circular_chain)
				
				# Skip if already fully explored in a previous traversal
				if cls in globally_visited:
					continue
				
				# Mark as visited
				globally_visited.add(cls)
				
				# Get dependencies
				if cls not in self.registry:
					continue
				
				metadata = self.registry[cls]
				new_path = path + [cls]
				
				# Add dependencies to stack for exploration
				for dep_type in metadata.dependencies:
					if dep_type in self.registry:
						stack.append((dep_type, new_path))
	
	def _detect_circular_dependency(
		self,
		cls: Type,
		visited_chain: List[Type]
	) -> None:
		"""
		Legacy recursive method - kept for compatibility.
		
		Note: This method may hit recursion limits on very deep chains.
		Use _detect_circular_dependency_iterative() instead.
		
		Args:
			cls: The current class being examined
			visited_chain: List of classes visited in the current path
		
		Raises:
			CircularDependencyError: If a cycle is detected
		"""
		# Check if we've seen this class in the current path
		if cls in visited_chain:
			# Create the circular chain for the error message
			cycle_start = visited_chain.index(cls)
			circular_chain = visited_chain[cycle_start:] + [cls]
			raise CircularDependencyError(circular_chain)
		
		# Add current class to the visited chain
		new_chain = visited_chain + [cls]
		
		# Get metadata for this class
		if cls not in self.registry:
			# Not a managed class - skip (this will be caught by validate_dependencies)
			return
		
		metadata = self.registry[cls]
		
		# Recursively check all dependencies
		for dep_type in metadata.dependencies:
			self._detect_circular_dependency(dep_type, new_chain)
	
	def get_instantiation_order(self) -> List[Type]:
		"""
		Determine the correct order to instantiate classes based on dependencies.
		
		Uses topological sorting to ensure dependencies are instantiated before
		the classes that depend on them.
		
		Returns:
			List of class types in dependency order (dependencies first)
		
		Raises:
			DependencyResolutionError: If dependencies cannot be resolved
			CircularDependencyError: If a circular dependency exists
		"""
		# First validate the dependency graph
		self.validate_dependencies()
		
		# Perform topological sort using Kahn's algorithm
		# Calculate in-degree for each node
		in_degree: Dict[Type, int] = {cls: 0 for cls in self.registry}
		adjacency: Dict[Type, List[Type]] = {cls: [] for cls in self.registry}
		
		# Build adjacency list and calculate in-degrees
		for cls, metadata in self.registry.items():
			for dep_type in metadata.dependencies:
				adjacency[dep_type].append(cls)
				in_degree[cls] += 1
		
		# Find all nodes with no incoming edges
		queue: List[Type] = [cls for cls, degree in in_degree.items() if degree == 0]
		result: List[Type] = []
		
		# Process nodes in topological order
		while queue:
			# Remove a node with no incoming edges
			current = queue.pop(0)
			result.append(current)
			
			# For each node dependent on current
			for dependent in adjacency[current]:
				in_degree[dependent] -= 1
				if in_degree[dependent] == 0:
					queue.append(dependent)
		
		# If we haven't processed all nodes, there's a cycle
		# (This shouldn't happen as we validated earlier, but check anyway)
		if len(result) != len(self.registry):
			raise CircularDependencyError([])
		
		return result
	
	def get_dependencies_for(self, cls: Type) -> List[Type]:
		"""
		Get the direct dependencies of a specific class.
		
		Args:
			cls: The class to get dependencies for
		
		Returns:
			List of dependency types required by the class
		
		Raises:
			ValueError: If the class is not in the registry
		"""
		if cls not in self.registry:
			raise ValueError(
				f"Class '{cls.__name__}' is not registered in the DI framework"
			)
		return self.registry[cls].dependencies.copy()
