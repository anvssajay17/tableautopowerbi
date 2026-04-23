import re
import networkx as nx
from .parser import ColumnInfo, CalculatedField, ParameterInfo


class DependencyGraph:
    def __init__(self):
        self.graph = nx.DiGraph()
        self._name_registry: dict[str, str] = {}  # normalized_name -> "raw_column" | "calculated_field" | "parameter"
        self._calc_field_map: dict[str, CalculatedField] = {}

    def _normalize(self, name: str) -> str:
        return re.sub(r'[\[\]\s]+', '', name).lower()

    def build(self, columns: list[ColumnInfo], calculated_fields: list[CalculatedField]):
        # Register all names
        for col in columns:
            norm = self._normalize(col.name)
            if not col.is_calculated:
                self._name_registry[norm] = "raw_column"
            self.graph.add_node(norm)

        for cf in calculated_fields:
            norm = self._normalize(cf.name)
            self._name_registry[norm] = "calculated_field"
            self._calc_field_map[norm] = cf
            self.graph.add_node(norm)

        # Add edges
        for cf in calculated_fields:
            norm = self._normalize(cf.name)
            refs = re.findall(r'\[([^\]]+)\]', cf.formula)
            for ref in refs:
                ref_norm = self._normalize(ref)
                if ref_norm in self._name_registry:
                    if self._name_registry[ref_norm] == "calculated_field":
                        self.graph.add_edge(ref_norm, norm)

        # Detect cycles and mark cycle members as MANUAL
        self._cycle_members: set[str] = set()
        try:
            cycles = list(nx.simple_cycles(self.graph))
            for cycle in cycles:
                for node in cycle:
                    self._cycle_members.add(node)
        except Exception:
            pass

    def register_parameters(self, parameters: list[ParameterInfo]):
        """Register Tableau parameters so formula refs to them are not flagged unresolvable."""
        for param in parameters:
            norm = self._normalize(param.name)
            self._name_registry[norm] = "parameter"
            if norm not in self.graph:
                self.graph.add_node(norm)

    def get_translation_order(self) -> list[str]:
        try:
            order = list(nx.topological_sort(self.graph))
            return order
        except nx.NetworkXUnfeasible:
            return list(self.graph.nodes)

    def get_dependencies(self, field_name: str) -> list[str]:
        norm = self._normalize(field_name)
        if norm not in self.graph:
            return []
        try:
            ancestors = nx.ancestors(self.graph, norm)
            return list(ancestors)
        except Exception:
            return []

    def is_in_cycle(self, field_name: str) -> bool:
        return self._normalize(field_name) in self._cycle_members

    def has_calc_dependencies(self, field_name: str) -> bool:
        norm = self._normalize(field_name)
        deps = self.get_dependencies(field_name)
        return any(self._name_registry.get(d) == "calculated_field" for d in deps)

    def is_unresolvable(self, field_name: str, formula: str) -> bool:
        """Return True only if the formula references a field that cannot be resolved.
        Parameters, dot-qualified references, and empty formulas are never unresolvable."""
        if not formula or not formula.strip():
            return False
        refs = re.findall(r'\[([^\]]+)\]', formula)
        for ref in refs:
            # Skip dot-qualified references like [Parameters].[Param 1] or [Schema].[Table]
            if '.' in ref:
                continue
            ref_norm = self._normalize(ref)
            if ref_norm not in self._name_registry:
                return True
        return False
