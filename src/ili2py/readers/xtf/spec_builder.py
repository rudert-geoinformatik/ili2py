"""
Builds the class specs (`specs`) of a library from the structure the generator prepares
(`writers.py.python_structure`). The specs are what the templates of `writers.py` render: the
same classes, fields, docstrings, properties and enumeration members, only the layout of
packages, modules and nested classes is left to whoever uses the specs.

The structure names types as they are written in the rendered modules: local names, names
imported from other modules (often with an alias), packages followed by a dotted path or
classes nested in the class body. Python resolves them by the scope of the module and of the
class body, so the builder does the same (`Scope`) and replaces every name by the key of the
class it stands for.

`SpecBuilder` holds what both transfer versions share, each version subclasses it and only
tells where its XTF differs (`readers.interlis_23.xtf.spec_builder`,
`readers.interlis_24.xtf.spec_builder`), as the geometry tags do it
(`interfaces.interlis.GeometryTags`).
"""

import ast
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar

from ili2py.readers.xtf.specs import ChoiceSpec, ClassSpec, FieldSpec, MemberSpec, PropertySpec
from ili2py.writers.py.python_structure import (
    Attribute,
    Choice,
    Class,
    CoordType,
    Enumeration,
    Library,
    LineType,
    MetaAttribute,
    Module,
)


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
        self.names[name] = key

    def lookup(self, name: str) -> str | None:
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
        return cls(key, scope, scope)


class SpecBuilder(ABC):
    """
    Builds the specs of all classes of a library, in the order of the rendered files.

    Usage:
        specs = Ili23SpecBuilder(library).build()

    Attributes:
        library: The library, prepared for the INTERLIS version (`render.prepare_library`).
        specs: The specs built so far, key is the key of the class.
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

    # the docstrings the templates write, `macros/properties.jinja2`
    CONSTRAINTS_DOC = (
        "Delivers the {kind} constraints applying to this object.\n\n"
        "Returns:\n"
        "    The list of constraints as dict. They can be deserialized with the\n"
        "    corresponding classes."
    )
    GEOM_VALUES_DOC = (
        "Gives back a list of tuples which contain the name of the attribute and\n"
        "the corresponding value for {kind} like geometries.\n\n"
        "Returns:\n"
        "    Tuple, first element is the attribute name, second the geometry value."
    )
    GEOM_ATTRIBUTES_DOC = (
        "Delivers a list of attributes names which contain geometric information.\n\n"
        "Returns:\n"
        "    The list of geometry attribute names. Empty list when no geometry attributes "
        "at this class."
    )
    CONSTRAINT_KINDS = ["existence", "set", "simple", "unique"]

    def __init__(self, library: Library):
        """
        Args:
            library: The library, prepared for the INTERLIS version
                (`render.prepare_library`).
        """
        self.library = library
        self.specs: dict[str, ClassSpec] = {}
        self.special_types: dict[str, list[str]] = {"text": [], "int": [], "float": []}
        # spec, scope of its body, scope it is defined in
        self._pending: list[tuple[ClassSpec, Scope, Scope]] = []

    @classmethod
    def builds(cls, ili_version: str) -> bool:
        """If the subclass builds the classes of the INTERLIS version."""
        return ili_version == cls.ili_version

    @property
    def name(self) -> str:
        return self.library.name

    @property
    def ili_namespace(self) -> str:
        return self.namespace_map["ili"]

    @property
    def bin_bl_box(self) -> str:
        """The key of the class holding the bytes of BLACKBOX BINARY, it needs a converter."""
        return f"{self.name}.references.{self.bin_bl_box_name}"

    @property
    def transfer(self) -> str:
        """The key of the class of the root element of the XTF."""
        return f"{self.name}.xtf_opening.Transfer"

    def build(self) -> list[ClassSpec]:
        """
        Builds the specs of the references, the transfer and all packages and modules, then
        replaces the names by keys.

        Returns:
            The specs.
        """
        self.references()
        self.xtf_opening()
        for package in self.library.packages:
            package_key = f"{self.name}.{package.name}"
            scope = self.module_scope(package, with_interlis=package.name != "INTERLIS")
            self.all_definitions(package, Place.module_level(package_key, scope), package.name)
            for module in package.modules:
                module_scope = self.module_scope(module, with_interlis=True)
                place = Place.module_level(f"{package_key}.{module.name}", module_scope)
                self.all_definitions(module, place, package.name)
                self.basket(module, place)
            for definition in package.type_definitions:
                if definition["kind"] in self.special_types:
                    self.special_types[definition["kind"]].append(
                        f"{package_key}.{definition['name']}"
                    )
        self.resolve_names()
        return list(self.specs.values())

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

    @abstractmethod
    def choice(self, item: Choice) -> ChoiceSpec:
        """The choice of a basket element or of a basket in the data section."""

    @abstractmethod
    def reference_classes(self, place: Place) -> None:
        """The classes of `references` holding references, OIDs and BLACKBOX BINARY."""

    @abstractmethod
    def model_fields(self) -> list[FieldSpec]:
        """The fields of a model of the header section."""

    @abstractmethod
    def header(self, header: ClassSpec, place: Place) -> None:
        """The fields of the header section after the models, with the classes they need."""

    @abstractmethod
    def basket_name(self, module: Module) -> str:
        """The XML name of the basket of a topic."""

    @abstractmethod
    def basket_attributes(self) -> list[FieldSpec]:
        """The XML attributes of a basket."""

    @abstractmethod
    def member_value(self, enumeration: Enumeration, value: str) -> str:
        """The value of an enumeration member in the XTF."""

    @abstractmethod
    def surface_boundary(
        self, class_name: str, coord_type_name: str, meta_attributes: dict, place: Place
    ) -> str:
        """
        The classes between a surface and its polylines.

        Returns:
            The name of the class the surface field holds.
        """

    @abstractmethod
    def class_meta(self, definition: Class, package_name: str) -> dict[str, str]:
        """The `Meta` of a class, structure or association."""

    @abstractmethod
    def tid_field(
        self, name: str | None, annotation: str, interlis: dict[str, Any]
    ) -> FieldSpec:
        """
        The TID of an object.

        Args:
            name: The python name, None for the default of the transfer version.
            annotation: The type of the TID.
            interlis: The interlis metadata.
        """

    @abstractmethod
    def attribute_xml(self, attribute: Attribute) -> tuple[str, str, str | None]:
        """
        How an attribute is written in the XTF.

        Returns:
            The xsdata type, the namespace and the tag (None if it is the field name).
        """

    def transfer_attributes(self, definition: Class) -> list[FieldSpec]:
        """XML attributes of the objects besides the TID, none by default."""
        return []

    def attribute_types(self, attribute: Attribute) -> list[str]:
        """The types of the values of an attribute as the rendered code names them."""
        return attribute.types

    def field_name(self, attribute: Attribute) -> str:
        """The python name of the field of an attribute."""
        return attribute.name

    # scopes and names

    def module_scope(self, container: Module, with_interlis: bool) -> Scope:
        """
        The names a rendered module or package sees by its imports, in the order of the
        imports (`macros/imports.jinja2`), a later import shadows an earlier one.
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
        for module_path, class_item, alias in imports:
            if class_item:
                scope.define(alias or class_item, f"{self.name}.{module_path}.{class_item}")
            elif not alias:
                # `import <library>.<module path>` binds the first name of the library
                root = self.name.split(".")[0]
                scope.define(root, root)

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

    # docs and metadata as the macros write them

    @staticmethod
    def member_docstring(summary: str, section: str, members: str) -> str | None:
        """
        The docstring of `macros/docs.jinja2` member_docstring, None if it is empty. It
        starts and ends with a line break as the rendered one, otherwise `inspect.cleandoc`
        would treat the section line as summary and dedent the members.
        """
        if not (summary or members):
            return None
        lines = [summary] if summary else []
        if summary and members:
            lines.append("")
        if members:
            lines.append(f"{section}:")
            lines += [f"    {line}" if line.strip() else line for line in members.split("\n")]
        return "\n" + "\n".join(lines) + "\n"

    @staticmethod
    def meta_attributes(items: list[MetaAttribute]) -> dict[str, str]:
        return {item.name: item.value for item in items}

    @staticmethod
    def metadata_property(**interlis: Any) -> PropertySpec:
        return PropertySpec("metadata", {"interlis": interlis})

    def constraints_properties(self, definition: Any, with_doc: bool = True) -> list:
        """The four constraint properties, of a class or of a domain type (a dict)."""

        def constraints(kind: str) -> Any:
            name = f"{kind}_constraints"
            if isinstance(definition, dict):
                return definition[name]
            return getattr(definition, name)

        return [
            PropertySpec(
                f"{kind}_constraints",
                constraints(kind),
                self.CONSTRAINTS_DOC.format(kind=kind) if with_doc else None,
            )
            for kind in self.CONSTRAINT_KINDS
        ]

    def geom_properties(self, definition: Class) -> list[PropertySpec]:
        properties = [
            PropertySpec(
                f"geom_{kind}_like_attribute_values",
                doc=self.GEOM_VALUES_DOC.format(kind=kind),
                attributes=[
                    attribute.name
                    for attribute in getattr(definition, f"geom_{kind}_like_attributes")
                ],
            )
            for kind in ["point", "line", "polygon"]
        ]
        properties.append(
            PropertySpec(
                "geom_attributes",
                [attribute.name for attribute in definition.geom_attributes],
                self.GEOM_ATTRIBUTES_DOC,
            )
        )
        return properties

    # references.jinja2

    def references(self) -> None:
        scope = Scope()
        place = Place.module_level(f"{self.name}.references", scope)
        self.reference_classes(place)
        self.declare("XmlBlBoxType", place, kind="class", bases=["str"])

    # xtf_opening.jinja2

    def transfer_metadata(self, name: str) -> PropertySpec:
        return self.metadata_property(
            oid=self.transfer_name(name), kind=None, meta_attributes={}, translations={}
        )

    def xtf_opening(self) -> None:
        scope = Scope()
        self.import_classes(scope, self.library.related_class_imports)
        place = Place.module_level(f"{self.name}.xtf_opening", scope)
        namespace = self.ili_namespace

        topic_choices = self.library.topic_choices
        data_section, _ = self.declare("DataSection", place, meta={"namespace": namespace})
        annotation = " | ".join(item.type_reference for item in topic_choices)
        data_section.fields = [
            FieldSpec.elements(
                "baskets", f"list[{annotation}]", [self.choice(item) for item in topic_choices]
            )
        ]
        data_section.properties = [self.transfer_metadata("datasection")]

        model, _ = self.declare("Model", place, meta={"namespace": namespace})
        model.fields = self.model_fields()
        model.properties = [self.transfer_metadata("model")]
        models, _ = self.declare("ModelsType", place)
        models.fields = [
            FieldSpec.elements(
                "choice",
                "list[Model]",
                [ChoiceSpec(self.transfer_name("model"), "Model", namespace)],
            )
        ]

        header, _ = self.declare("HeaderSection", place, meta={"namespace": namespace})
        header.fields = [
            FieldSpec.element(
                "models", self.transfer_name("models"), "ModelsType", namespace, required=True
            )
        ]
        self.header(header, place)
        header.properties = [self.transfer_metadata("headersection")]

        transfer, _ = self.declare(
            "Transfer",
            place,
            meta={"namespace": namespace, "name": self.transfer_name("transfer")},
        )
        transfer.fields = [
            FieldSpec.element(
                name, self.element_tag(name), annotation, namespace, required=True
            )
            for name, annotation in [
                ("headersection", "HeaderSection"),
                ("datasection", "DataSection"),
            ]
        ]
        transfer.properties = [self.transfer_metadata("transfer")]

    # module.jinja2, package_init.jinja2, definitions/all.jinja2

    def all_definitions(self, container: Module, place: Place, package_name: str) -> None:
        """The definitions of a package or module, in the order they depend on each other."""
        self.domain_types(container.type_definitions, place)
        self.enumerations(container.enumerations, place)
        self.coord_types(container.coord_types, place)
        self.line_types(container.line_types, place)
        self.classes(container.classes, place, package_name)

    def basket(self, module: Module, place: Place) -> None:
        """The basket class of a topic (`<Topic>TOPIC`), only if elements are allowed in it."""
        if not (module.basket and module.basket.choices):
            return
        items = module.basket.choices
        basket, _ = self.declare(
            f"{module.name}TOPIC", place, meta={"name": self.basket_name(module)}
        )
        annotation = ", ".join(item.type_reference for item in items)
        basket.fields = [
            FieldSpec.elements(
                "elements",
                f"list[Union[{annotation}]]",
                [self.choice(item) for item in items],
            ),
            *self.basket_attributes(),
        ]
        # the topic is known by its INTERLIS name, as a class is
        basket.properties = [
            self.metadata_property(
                oid=module.identifier,
                kind="SubModel",
                meta_attributes=self.meta_attributes(module.meta_attributes),
                translations=module.translations,
            )
        ]

    # definitions/domain_types.jinja2

    def domain_types(self, definitions: list[dict], place: Place) -> None:
        for definition in definitions:
            spec, _ = self.declare(
                definition["name"],
                place,
                kind="class",
                oid=definition["oid"],
                bases=[definition["reference"]] if definition["reference"] else [],
            )
            spec.properties = [
                self.metadata_property(
                    oid=definition["oid"],
                    meta_attributes={},
                    type_restrictions=definition["restrictions"],
                    translations=definition["translations"],
                ),
                *self.constraints_properties(definition, with_doc=False),
            ]

    # definitions/enumerations.jinja2

    def enumerations(self, definitions: list[Enumeration], place: Place) -> None:
        for enumeration in definitions:
            members = "\n".join(
                f"{self.member_name(value)}: {' '.join(doc)}"
                for value, doc in enumeration.value_docs.items()
            ).strip()
            spec, _ = self.declare(
                enumeration.name,
                place,
                kind="enum",
                oid=enumeration.identifier,
                bases=["str", "Enum"],
                doc=self.member_docstring("\n".join(enumeration.doc), "Attributes", members),
            )
            spec.members = [
                MemberSpec(
                    self.member_name(value),
                    self.member_value(enumeration, value),
                    enumeration.value_translations.get(value, {}),
                    " ".join(enumeration.value_docs[value])
                    if value in enumeration.value_docs
                    else None,
                )
                for value in enumeration.values
            ]
            spec.properties = [
                PropertySpec(
                    "metadata",
                    {
                        "ili2py": {},
                        "interlis": {
                            "oid": enumeration.identifier,
                            "kind": "Enumeration",
                            "meta_attributes": self.meta_attributes(
                                enumeration.meta_attributes
                            ),
                            "translations": enumeration.translations,
                        },
                    },
                )
            ]

    @staticmethod
    def member_name(value: str) -> str:
        return value.upper().replace(".", "_")

    # definitions/coord_types.jinja2

    def coord_types(self, definitions: list[CoordType], place: Place) -> None:
        namespace = self.geometry_namespace
        no_metadata: dict[str, Any] = {
            "meta_attributes": {},
            "type_restrictions": {},
            "translations": {},
        }
        for coord_type in definitions:
            name = coord_type.name
            axes, _ = self.declare(f"{name}Type", place, access="axes")
            for attribute in coord_type.attributes:
                interlis: dict[str, Any] = {
                    "meta_attributes": self.meta_attributes(attribute.meta_attributes),
                    "translations": attribute.translations,
                }
                if attribute.type_restrictions:
                    interlis["type_restrictions"] = attribute.type_restrictions
                axes.fields.append(
                    FieldSpec.element(
                        attribute.name.lower(),
                        self.element_tag(attribute.name.lower()),
                        f"{' | '.join(attribute.types)} | None",
                        namespace,
                        interlis=interlis,
                    )
                )
            axes.class_variables = {
                "axes": tuple(field_spec.name for field_spec in axes.fields),
                "coord_type": coord_type.identifier,
            }

            coord, _ = self.declare(
                name,
                place,
                oid=coord_type.identifier,
                meta={"namespace": namespace},
                access="coord",
            )
            coord.fields = [
                FieldSpec.element(
                    "coord",
                    self.element_tag("coord"),
                    f"{name}Type | None",
                    namespace,
                    interlis={"translations": {}},
                )
            ]
            coord.properties = [
                self.metadata_property(
                    oid=coord_type.identifier,
                    kind="CoordType",
                    meta_attributes=self.meta_attributes(coord_type.meta_attributes),
                    translations=coord_type.translations,
                )
            ]

            arc_type, _ = self.declare(
                f"{name}ARCType",
                place,
                bases=[f"{name}Type"],
                meta={"namespace": namespace},
                access="arc",
            )
            arc_type.fields = [
                FieldSpec.element(
                    arc_point,
                    self.element_tag(arc_point),
                    "float | None",
                    namespace,
                    interlis=dict(no_metadata),
                )
                for arc_point in ["a1", "a2", "r"]
            ]
            arc, _ = self.declare(f"{name}ARC", place, meta={"namespace": namespace})
            arc.fields = [
                FieldSpec.element(
                    "arc",
                    self.element_tag("arc"),
                    f"{name}ARCType | None",
                    namespace,
                    interlis=dict(no_metadata),
                )
            ]

    # definitions/line_types.jinja2 and definitions/line_types/*.jinja2

    def line_types(self, definitions: list[LineType], place: Place) -> None:
        for line_type in definitions:
            spec = self.line_type(line_type, place)
            if spec is None:
                continue
            spec.oid = line_type.identifier
            spec.properties.append(
                self.metadata_property(
                    oid=line_type.identifier,
                    kind="LineType",
                    meta_attributes=self.meta_attributes(line_type.meta_attributes),
                    max_overlap=line_type.max_overlap,
                    straights=line_type.straights,
                    arcs=line_type.arcs,
                    translations=line_type.translations,
                )
            )

    def line_type(self, line_type: LineType, place: Place) -> ClassSpec | None:
        """
        The class of a line type, None for a kind which is not rendered.

        Args:
            line_type: The line type.
            place: Where the class is defined.

        Returns:
            The spec of the class.
        """
        attribute = line_type.attribute
        assert attribute is not None
        arguments = (
            line_type.name,
            attribute.types[0],
            self.meta_attributes(attribute.meta_attributes),
            place,
        )
        line_form = attribute.name.upper()
        if line_form in ["POLYLINE", "DIRECTEDPOLYLINE"]:
            return self.polyline(*arguments)
        if line_form in ["SURFACE", "AREA"]:
            return self.surface(*arguments)
        return None

    def segment(self, coord_type_name: str, place: Place) -> ClassSpec:
        namespace = self.geometry_namespace
        if coord_type_name == "Any":
            coord_type, arc_type, vertex_types = "Any", "Any", "Any"
        else:
            coord_type, arc_type = f"{coord_type_name}Type", f"{coord_type_name}ARCType"
            vertex_types = f"{coord_type} | {arc_type}"
        choices = [
            ChoiceSpec(self.transfer_name("coord"), coord_type, namespace),
            ChoiceSpec(self.transfer_name("arc"), arc_type, namespace),
        ]
        spec, _ = self.declare(
            "Segment", place, meta={"namespace": namespace}, access="segment"
        )
        spec.fields = [
            FieldSpec.elements(
                "vertices",
                f"list[{vertex_types}]",
                choices,
                interlis={"meta_attributes": {}, "translations": {}},
            )
        ]
        return spec

    def polyline(
        self, class_name: str, coord_type_name: str, meta_attributes: dict, place: Place
    ) -> ClassSpec:
        namespace = self.geometry_namespace
        spec, body = self.declare(
            class_name, place, meta={"namespace": namespace}, access="polyline"
        )
        self.segment(coord_type_name, body)
        spec.fields = [
            FieldSpec.element(
                "polyline",
                self.element_tag("polyline"),
                "Segment | None",
                namespace,
                interlis={"meta_attributes": meta_attributes, "translations": {}},
            )
        ]
        return spec

    def surface(
        self, class_name: str, coord_type_name: str, meta_attributes: dict, place: Place
    ) -> ClassSpec:
        namespace = self.geometry_namespace
        spec, body = self.declare(
            class_name, place, meta={"namespace": namespace}, access="surface"
        )
        boundary_class_name = self.surface_boundary(
            class_name, coord_type_name, meta_attributes, body
        )
        spec.fields = [
            FieldSpec.element(
                "surface",
                self.element_tag("surface"),
                f"{boundary_class_name} | None",
                namespace,
                interlis={"meta_attributes": meta_attributes, "translations": {}},
            )
        ]
        return spec

    # definitions/classes.jinja2

    def classes(self, definitions: list[Class], place: Place, package_name: str) -> None:
        for class_definition in definitions:
            self.class_spec(class_definition, place, package_name)

    def class_spec(self, definition: Class, place: Place, package_name: str) -> ClassSpec:
        if definition.super_class:
            bases = [definition.super_class]
        elif definition.abstract:
            bases = ["ABC"]
        else:
            bases = []
        members = "\n".join(
            f"{attribute.name}: {' '.join(attribute.doc)}"
            for attribute in definition.attributes
            if attribute.doc
        ).strip()
        spec, body = self.declare(
            definition.name,
            place,
            oid=definition.identifier,
            bases=bases,
            meta=self.class_meta(definition, package_name),
            doc=self.member_docstring(" ".join(definition.doc), "Attributes", members),
        )
        for attribute in definition.attributes:
            if attribute.enumeration:
                self.enumerations([attribute.enumeration], body)
            if attribute.line_type:
                self.line_types([attribute.line_type], body)
            if attribute.type_related_type_class:
                self.classes([attribute.type_related_type_class], body, package_name)
        spec.fields = self.object_fields(definition) + [
            self.attribute_field(attribute) for attribute in definition.attributes
        ]
        spec.properties = [
            self.metadata_property(
                oid=definition.identifier,
                kind=str(definition.kind),
                meta_attributes=self.meta_attributes(definition.meta_attributes),
                translations=definition.translations,
            ),
            *self.constraints_properties(definition),
            *self.geom_properties(definition),
        ]
        return spec

    def object_fields(self, definition: Class) -> list[FieldSpec]:
        """The TID and the further XML attributes of the objects of a class."""
        fields = []
        if definition.oid:
            fields.append(
                self.tid_field(
                    definition.oid.name,
                    f"{' | '.join(definition.oid.types)} | None",
                    {
                        "meta_attributes": {},
                        "type_restrictions": definition.oid.type_restrictions,
                        "translations": definition.oid.translations,
                    },
                )
            )
        elif definition.kind == "Class":
            fields.append(
                self.tid_field(
                    None,
                    "str | None",
                    {"meta_attributes": {}, "type_restrictions": None, "translations": {}},
                )
            )
        return fields + self.transfer_attributes(definition)

    def attribute_field(self, attribute: Attribute) -> FieldSpec:
        types = " | ".join(self.attribute_types(attribute))
        xml_type, namespace, tag = self.attribute_xml(attribute)
        interlis: dict[str, Any] = {
            "oid": attribute.identifier,
            "meta_attributes": self.meta_attributes(attribute.meta_attributes),
            "type_restrictions": attribute.type_restrictions,
            "translations": attribute.translations,
        }
        if attribute.reference_targets:
            interlis["reference_targets"] = attribute.reference_targets
        return FieldSpec(
            self.field_name(attribute),
            f"list[{types}]" if attribute.is_list_type else f"{types} | None",
            xml_type,
            tag,
            namespace,
            multiple=attribute.is_list_type,
            interlis=interlis,
            geometric={
                "is_geometric": attribute.geometric,
                "multi": attribute.geometric_multi,
                "point_like": attribute.geometric_is_point_like,
                "line_like": attribute.geometric_is_line_like,
                "polygon_like": attribute.geometric_is_polygon_like,
            },
        )
