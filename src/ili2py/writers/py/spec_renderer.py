"""
Renders the class specs (`readers.xtf.specs`) as the source code of a python library, the
static counterpart of the runtime classes (`readers.xtf.runtime`). Both are made of the same
specs, so they read and write the same XTF.

The specs know the classes, the layout (`tree_layout`) knows the modules and the names, the
templates (`templates/`) know what a class of a spec kind looks like.
"""

import inspect
import re
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader

from ili2py.readers.xtf.specs import ClassSpec, FieldSpec, ModuleSpec, PropertySpec
from ili2py.writers.py import constraints
from ili2py.writers.py.tree_layout import ModuleNames, TreeLayout


class Code(str):
    """
    Source code, a literal writes it as it is instead of quoting it. A name like
    `INTERLIS.XmlDateTime` in the metadata of a field must stay a name, as a string it would
    be a different thing altogether.
    """


class PythonLiteral:
    """
    Writes values as python source, dicts and collections of them one item per line with a
    trailing comma as black keeps it.
    """

    INDENT = "    "

    @classmethod
    def render(cls, value: Any) -> str:
        """
        The source of a value, nested lines are indented relative to the first one.

        Args:
            value: A value made of dicts, lists, tuples, strings, numbers, bools, None and
                `Code`.

        Returns:
            The source.
        """
        if isinstance(value, Code):
            return str(value)
        if isinstance(value, str):
            return cls.string(value)
        if isinstance(value, dict):
            return cls.collection(
                "{",
                "}",
                [f"{cls.render(key)}: {cls.render(item)}" for key, item in value.items()],
            )
        if isinstance(value, (list, tuple)):
            items = [cls.render(item) for item in value]
            opening, closing = ("[", "]") if isinstance(value, list) else ("(", ")")
            if any(isinstance(item, (dict, list, tuple)) for item in value):
                return cls.collection(opening, closing, items)
            if isinstance(value, tuple) and len(items) == 1:
                return f"({items[0]},)"
            return opening + ", ".join(items) + closing
        return repr(value)

    @classmethod
    def collection(cls, opening: str, closing: str, items: list[str]) -> str:
        """
        A collection with one item per line, empty on one line.

        Args:
            opening: The opening bracket.
            closing: The closing bracket.
            items: The sources of the items, they may span several lines.

        Returns:
            The source.
        """
        if not items:
            return opening + closing
        lines = [cls.INDENT + item.replace("\n", "\n" + cls.INDENT) + "," for item in items]
        return "\n".join([opening, *lines, closing])

    @staticmethod
    def string(value: str) -> str:
        """
        A string in double quotes as black likes it, `repr` would give single ones. A string
        holding a double quote keeps what `repr` gives, it knows best how to escape it.

        Args:
            value: The string.

        Returns:
            The source.
        """
        source = repr(value)
        if source.startswith("'") and '"' not in value:
            return '"' + source[1:-1].replace("\\'", "'") + '"'
        return source

    @staticmethod
    def docstring(text: str) -> str:
        """
        A docstring of the text. The text is written as it is, the specs bring the line
        breaks the docstring needs.

        Args:
            text: The text.

        Returns:
            The source.
        """
        return f'"""{text}"""'


class SpecRenderer:
    """
    Renders the modules of a library from its specs. It does not know a thing about
    INTERLIS: the specs know the classes, the layout knows the names and the imports, the
    templates know what a class of a spec kind looks like. The renderer only brings them
    together.

    Usage:
        builder = Ili24SpecBuilder(library)
        specs = builder.build()
        SpecRenderer(builder.name, specs, builder.modules, builder.special_types).write(path)

    Attributes:
        layout: The layout of the library.
        special_types: The keys of the domain types needing a converter, per kind.
        environment: The jinja environment of the templates.
    """

    TEMPLATES = Path(__file__).parent / "templates"

    # the template of each spec kind, they share the parts of a class body
    # (`macros/class_body.jinja2`), as `RuntimeClassFactory.ACCESS` maps the access of a spec
    KIND_TEMPLATES = {
        "dataclass": "dataclass.jinja2",
        "enum": "enum.jinja2",
        "class": "class.jinja2",
    }

    # what the rendered code uses besides the library, a module imports only what its source
    # uses (`python_imports`)
    PYTHON_IMPORTS = {
        "Iterator": "collections.abc",
        "dataclass": "dataclasses",
        "field": "dataclasses",
        "Enum": "enum",
        "ABC": "abc",
        "Any": "typing",
        "Union": "typing",
        "Tuple": "typing",
        "Type": "typing",
    }

    def __init__(
        self,
        library_name: str,
        specs: list[ClassSpec],
        modules: dict[str, ModuleSpec],
        special_types: dict[str, list[str]] | None = None,
    ):
        """
        Args:
            library_name: The name of the library, the first part of every key.
            specs: The specs of the classes, in the order they are defined.
            modules: The specs of the modules.
            special_types: The keys of the domain types needing a converter, per kind (text,
                int, float).
        """
        self.layout = TreeLayout(library_name, {spec.key: spec for spec in specs}, modules)
        self.special_types = special_types or {"text": [], "int": [], "float": []}
        self.environment = Environment(  # nosec B701 - python source, no HTML
            loader=FileSystemLoader(str(self.TEMPLATES)),
            autoescape=False,
            keep_trailing_newline=True,
        )
        self.environment.filters["literal"] = PythonLiteral.render
        self.environment.filters["docstring"] = PythonLiteral.docstring

    @property
    def library_name(self) -> str:
        """The name of the library, the first part of every key."""
        return self.layout.library_name

    def write(self, output_path: str | Path) -> list[Path]:
        """
        Writes all modules of the library, replaces a library written before.

        Args:
            output_path: The folder the library folder is written to.

        Returns:
            The written files.
        """
        files = {
            self.layout.path_of(module_key): self.render_module(module)
            for module_key, module in self.layout.modules.items()
        }
        storage_name = self.library_name.split(".")[-1]
        files[Path(storage_name, "convertable_types.py")] = self.render_convertable_types()
        # this way we can use the code and also deliver it to the built package
        files[Path(storage_name, "constraints.py")] = inspect.getsource(constraints)
        written = []
        for path, content in files.items():
            target = Path(output_path, path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            written.append(target)
        return written

    # modules

    def render_module(self, module: ModuleSpec) -> str:
        """
        The source of a module with its classes and the imports they need.

        Args:
            module: The spec of the module.

        Returns:
            The source.
        """
        names = self.layout.names_in(module.key)
        classes = [
            self.render_class(spec, names) for spec in self.layout.classes_of(module.key)
        ]
        imports = self.python_imports("\n".join(classes)) + names.import_lines()
        return self.environment.get_template("module.jinja2").render(
            module=module,
            imports=imports,
            classes=classes,
            late_imports=names.late_import_lines(),
        )

    def render_convertable_types(self) -> str:
        """
        The module listing the domain types and the enumerations which need a converter, and
        the models. A reader of the library registers the converters from it, so xsdata reads
        a domain type as its python type and a value of an enumeration as its member.

        Returns:
            The source.
        """
        names = self.layout.names_in(f"{self.library_name}.convertable_types")
        names_of = {
            kind: [names.name_of(key, None) for key in keys]
            for kind, keys in self.special_types.items()
        }
        names_of["enum"] = [
            names.name_of(key, None)
            for key, spec in self.layout.specs.items()
            if spec.kind == "enum"
        ]
        model_names = [
            module_key.rsplit(".", 1)[1]
            for module_key, module in self.layout.modules.items()
            if module.package
            and module_key != self.library_name
            and module_key != f"{self.library_name}.INTERLIS"
        ]
        return self.environment.get_template("convertable_types.jinja2").render(
            imports=names.import_lines(), special_types_of=names_of, model_names=model_names
        )

    @classmethod
    def python_imports(cls, source: str) -> list[str]:
        """
        The imports of the python names the source uses. A name is found as a whole word, a
        false hit in a docstring costs an unused import only, autoflake takes it away.

        Args:
            source: The source of the classes of a module.

        Returns:
            The import statements, one per module.
        """
        used: dict[str, list[str]] = {}
        for name, module in cls.PYTHON_IMPORTS.items():
            if re.search(rf"\b{name}\b", source):
                used.setdefault(module, []).append(name)
        return [f"from {module} import {', '.join(items)}" for module, items in used.items()]

    # classes

    def render_class(self, spec: ClassSpec, names: ModuleNames) -> str:
        """
        The source of a class with the classes nested in it, the names written as the module
        sees them.

        Args:
            spec: The spec of the class.
            names: The names of the module the class is rendered in.

        Returns:
            The source.
        """
        children = [
            self.render_class(child, names) for child in self.layout.children.get(spec.key, [])
        ]
        fields = [self.field_parts(field_spec, spec, names) for field_spec in spec.fields]
        properties = [(item, self.property_value(item)) for item in spec.properties]
        empty = not (
            spec.doc
            or spec.meta is not None
            or children
            or spec.members
            or fields
            or spec.access
            or properties
        )
        return self.environment.get_template(self.KIND_TEMPLATES[spec.kind]).render(
            spec=spec,
            bases=[names.fill(base, spec.parent) for base in spec.bases],
            children=children,
            fields=fields,
            properties=properties,
            empty=empty,
        )

    @staticmethod
    def field_parts(
        field_spec: FieldSpec, spec: ClassSpec, names: ModuleNames
    ) -> tuple[FieldSpec, str, dict[str, Any]]:
        """
        A field with its annotation and metadata as the module writes them. The class body
        evaluates them, so a nested class is named by its name. The classes of a field looked
        up late are forward references, xsdata evaluates them in the namespace of the module.

        Args:
            field_spec: The spec of the field.
            spec: The spec of the class the field belongs to.
            names: The names of the module the class is rendered in.

        Returns:
            The spec, the annotation and the metadata of the field.
        """
        if field_spec.late:
            # a forward reference as xsdata writes it
            metadata = field_spec.metadata(
                lambda expression: Code(f'Type["{names.fill_late(expression)}"]')
            )
            return field_spec, names.fill_late(field_spec.annotation), metadata
        metadata = field_spec.metadata(
            lambda expression: Code(names.fill(expression, spec.key))
        )
        return field_spec, names.fill(field_spec.annotation, spec.key), metadata

    @staticmethod
    def property_value(spec: PropertySpec) -> Any:
        """
        What a property returns, the values of the fields if it names some. The runtime
        reads the fields by `getattr`, the rendered code has to write the reading out.

        Args:
            spec: The spec of the property.

        Returns:
            The value as a literal takes it.
        """
        if spec.attributes is None:
            return spec.value
        return [Code(f'("{name}", self.{name})') for name in spec.attributes]
