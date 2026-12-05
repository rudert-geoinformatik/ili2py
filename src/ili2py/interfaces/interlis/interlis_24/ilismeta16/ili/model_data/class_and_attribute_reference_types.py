"""
IlisMeta16, TOPIC ModelData, the section

    /** Class and attribute reference types
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    CoreObject,
    ElementRef,
    attribute,
    role,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import DomainType
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.references_and_associations import (  # noqa: E501
    ClassRelatedType,
)


@dataclass(kw_only=True)
class ClassRefType(ClassRelatedType, kind=ClassKind.CLASS):
    """CLASS, a reference to a class."""


@dataclass(kw_only=True)
class ObjectType(ClassRelatedType, kind=ClassKind.CLASS):
    """
    OBJECT OF or OBJECTS OF, the type of an argument.

    Attributes:
        Multiple: If it is OBJECTS OF.
    """

    Multiple: bool = attribute(mandatory=True)


@dataclass(kw_only=True)
class AttributeRefType(DomainType, kind=ClassKind.CLASS):
    """ATTRIBUTE, a reference to an attribute (ARefOf, ARefRestriction)."""


@dataclass(kw_only=True)
class ARefOf(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The class, attribute or argument the attributes of an attribute reference type are of.

    Attributes:
        ForARef: The attribute reference type.
        Of: The class, attribute or argument.
    """

    ForARef: ElementRef = role(target="AttributeRefType")
    Of: ElementRef = role(
        target=("Class", "AttrOrParam", "Argument"), external=True, cardinality=(0, 1)
    )


@dataclass(kw_only=True)
class ARefRestriction(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    A type the attributes of an attribute reference type are restricted to.

    Attributes:
        ARef: The attribute reference type.
        Type: The type allowed.
    """

    ARef: ElementRef = role(target="AttributeRefType")
    Type: ElementRef = role(target="Type", external=True)
