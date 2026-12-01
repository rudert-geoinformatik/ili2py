"""
The ground the class specs (`specs`) are built on: the scopes the rendered code sees, the
declaration of a class and the replacement of the names by keys once all classes are declared.

The structure names types as they are written in the rendered modules: local names, names
imported from other modules (often with an alias), packages followed by a dotted path or
classes nested in the class body. Python resolves them by the scope of the module and of the
class body, so the builder does the same (`Scope`) and replaces every name by the key of the
class it stands for.

The builders stack on top of each other, each one knows a part of the rendered files:

- `BaseSpecBuilder`: scopes, declaration and names (this module)
- `GeometrySpecBuilder`: coord types and line types (`spec_geometry`)
- `DefinitionSpecBuilder`: domain types, enumerations and classes (`spec_definitions`)
- `SpecBuilder`: references, xtf_opening, baskets and the whole library (`spec_builder`)
"""

import ast
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar

from ili2py.readers.xtf.specs import ChoiceSpec, ClassSpec, ModuleSpec, PropertySpec
from ili2py.writers.py.python_structure import Library, MetaAttribute, Module


@dataclass
class Scope:
    """
    The names a piece of rendered code sees, name -> key. A class body sees its own names and
    the ones of its module, not the ones of an enclosing class (as python does it).

    Attributes:
        names: The names defined in the scope.
        parent: The scope looked up if a name is not defined here.
    """

    names: dict[str, str] = field(default_factory=dict)
    parent: "Scope | None" = None

    def define(self, name: str, key: str) -> None:
        """
        Binds a name to the key of a class, a later definition shadows an earlier one as a
        later import or class statement does in python.

        Args:
            name: The name as the rendered code writes it.
            key: The key of the class it stands for.
        """
        self.names[name] = key

    def lookup(self, name: str) -> str | None:
        """
        The key of a name, looked up here first and in the parent scopes after.

        Args:
            name: The name as the rendered code writes it.

        Returns:
            The key, None if the name is no class of the library (e.g. `str` or `Any`).
        """
        if name in self.names:
            return self.names[name]
        return self.parent.lookup(name) if self.parent else None


@dataclass
class Place:
    """
    Where a class is defined: on module level or in the body of another class.

    Attributes:
        key: The key of the module or of the enclosing class.
        scope: The scope the name of the class is defined in.
        module: The scope of the module, every class body looks up there.
        nested: If the class is defined in a class body.
    """

    key: str
    scope: Scope
    module: Scope
    nested: bool = False

    @classmethod
    def module_level(cls, key: str, scope: Scope) -> "Place":
        """
        The place of the classes of a module, the module is its own outermost scope.

        Args:
            key: The key of the module.
            scope: The names the module sees by its imports.

        Returns:
            The place.
        """
        return cls(key, scope, scope)


class BaseSpecBuilder(ABC):
    """
    Declares the specs and resolves the names they use. What the classes look like is the
    business of the builders stacked on top.

    Attributes:
        library: The library, prepared for the INTERLIS version (`render.prepare_library`).
        specs: The specs built so far, key is the key of the class.
        modules: The specs of the modules of the rendered library, key is the python path.
        special_types: The keys of the domain types needing a converter, per kind (text, int,
            float).
        ili_version: The INTERLIS version the subclass builds for.
        namespace_map: The namespaces of the transfer version.
        base_url: The base of the namespaces of the models.
        geometry_namespace: The namespace of the geometry elements.
        reference_names: The classes of `references` every rendered module imports.
        bin_bl_box_name: The class of `references` holding the bytes of BLACKBOX BINARY.
    """

    ili_version: ClassVar[str]
    namespace_map: ClassVar[dict[str, str]]
    base_url: ClassVar[str]
    geometry_namespace: ClassVar[str]
    reference_names: ClassVar[tuple[str, ...]]
    bin_bl_box_name: ClassVar[str]

    def __init__(self, library: Library):
        """
        Args:
            library: The library, prepared for the INTERLIS version
                (`render.prepare_library`).
        """
        self.library = library
        self.specs: dict[str, ClassSpec] = {}
        self.modules: dict[str, ModuleSpec] = {}
        self.special_types: dict[str, list[str]] = {"text": [], "int": [], "float": []}
        # spec, scope of its body, scope it is defined in
        self._pending: list[tuple[ClassSpec, Scope, Scope]] = []

    @classmethod
    def builds(cls, ili_version: str) -> bool:
        """If the subclass builds the classes of the INTERLIS version."""
        return ili_version == cls.ili_version

    @property
    def name(self) -> str:
        """The name of the library, the first part of every key."""
        return self.library.name

    @property
    def ili_namespace(self) -> str:
        """The namespace of the transfer elements (TRANSFER, HEADERSECTION, ...)."""
        return self.namespace_map["ili"]

    # where the XTF of the transfer versions differs

    @staticmethod
    @abstractmethod
    def transfer_name(name: str) -> str:
        """The XML name of a transfer element named explicitly (e.g. `MODEL` or `model`)."""

    @staticmethod
    @abstractmethod
    def element_tag(name: str) -> str | None:
        """
        The tag of an element whose field has the lower case name, None if xsdata derives it
        from the field name.
        """

    # scopes and names

    def module_scope(self, container: Module, with_interlis: bool) -> Scope:
        """
        The names a rendered module or package sees by the imports the structure lists for
        it (`python_structure`), in their order, a later import shadows an earlier one.
        """
        scope = Scope()
        for name in self.reference_names:
            scope.define(name, f"{self.name}.references.{name}")
        if with_interlis:
            scope.define("INTERLIS", f"{self.name}.INTERLIS")
        for package_name in container.imported_packages:
            scope.define(package_name, f"{self.name}.{package_name}")
        self.import_classes(scope, container.related_class_imports)
        return scope

    def import_classes(self, scope: Scope, imports: list) -> None:
        """
        Defines the names the class imports of a rendered module bring along.

        Args:
            scope: The scope of the module.
            imports: The imports as the structure collects them, (module path, class, alias).
        """
        for module_path, class_item, alias in imports:
            if class_item:
                scope.define(alias or class_item, f"{self.name}.{module_path}.{class_item}")
            elif not alias:
                # `import <library>.<module path>` binds the first name of the library
                root = self.name.split(".")[0]
                scope.define(root, root)

    def declare_module(self, key: str, **kwargs: Any) -> ModuleSpec:
        """
        Creates the spec of a module of the rendered library.

        Args:
            key: The python path of the module.
            kwargs: Further attributes of the spec.

        Returns:
            The spec.
        """
        spec = ModuleSpec(key, **kwargs)
        self.modules[key] = spec
        return spec

    def declare(self, name: str, place: Place, **kwargs: Any) -> tuple[ClassSpec, Place]:
        """
        Creates the spec of a class and defines its name where the class is defined.

        Args:
            name: The class name.
            place: Where the class is defined.
            kwargs: Further attributes of the spec.

        Returns:
            The spec and the place of its body, for the classes nested in it.
        """
        key = f"{place.key}.{name}"
        spec = ClassSpec(
            key=key, name=name, parent=place.key if place.nested else None, **kwargs
        )
        place.scope.define(name, key)
        own = Scope(parent=place.module)
        self.specs[key] = spec
        self._pending.append((spec, own, place.scope))
        return spec, Place(key, own, place.module, nested=True)

    def resolve_names(self) -> None:
        """Replaces the names of all specs by keys, now that all classes are declared."""
        for spec, own, outer in self._pending:
            spec.bases = [self.resolve(base, outer) for base in spec.bases]
            for field_spec in spec.fields:
                field_spec.annotation = self.resolve(field_spec.annotation, own)
                field_spec.choices = [
                    ChoiceSpec(
                        choice.tag, self.resolve(choice.type_name, own), choice.namespace
                    )
                    for choice in field_spec.choices
                ]
        self._pending.clear()

    def resolve(self, expression: str, scope: Scope) -> str:
        """
        Replaces the names in a type expression by the keys of the classes, python names
        (str, list, Any, ...) stay. A dotted name is resolved as far as it names a class, the
        rest stays as attribute access.

        Args:
            expression: The type expression as written in the rendered code.
            scope: The scope the expression is evaluated in.

        Returns:
            The expression with keys in braces.
        """
        source = expression.encode()
        try:
            tree = ast.parse(expression, mode="eval")
        except SyntaxError:
            logging.debug(f"type expression is no python: {expression}")
            return expression
        replacements: list[tuple[int, int, str]] = []
        for node in self.name_chains(tree):
            dotted = ast.unparse(node)
            first, *rest = dotted.split(".")
            base = scope.lookup(first)
            if base is None:
                continue
            parts = [base, *rest]
            for end in range(len(parts), 0, -1):
                key = ".".join(parts[:end])
                if key in self.specs:
                    replacement = "{" + key + "}" + "".join(f".{part}" for part in parts[end:])
                    # the offsets of ast count bytes, the source is encoded for that reason
                    replacements.append(
                        (node.col_offset, node.end_col_offset or node.col_offset, replacement)
                    )
                    break
            else:
                logging.debug(f"{dotted} names no class of the library")
        for start, end, replacement in sorted(replacements, reverse=True):
            source = source[:start] + replacement.encode() + source[end:]
        return source.decode()

    @staticmethod
    def name_chains(tree: ast.AST) -> list[ast.expr]:
        """The outermost names and dotted names (`a`, `a.b.c`) of an expression."""
        chains: list[ast.expr] = []

        def is_chain(node: ast.AST) -> bool:
            while isinstance(node, ast.Attribute):
                node = node.value
            return isinstance(node, ast.Name)

        def visit(node: ast.AST) -> None:
            if isinstance(node, (ast.Name, ast.Attribute)) and is_chain(node):
                chains.append(node)
                return
            for child in ast.iter_child_nodes(node):
                visit(child)

        visit(tree)
        return chains

    # docs and metadata

    @staticmethod
    def docstring(lines: list[str]) -> str | None:
        """
        The docstring of documentation lines, None without lines. It starts and ends with a
        line break, the rendered libraries always had it that way and the switch to the specs
        should not change them.
        """
        return "\n" + "\n".join(lines) + "\n" if lines else None

    @staticmethod
    def meta_attributes(items: list[MetaAttribute]) -> dict[str, str]:
        """The meta attributes of an element as dict, name -> value."""
        return {item.name: item.value for item in items}

    @staticmethod
    def metadata_property(**interlis: Any) -> PropertySpec:
        """
        The `metadata` property of the rendered classes. It is where the INTERLIS name
        (`oid`) lives, so a class knows which INTERLIS element it stands for.

        Args:
            interlis: The content of the `interlis` block.

        Returns:
            The property.
        """
        return PropertySpec("metadata", {"interlis": interlis}, annotation="dict")
