"""
IlisMeta16, TOPIC ModelData, the section

    /** Models
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass
from enum import StrEnum

from ili2py.ilismeta16_core.encoding import (
    ClassKind,
    CoreObject,
    Reference,
    attribute,
    role,
    structure,
)
from ili2py.ilismeta16_core.model_data.meta_elements import MetaElement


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
class Import(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    A package imports another one (IMPORTS of a model, DEPENDS ON is a Dependency).

    Attributes:
        ImportingP: The importing package.
        ImportedP: The imported package.
    """

    ImportingP: Reference = role(target="Package")
    ImportedP: Reference = role(target="Package", external=True)
