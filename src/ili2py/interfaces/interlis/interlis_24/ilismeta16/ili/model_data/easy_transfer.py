"""
IlisMeta16, TOPIC ModelData, the section

    /** Information for easy transfer
     */

in the order of `IlisMeta16.ili`. ili2c precomputes them, the core keeps them as read.
"""

from dataclasses import dataclass

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    CoreObject,
    ElementRef,
    role,
)


@dataclass(kw_only=True)
class TransferElement(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    An element of the transfer of a class, inherited ones included, ORDERED as in the
    transfer (refman 2.4, 4.3.7).

    Attributes:
        TransferClass: The class.
        TransferElement: The attribute, explicit association access or role.
    """

    TransferClass: ElementRef = role(target="Class")
    TransferElement: ElementRef = role(
        target=("AttrOrParam", "ExplicitAssocAccess", "Role"), external=True, ordered=True
    )


@dataclass(kw_only=True)
class Ili1TransferElement(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    An element of the INTERLIS 1 transfer of a class, ORDERED.

    Attributes:
        Ili1TransferClass: The class.
        Ili1RefAttr: The attribute or role.
    """

    Ili1TransferClass: ElementRef = role(target="Class")
    Ili1RefAttr: ElementRef = role(target=("AttrOrParam", "Role"), ordered=True)
