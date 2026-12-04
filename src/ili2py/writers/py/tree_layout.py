"""
The layout of the rendered library: packages per model, modules per topic, helper classes
nested in the class body. The specs (`readers.xtf.specs`) reference classes by key only, the
layout tells where a key lives and by which name a module sees it, and collects the imports
this needs.

The names are the ones the generator always used (`python_structure.py`):

- a class of the same module by its path in the module, `Line.Segment`
- a class nested in the class body the expression is evaluated in by its name, `Segment`
- a class of a model (package) by the package, `INTERLIS.XmlDateTime` with
  `from <library> import INTERLIS`
- a class of a topic (module) by an alias of its module path, `Model_Topic_Class` with
  `from <library>.Model.Topic import Class as Model_Topic_Class`
- a class of the modules of the library itself (`references`, `xtf_opening`) by its name

A field whose classes are looked up late (`FieldSpec.late`) names them in a string instead, a
class of another module by an alias of its module, `AdministrativeUnits_V1_CountryNames.
CountryName` with `import <library>.AdministrativeUnits_V1.CountryNames as
AdministrativeUnits_V1_CountryNames` at the end of the module. The extension of a structure
can live in a module importing the module of the structure, an import on top would run in
circles.
"""

from dataclasses import dataclass, field
from pathlib import Path

from ili2py.readers.xtf.specs import ClassSpec, KeyExpression, ModuleSpec


class TreeLayout:
    """
    Places the specs in the module tree of the rendered library. The keys are python paths
    already, so the layout reads the place of a class from its key and the one of its outer
    class, nothing has to be looked up in the models.

    Attributes:
        library_name: The name of the library, the first part of every key.
        specs: The specs of the classes, key is the key of the class.
        modules: The specs of the modules, key is the python path.
        children: The specs nested in a class, key is the key of the class.
    """

    def __init__(
        self, library_name: str, specs: dict[str, ClassSpec], modules: dict[str, ModuleSpec]
    ):
        """
        Args:
            library_name: The name of the library, the first part of every key.
            specs: The specs of the classes, in the order they are defined.
            modules: The specs of the modules.
        """
        self.library_name = library_name
        self.specs = specs
        self.modules = modules
        self.children: dict[str | None, list[ClassSpec]] = {}
        for spec in specs.values():
            self.children.setdefault(spec.parent, []).append(spec)

    def module_of(self, key: str) -> str:
        """
        The python path of the module a class is defined in. A nested class lives in the
        module of its outermost class.

        Args:
            key: The key of the class.

        Returns:
            The python path of the module.
        """
        spec = self.specs[key]
        while spec.parent is not None:
            spec = self.specs[spec.parent]
        return spec.key.rsplit(".", 1)[0]

    def classes_of(self, module_key: str) -> list[ClassSpec]:
        """
        The classes defined on module level of a module, in the order of the specs. The
        nested ones come with the class they are nested in.

        Args:
            module_key: The python path of the module.

        Returns:
            The specs.
        """
        return [
            spec
            for spec in self.children.get(None, [])
            if spec.key.rsplit(".", 1)[0] == module_key
        ]

    def path_of(self, module_key: str) -> Path:
        """
        The file of a module, relative to the folder the library is written to. A package
        is a folder with its `__init__.py`.

        Args:
            module_key: The python path of the module.

        Returns:
            The path of the file.
        """
        storage_name = self.library_name.split(".")[-1]
        parts = module_key.split(".")[self.library_name.count(".") + 1 :]
        if self.modules[module_key].package:
            return Path(storage_name, *parts, "__init__.py")
        return Path(storage_name, *parts[:-1], f"{parts[-1]}.py")

    def alias_of(self, module_key: str) -> str:
        """
        The alias of a module, its path in the library with underscores, e.g.
        `AdministrativeUnits_V1_CountryNames`. The aliases of its classes start with it.

        Args:
            module_key: The python path of the module.

        Returns:
            The alias.
        """
        return module_key[len(self.library_name) + 1 :].replace(".", "_")

    def names_in(self, module_key: str) -> "ModuleNames":
        """The names of the classes as a module sees them, see `ModuleNames`."""
        return ModuleNames(self, module_key)


@dataclass
class ModuleNames:
    """
    The names the classes have in a module, the imports they need are collected on the way.

    Attributes:
        layout: The layout of the library.
        module_key: The python path of the module.
        imports: The imports, (module, name, alias), in the order they were needed.
        late_imports: The modules imported at the end of the module, (module, alias).
    """

    layout: TreeLayout
    module_key: str
    imports: list[tuple[str, str, str | None]] = field(default_factory=list)
    late_imports: list[tuple[str, str]] = field(default_factory=list)

    def fill(self, expression: str, body: str | None) -> str:
        """
        Writes the names into an expression of a spec.

        Args:
            expression: The expression with keys in braces.
            body: The key of the class whose body evaluates the expression, None on module
                level.

        Returns:
            The expression as the module writes it.
        """
        return KeyExpression.fill(expression, lambda key: self.name_of(key, body))

    def name_of(self, key: str, body: str | None) -> str:
        """
        The name of a class in this module, see the module docstring for the rules.

        Args:
            key: The key of the class.
            body: The key of the class whose body evaluates the name, None on module level.

        Returns:
            The name.
        """
        spec = self.layout.specs[key]
        if body is not None and spec.parent == body:
            return spec.name
        module_key = self.layout.module_of(key)
        path = key[len(module_key) + 1 :]
        if module_key == self.module_key:
            return path
        top, _, rest = path.partition(".")
        library_name = self.layout.library_name
        if self.layout.modules[module_key].package and module_key != library_name:
            package_name = module_key.rsplit(".", 1)[1]
            self.require(library_name, package_name, None)
            return f"{package_name}.{path}"
        if module_key.count(".") == library_name.count(".") + 1:
            # the modules of the library itself
            self.require(module_key, top, None)
            return path
        alias = f"{self.layout.alias_of(module_key)}_{top}"
        self.require(module_key, top, alias)
        return f"{alias}.{rest}" if rest else alias

    def fill_late(self, expression: str) -> str:
        """
        Writes the names into an expression of a spec which is looked up late, see the module
        docstring. Python evaluates it in the namespace of the module, not in a class body.

        Args:
            expression: The expression with keys in braces.

        Returns:
            The expression as the module writes it into a string.
        """
        return KeyExpression.fill(expression, self.late_name_of)

    def late_name_of(self, key: str) -> str:
        """
        The name of a class in this module for a late lookup: its path in this module or in
        the module imported at the end.

        Args:
            key: The key of the class.

        Returns:
            The name.
        """
        module_key = self.layout.module_of(key)
        path = key[len(module_key) + 1 :]
        if module_key == self.module_key:
            return path
        alias = self.layout.alias_of(module_key)
        if (module_key, alias) not in self.late_imports:
            self.late_imports.append((module_key, alias))
        return f"{alias}.{path}"

    def require(self, module: str, name: str, alias: str | None) -> None:
        """
        Remembers an import, each one once.

        Args:
            module: The python path of the module imported from.
            name: The imported name.
            alias: The alias of the name, None if it is imported by its name.
        """
        if (module, name, alias) not in self.imports:
            self.imports.append((module, name, alias))

    def import_lines(self) -> list[str]:
        """The import statements of the collected imports."""
        return [
            f"from {module} import {name}" + (f" as {alias}" if alias else "")
            for module, name, alias in self.imports
        ]

    def late_import_lines(self) -> list[str]:
        """
        The import statements of the modules imported at the end. A module which is still
        being imported is taken as it is, so a circle does not break.
        """
        return [
            f"import {module} as {alias}  # noqa: E402" for module, alias in self.late_imports
        ]
