"""
IlisMeta16, TOPIC ModelData, the section

    /** MetaElements in general
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass

from ili2py.ilismeta16_core.encoding import (
    ClassKind,
    Collection,
    CoreObject,
    IdentifiedObject,
    Reference,
    attribute,
    embedded_role,
    structure,
)


@dataclass(kw_only=True)
class DocText(CoreObject, kind=ClassKind.STRUCTURE):
    """
    A documentation of a meta element.

    Attributes:
        Name: The name of the documentation.
        Text: The documentation itself.
    """

    Name: str | None = attribute()
    Text: str = attribute(mandatory=True)


@dataclass(kw_only=True)
class MetaElement(IdentifiedObject, kind=ClassKind.CLASS, abstract=True):
    """
    Everything defined in a model. OID: <Parent-OID>.Name

    Attributes:
        Name: The name as defined in the model.
        Documentation: The documentation comments.
        ElementInPackage: The package (model or topic) the element is defined in, role of
            PackageElements. A model has none.
    """

    Name: str = attribute(mandatory=True)
    Documentation: list[DocText] = structure(collection=Collection.LIST)
    ElementInPackage: Reference | None = embedded_role(
        association="PackageElements", target="Package"
    )
