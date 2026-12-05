"""
IlisMeta16, TOPIC ModelData, the section

    /** MetaElements in general
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    Collection,
    CoreObject,
    ElementRef,
    IdentifiedObject,
    Strongness,
    attribute,
    role,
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
    """

    Name: str = attribute(mandatory=True)
    Documentation: list[DocText] = structure(collection=Collection.LIST)


@dataclass(kw_only=True)
class MetaAttribute(IdentifiedObject, kind=ClassKind.CLASS):
    """
    A meta attribute of a meta element (`!!@Name=Value` in the model). OID:
    <Parent-OID>.METAOBJECT.Name

    Attributes:
        Name: The name of the meta attribute.
        Value: The value as written in the model.
    """

    Name: str = attribute(mandatory=True)
    Value: str = attribute(mandatory=True)


@dataclass(kw_only=True)
class MetaAttributes(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The meta attributes of a meta element.

    Attributes:
        MetaElement: The meta element.
        MetaAttribute: The meta attribute.
    """

    MetaElement: ElementRef = role(
        target="MetaElement", strongness=Strongness.COMPOSITION, external=True
    )
    MetaAttribute: ElementRef = role(target="MetaAttribute")


@dataclass(kw_only=True)
class ExtendableME(MetaElement, kind=ClassKind.CLASS, abstract=True):
    """
    A meta element which can be extended. ili2c does not write the MANDATORY values when
    they are false, they default to it.

    Attributes:
        Abstract: If it is ABSTRACT.
        Generic: If it is GENERIC (2.4).
        Final: If it is FINAL.
    """

    Abstract: bool = attribute(mandatory=True, default=False)
    Generic: bool = attribute(mandatory=True, default=False)
    Final: bool = attribute(mandatory=True, default=False)


@dataclass(kw_only=True)
class Inheritance(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    An extendable meta element extends another one (EXTENDS).

    Attributes:
        Sub: The extension.
        Super: The element extended.
    """

    Sub: ElementRef = role(target="ExtendableME")
    Super: ElementRef = role(target="ExtendableME", external=True, cardinality=(0, 1))
