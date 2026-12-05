"""
IlisMeta16, TOPIC ModelData, the section

    /** Models
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass
from enum import StrEnum

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    CoreObject,
    ElementRef,
    Strongness,
    attribute,
    role,
    structure,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.meta_elements import (
    ExtendableME,
    MetaElement,
)


@dataclass(kw_only=True)
class Package(MetaElement, kind=ClassKind.CLASS, abstract=True):
    """A model or a topic, it holds the meta elements (PackageElements)."""


@dataclass(kw_only=True)
class Ili1Format(CoreObject, kind=ClassKind.STRUCTURE):
    """
    The FORMAT of the INTERLIS 1 transfer of a model.

    Attributes:
        isFree: If the format is FREE.
        LineSize: The line size, defined when not free.
        tidSize: The size of the tid, defined when not free.
        blankCode: The code of a blank.
        undefinedCode: The code of an undefined value.
        continueCode: The code of a continued line.
        Font: The font.
        tidKind: The kind of the tid.
        tidExplanation: The explanation, defined when tidKind is TID_EXPLANATION.
    """

    class TidKindEnum(StrEnum):
        TID_I16 = "TID_I16"
        TID_I32 = "TID_I32"
        TID_ANY = "TID_ANY"
        TID_EXPLANATION = "TID_EXPLANATION"

    isFree: bool = attribute(mandatory=True)
    LineSize: int | None = attribute()
    tidSize: int | None = attribute()
    blankCode: int = attribute(mandatory=True)
    undefinedCode: int = attribute(mandatory=True)
    continueCode: int = attribute(mandatory=True)
    Font: str = attribute(mandatory=True)
    tidKind: TidKindEnum = attribute(mandatory=True)
    tidExplanation: str | None = attribute()


@dataclass(kw_only=True)
class Model(Package, kind=ClassKind.CLASS):
    """
    A model. MetaElement.Name := ModelName as defined in the INTERLIS-Model

    Attributes:
        iliVersion: The INTERLIS version of the model.
        Contracted: If the model is CONTRACTED.
        Kind: The kind of the model.
        Language: The language of the model.
        At: The URL of the issuer.
        Version: The version of the model.
        NoIncrementalTransfer: If the model forbids incremental transfers (2.4).
        CharSetIANAName: The character set (2.4).
        xmlns: The XML namespace (2.4).
        ili1Transfername: The INTERLIS 1 transfer name.
        ili1Format: The INTERLIS 1 format.
    """

    class KindEnum(StrEnum):
        NormalM = "NormalM"
        TypeM = "TypeM"
        RefSystemM = "RefSystemM"
        SymbologyM = "SymbologyM"

    iliVersion: str = attribute(mandatory=True)
    Contracted: bool | None = attribute()
    Kind: KindEnum = attribute(mandatory=True)
    Language: str | None = attribute()
    At: str | None = attribute()
    Version: str | None = attribute()
    NoIncrementalTransfer: bool | None = attribute()
    CharSetIANAName: str | None = attribute()
    xmlns: str | None = attribute()
    ili1Transfername: str | None = attribute()
    ili1Format: Ili1Format | None = structure()


@dataclass(kw_only=True)
class SubModel(Package, kind=ClassKind.CLASS):
    """A topic. MetaElement.Name := TopicName as defined in the INTERLIS-Model"""


@dataclass(kw_only=True)
class PackageElements(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The meta elements of a package (model or topic). A model is in no package.

    Attributes:
        ElementInPackage: The package.
        Element: The meta element.
    """

    ElementInPackage: ElementRef = role(target="Package", strongness=Strongness.COMPOSITION)
    Element: ElementRef = role(target="MetaElement")


@dataclass(kw_only=True)
class Import(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    A package imports another one (IMPORTS of a model, DEPENDS ON is a Dependency).

    Attributes:
        ImportingP: The importing package.
        ImportedP: The imported package.
    """

    ImportingP: ElementRef = role(target="Package")
    ImportedP: ElementRef = role(target="Package", external=True)


@dataclass(kw_only=True)
class Type(ExtendableME, kind=ClassKind.CLASS, abstract=True):
    """A type: a class, a structure, a domain or the type of an attribute."""


@dataclass(kw_only=True)
class Expression(CoreObject, kind=ClassKind.STRUCTURE, abstract=True):
    """An expression, the section Expressions, factors holds its extensions."""


@dataclass(kw_only=True)
class Multiplicity(CoreObject, kind=ClassKind.STRUCTURE):
    """
    The cardinality of a role, a BAG / LIST or an association.

    Attributes:
        Min: The minimum.
        Max: The maximum, None if unbounded (`*`).
    """

    Min: int = attribute(mandatory=True)
    Max: int | None = attribute()


@dataclass(kw_only=True)
class Constraint(MetaElement, kind=ClassKind.CLASS, abstract=True):
    """A constraint of a class or of a domain (2.4: constraints are meta elements)."""


@dataclass(kw_only=True)
class DomainType(Type, kind=ClassKind.CLASS, abstract=True):
    """
    The type of a value. MetaElement.Name := DomainName if defined explicitly as a domain,
    "Type" if defined within an attribute definition

    Attributes:
        Mandatory: If the type is MANDATORY, ili2c does not write it when false.
    """

    Mandatory: bool = attribute(mandatory=True, default=False)


@dataclass(kw_only=True)
class DomainConstraint(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The constraints of a domain (2.4).

    Attributes:
        ToDomain: The domain.
        Constraint: The constraint.
    """

    ToDomain: ElementRef = role(target="DomainType", strongness=Strongness.COMPOSITION)
    Constraint: ElementRef = role(target="Constraint")
