"""
The specifications of the classes to read and write XTF. They hold everything a field needs
for the XML (tag, namespace, xsdata type, choices) and reference other classes by name only,
so the same spec can be built into a dataclass at runtime (see `readers.xtf.runtime`) and,
later on, be rendered as source code.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ChoiceSpec:
    """
    A choice of an Elements field.

    Attributes:
        tag: The element name.
        type_name: The name of the class of the element, resolved when the field is built.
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
        annotation: The python type of the field, classes are referenced by name.
        xml_type: The xsdata type of the field (Attribute, Element, Elements, Text).
        tag: The XML name, None if xsdata derives it from the field name.
        namespace: The XML namespace, None if xsdata derives it from the class.
        multiple: If the field holds a list of values, its default is an empty list.
        required: If the field has no default.
        choices: The choices of an Elements field.
        interlis: The interlis metadata of the field (oid, type restrictions, reference
            targets), for consumers of the classes.
        geometric: What the field holds of geometry (is_geometric, multi, point_like,
            line_like, polygon_like), the compact geometry reading relies on it.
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

    @classmethod
    def attribute(
        cls,
        name: str,
        tag: str | None,
        namespace: str | None = None,
        annotation: str = "str | None",
    ) -> "FieldSpec":
        """An XML attribute."""
        return cls(name, annotation, "Attribute", tag, namespace)

    @classmethod
    def element(
        cls,
        name: str,
        tag: str | None,
        annotation: str,
        namespace: str,
        multiple: bool = False,
        required: bool = False,
    ) -> "FieldSpec":
        """An XML element, multiple ones if the field holds a list."""
        return cls(name, annotation, "Element", tag, namespace, multiple, required)

    @classmethod
    def elements(cls, name: str, annotation: str, choices: list[ChoiceSpec]) -> "FieldSpec":
        """A list of XML elements of different names, the name tells the type."""
        return cls(name, annotation, "Elements", multiple=True, choices=choices)

    def metadata(self, resolve: Callable[[str], Any]) -> dict[str, Any]:
        """
        The metadata of the dataclass field.

        Args:
            resolve: Gives the class of a type name, for the choices.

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
                    "type": resolve(choice.type_name),
                    "namespace": choice.namespace,
                }
                for choice in self.choices
            )
        if self.interlis is not None:
            metadata["interlis"] = self.interlis
        if self.geometric is not None:
            metadata["geometric"] = self.geometric
        return metadata

    def build(self, resolve: Callable[[str], Any]) -> tuple[str, str, Any]:
        """
        The field as `make_dataclass` takes it.

        Args:
            resolve: Gives the class of a type name, for the choices.

        Returns:
            Name, annotation and field.
        """
        metadata = self.metadata(resolve)
        if self.required:
            return self.name, self.annotation, field(metadata=metadata)
        if self.multiple:
            return self.name, self.annotation, field(default_factory=list, metadata=metadata)
        return self.name, self.annotation, field(default=None, metadata=metadata)
