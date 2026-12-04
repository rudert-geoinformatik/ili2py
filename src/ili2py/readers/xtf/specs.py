"""
The specifications of the classes to read and write XTF. They hold everything a class of the
rendered library holds (fields with their XML names, docstrings, properties, enumeration
members) and reference other classes by key only, so the same spec can be built into a class
at runtime (see `readers.xtf.runtime`) and be rendered as source code (see
`writers.py.spec_renderer`).

A key is the python path of the class in the rendered library, e.g.
`oereb.GeometryCHLV95_V1.Line.Segment`. Wherever a spec names a class (annotations, choices,
bases) it writes the key in braces, `"{oereb.GeometryCHLV95_V1.Line.Segment} | None"`. The
layout decides what is written instead: a flat name at runtime, an imported or local name in
the rendered module.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


class KeyExpression:
    """
    An expression of a spec naming classes by their keys in braces, see the module docstring.
    """

    # a class referenced by its key
    PATTERN = re.compile(r"\{([^{}]+)\}")

    @classmethod
    def fill(cls, expression: str, name_of: Callable[[str], str]) -> str:
        """
        Writes the names of a layout into an expression of a spec.

        Args:
            expression: The expression with keys in braces.
            name_of: Gives the name of a key in the layout.

        Returns:
            The expression with names instead of keys.
        """
        return cls.PATTERN.sub(lambda match: name_of(match.group(1)), expression)

    @classmethod
    def keys(cls, expression: str) -> list[str]:
        """The keys an expression of a spec references."""
        return cls.PATTERN.findall(expression)


@dataclass(frozen=True)
class ChoiceSpec:
    """
    A choice of an Elements field.

    Attributes:
        tag: The element name.
        type_name: The class of the element, a key in braces or `Any`.
        namespace: The namespace of the element.
    """

    tag: str
    type_name: str
    namespace: str

    @staticmethod
    def union(choices: list["ChoiceSpec"]) -> str:
        """The annotation of a value of the choices, 'Any' without choices."""
        return " | ".join(choice.type_name for choice in choices) or "Any"


@dataclass
class FieldSpec:
    """
    A field of a class as xsdata reads and writes it.

    Attributes:
        name: The python name of the field.
        annotation: The python type of the field, classes are referenced by key.
        xml_type: The xsdata type of the field (Attribute, Element, Elements, Text,
            Wildcard).
        tag: The XML name, None if xsdata derives it from the field name.
        namespace: The XML namespace, None if xsdata derives it from the class.
        multiple: If the field holds a list of values, its default is an empty list.
        required: If the field has no default.
        choices: The choices of an Elements field.
        interlis: The interlis metadata of the field (oid, type restrictions, reference
            targets), for consumers of the classes.
        geometric: What the field holds of geometry (is_geometric, multi, point_like,
            line_like, polygon_like, arcs), the compact geometry reading relies on it.
        comment: A comment the rendered code writes above the field, e.g. the reference
            system of an axis.
        late: If the classes of the field are only looked up when xsdata reads the class.
            The extensions of a structure may live in modules importing the module of the
            field, the rendered code names them by strings and imports their modules at its
            end (`writers.py.tree_layout`). The runtime has no modules, it does not care.
    """

    name: str
    annotation: str
    xml_type: str
    tag: str | None = None
    namespace: str | None = None
    multiple: bool = False
    required: bool = False
    choices: list[ChoiceSpec] = field(default_factory=list)
    interlis: dict[str, Any] | None = None
    geometric: dict[str, bool] | None = None
    comment: str | None = None
    late: bool = False

    @classmethod
    def attribute(
        cls,
        name: str,
        tag: str | None,
        namespace: str | None = None,
        annotation: str = "str | None",
        interlis: dict[str, Any] | None = None,
    ) -> "FieldSpec":
        """An XML attribute."""
        return cls(name, annotation, "Attribute", tag, namespace, interlis=interlis)

    @classmethod
    def element(
        cls,
        name: str,
        tag: str | None,
        annotation: str,
        namespace: str,
        multiple: bool = False,
        required: bool = False,
        interlis: dict[str, Any] | None = None,
    ) -> "FieldSpec":
        """An XML element, multiple ones if the field holds a list."""
        return cls(
            name, annotation, "Element", tag, namespace, multiple, required, interlis=interlis
        )

    @classmethod
    def elements(
        cls,
        name: str,
        annotation: str,
        choices: list[ChoiceSpec],
        interlis: dict[str, Any] | None = None,
    ) -> "FieldSpec":
        """A list of XML elements of different names, the name tells the type."""
        return cls(
            name, annotation, "Elements", multiple=True, choices=choices, interlis=interlis
        )

    @classmethod
    def wildcard(cls, name: str) -> "FieldSpec":
        """Any XML elements of any namespace, kept as xsdata `AnyElement` trees."""
        return cls(name, "list[object]", "Wildcard", namespace="##any", multiple=True)

    def metadata(self, evaluate: Callable[[str], Any]) -> dict[str, Any]:
        """
        The metadata of the dataclass field.

        Args:
            evaluate: Gives the class of a type expression, for the choices.

        Returns:
            The metadata as xsdata expects it.
        """
        metadata: dict[str, Any] = {"type": self.xml_type}
        if self.tag:
            metadata["name"] = self.tag
        if self.namespace:
            metadata["namespace"] = self.namespace
        if self.choices:
            metadata["choices"] = tuple(
                {
                    "name": choice.tag,
                    "type": evaluate(choice.type_name),
                    "namespace": choice.namespace,
                }
                for choice in self.choices
            )
        if self.interlis is not None:
            metadata["interlis"] = self.interlis
        if self.geometric is not None:
            metadata["geometric"] = self.geometric
        return metadata

    def build(
        self, annotate: Callable[[str], str], evaluate: Callable[[str], Any]
    ) -> tuple[str, str, Any]:
        """
        The field as `make_dataclass` takes it.

        Args:
            annotate: Writes the names of the layout into a type expression.
            evaluate: Gives the class of a type expression, for the choices.

        Returns:
            Name, annotation and field.
        """
        metadata = self.metadata(evaluate)
        annotation = annotate(self.annotation)
        if self.required:
            return self.name, annotation, field(metadata=metadata)
        if self.multiple:
            return self.name, annotation, field(default_factory=list, metadata=metadata)
        return self.name, annotation, field(default=None, metadata=metadata)


@dataclass
class PropertySpec:
    """
    A read only property of a class. The rendered classes write the value as literal into the
    source, so it is data here.

    Attributes:
        name: The name of the property.
        value: What the property gives, a fresh copy on every call.
        doc: The docstring of the property.
        attributes: If given, the property gives the values of these fields of the object as
            `(name, value)` tuples instead of the value.
        annotation: The return type the rendered code writes.
    """

    name: str
    value: Any = None
    doc: str | None = None
    attributes: list[str] | None = None
    annotation: str = "Any"


@dataclass
class MemberSpec:
    """
    A member of an enumeration.

    Attributes:
        name: The python name of the member.
        value: The value in the XTF.
        translations: The value in the languages of the translated models.
        doc: The documentation of the value.
    """

    name: str
    value: str
    translations: dict[str, str]
    doc: str | None = None


@dataclass
class ClassSpec:
    """
    A class of the rendered library.

    Attributes:
        key: The python path of the class in the rendered library.
        name: The class name.
        kind: `dataclass`, `enum` or `class` (domain types and the BLACKBOX types).
        parent: The key of the class this one is nested in, None on module level.
        oid: The tid of the INTERLIS element the class stands for, if any.
        bases: The base classes, keys in braces or builtin names.
        meta: The attributes of the `Meta` class, None if the class has none.
        doc: The docstring, None if the class has none.
        fields: The fields of a dataclass.
        members: The members of an enumeration.
        properties: The read only properties.
        access: The geometry access the class offers (see `readers.xtf.dataclass_access`):
            `axes`, `arc`, `coord`, `segment`, `polyline`, `surface`, `multi_polyline` or
            `multi_surface`.
        class_variables: Data the access needs, e.g. the names of the axes.
    """

    key: str
    name: str
    kind: str = "dataclass"
    parent: str | None = None
    oid: str | None = None
    bases: list[str] = field(default_factory=list)
    meta: dict[str, str] | None = None
    doc: str | None = None
    fields: list[FieldSpec] = field(default_factory=list)
    members: list[MemberSpec] = field(default_factory=list)
    properties: list[PropertySpec] = field(default_factory=list)
    access: str | None = None
    class_variables: dict[str, Any] = field(default_factory=dict)

    def dependencies(self) -> list[str]:
        """
        The keys of the classes which have to exist before this one: the bases and the
        choices, both are evaluated when the class is created. Annotations are resolved later.
        """
        expressions = self.bases + [
            choice.type_name for spec in self.fields for choice in spec.choices
        ]
        return [key for expression in expressions for key in KeyExpression.keys(expression)]


@dataclass
class ModuleSpec:
    """
    A module of the rendered library and what it holds besides its classes. The runtime has
    no use for it, it keeps all classes in one module.

    Attributes:
        key: The python path of the module, e.g. `oereb.GeometryCHLV95_V1`.
        package: If the module is a package (`__init__.py`), a model is one.
        doc: The docstring, None if the module has none.
        variables: The module variables, name -> value (VERSION, ILI_VERSION, metadata).
    """

    key: str
    package: bool = False
    doc: str | None = None
    variables: dict[str, Any] = field(default_factory=dict)
