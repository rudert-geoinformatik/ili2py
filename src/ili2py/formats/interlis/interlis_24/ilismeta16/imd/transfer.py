"""
An IMD as ili2py holds it: the header, the baskets with their core objects and the metamodel
version it is written in. What the reader gives (`reader.ImdReader`) and the writer takes
(`writer.ImdWriter`).

Usage:
    imd = ImdReader().read("Model.imd")
    models = [element for element in imd.objects() if isinstance(element, Model)]
"""

import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

from ili2py.formats.interlis.interlis_24.ilismeta16.imd.spec_builder import CoreSpecBuilder
from ili2py.interfaces.interlis import interlis_24
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    CoreObject,
    MetamodelVersion,
    Topic,
)


class UnsupportedImdError(ValueError):
    """The IMD is none ili2py reads: no XTF 2.4 of IlisMeta16, old ili2c, unknown content."""


@dataclass(frozen=True)
class Sender:
    """
    The tool which wrote the IMD, as the header names it (`ili2c-5.6.9-<commit>`,
    `ili2c-5.6.10-SNAPSHOT-<commit>`).

    Attributes:
        tool: The name of the tool, the whole sender if it does not follow the pattern.
        version: The version numbers, empty if unknown.
        snapshot: If it is a SNAPSHOT, it is older than the release of its version.
        value: The sender as the header names it, None if it names none.
    """

    PATTERN: ClassVar[re.Pattern] = re.compile(
        r"^(?P<tool>[^-]+)-(?P<version>\d+(?:\.\d+)*)(?P<snapshot>-SNAPSHOT)?(?:-.*)?$"
    )
    ILI2C: ClassVar[str] = "ili2c"
    # IMDs of older ili2c versions are wrong in places (e.g. MANDATORY values missing,
    # dangling references), the model has to be compiled again
    MINIMUM_ILI2C: ClassVar[tuple[int, ...]] = (5, 6, 9)

    tool: str
    version: tuple[int, ...] = ()
    snapshot: bool = False
    value: str | None = None

    @classmethod
    def parse(cls, sender: str | None) -> "Sender":
        """The sender of a header value, an unknown one keeps the value as tool."""
        match = cls.PATTERN.match(sender or "")
        if match is None:
            return cls(sender or "", value=sender)
        version = tuple(int(number) for number in match["version"].split("."))
        return cls(match["tool"], version, bool(match["snapshot"]), sender)

    @property
    def is_ili2c(self) -> bool:
        """If ili2c wrote the IMD."""
        return self.tool == self.ILI2C

    @property
    def is_supported(self) -> bool:
        """If supported: ili2c from 5.6.9 on (not a SNAPSHOT of 5.6.9), any other sender."""
        if not self.is_ili2c:
            return True
        release = (self.version, not self.snapshot)
        return release >= (self.MINIMUM_ILI2C, True)


@dataclass(frozen=True)
class ImdHeader:
    """
    What the header of the IMD tells, read before the content.

    Attributes:
        models: The models of the transfer.
        sender: The tool which wrote the IMD.
    """

    models: list[str]
    sender: Sender

    @classmethod
    def read(cls, path: str | Path) -> "ImdHeader":
        """
        Reads the header section, the data section is not touched.

        Args:
            path: The path of the IMD.

        Returns:
            The header.

        Raises:
            UnsupportedImdError: If the IMD is no XTF 2.4 transfer of IlisMeta16.
        """
        ili = interlis_24.namespace_map["ili"]
        models: list[str] = []
        sender = None
        for _, element in ET.iterparse(path, events=("end",)):
            if element.tag == f"{{{ili}}}model":
                models.append(element.text or "")
            elif element.tag == f"{{{ili}}}sender":
                sender = element.text
            elif element.tag == f"{{{ili}}}headersection":
                break
        else:
            raise UnsupportedImdError(f"{path}: no header section of an XTF 2.4 transfer")
        if CoreSpecBuilder.model_name not in models:
            raise UnsupportedImdError(
                f"{path}: no transfer of {CoreSpecBuilder.model_name}, models {models}"
            )
        return cls(models, Sender.parse(sender))


@dataclass
class ImdBasket:
    """
    A basket of the IMD with its core objects.

    Attributes:
        bid: The basket id, ili2c writes `MODEL.<model>`.
        topic: The topic of IlisMeta16 the basket holds.
        objects: The objects and link objects in the order of the IMD, the link objects of
            an embedded role after the object holding it. Link objects of an ORDERED role
            are in the order of the role.
    """

    bid: str
    topic: Topic
    objects: list[CoreObject] = field(default_factory=list)


@dataclass
class Imd:
    """
    An IMD of core objects.

    Attributes:
        version: The metamodel version the IMD is read or written as.
        header: The header of the IMD.
        baskets: The baskets in the order of the IMD.
    """

    version: MetamodelVersion
    header: ImdHeader
    baskets: list[ImdBasket]

    def objects(self) -> Iterator[CoreObject]:
        """The objects of all baskets."""
        for basket in self.baskets:
            yield from basket.objects
