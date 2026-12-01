"""
The access to the geometry of XTF data, the same whether it was read compact (`geometry`) or as
the rendered dataclasses. Tools reading geometry rely on these protocols and not on how the
geometry is stored. The compact types inherit them, so the type checker holds them to the
contract. The rendered classes fulfill them by their shape, the library must not depend on
ili2py.

The protocols have empty slots, otherwise every compact geometry inheriting them would get a
`__dict__` and lose what the slots save.

The values of the axes come in the python types of the coord type of the model, the protocols
follow the geometry of INTERLIS (COORD, POLYLINE with straights and arcs, SURFACE and AREA by
their boundaries, MULTI* in INTERLIS 2.4), not the shape of the XML. The XML would tell a tool
about BOUNDARY, POLYLINE and COORD elements, the tool only wants to know about a surface, its
boundaries and their vertices.

There is no MULTICOORD, the compact geometry does not know it either.

The elements of a read transfer are found by their INTERLIS names (`TransferAccess`), the same
for the runtime classes and the rendered ones. A tool asks for the INTERLIS class it knows from
the model and does not need to know where the python class came from.
"""

from collections.abc import Iterator, Sequence
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CoordAccess(Protocol):
    """
    The access to a COORD, the same for the compact geometry (`geometry.Coord`) and the
    rendered coord dataclasses. Tools reading geometry rely on this and not on how it is
    stored.
    """

    __slots__ = ()

    @property
    def coordinates(self) -> tuple[float, ...]:
        """The values of the axes (C1, C2[, C3]), empty if the coord holds none."""


@runtime_checkable
class PolylineAccess(Protocol):
    """
    The access to a POLYLINE, the same for the compact geometry (`geometry.Polyline`) and
    the rendered line dataclasses. Iterating gives the values of the axes of each vertex.
    """

    __slots__ = ()

    def __len__(self) -> int:
        """The number of vertices, the start point included."""

    def __iter__(self) -> Iterator[tuple[float, ...]]:
        """
        Walks the vertices one after the other. Whoever wants to know if a vertex ends an arc
        asks `arc` with its index, most of the lines are straights only and don't want to pay
        for asking.

        Yields:
            The values of the axes of each vertex.
        """

    def vertex(self, index: int) -> tuple[float, ...]:
        """
        Args:
            index: The index of the vertex, negative counts from the end as in a list.

        Returns:
            The values of the axes of the vertex.

        Raises:
            IndexError: If the polyline has no such vertex.
        """

    def arc(self, index: int) -> tuple[float, ...] | None:
        """
        INTERLIS keeps an arc at its end point, the vertex carries the intermediate point
        and, if given, the radius. The arc starts at the vertex before.

        Args:
            index: The index of the vertex, negative counts from the end as in a list.

        Returns:
            The intermediate point and the radius if given (A1, A2[, R]), None if the vertex
            ends a straight.

        Raises:
            IndexError: If the polyline has no such vertex.
        """


@runtime_checkable
class SurfaceAccess(Protocol):
    """
    The access to a SURFACE or AREA, the same for the compact geometry (`geometry.Surface`)
    and the rendered surface dataclasses. The first boundary is the exterior.
    """

    __slots__ = ()

    @property
    def boundaries(self) -> Sequence[PolylineAccess]:
        """The boundaries, the exterior first and the holes after, empty if none."""


@runtime_checkable
class MultiPolylineAccess(Protocol):
    """
    The access to a MULTIPOLYLINE (INTERLIS 2.4), see `PolylineAccess`.
    """

    __slots__ = ()

    @property
    def polylines(self) -> Sequence[PolylineAccess]:
        """The polylines, each one answers on its own as `PolylineAccess`."""


@runtime_checkable
class MultiSurfaceAccess(Protocol):
    """
    The access to a MULTISURFACE or MULTIAREA (INTERLIS 2.4), see `SurfaceAccess`.
    """

    __slots__ = ()

    @property
    def surfaces(self) -> Sequence[SurfaceAccess]:
        """The surfaces, each one answers on its own as `SurfaceAccess`."""


class TransferAccess:
    """
    The access to the elements of a read transfer by the INTERLIS names of their classes, the
    same for the runtime classes and the rendered ones. Both carry the INTERLIS name in their
    `metadata` and mirror EXTENDS in their python bases, so an element knows all the INTERLIS
    classes it is one of.

    Attributes:
        transfer: The read transfer, of the runtime classes or of the rendered ones.
    """

    def __init__(self, transfer: Any):
        """
        Args:
            transfer: The read transfer.
        """
        self.transfer = transfer
        self._names: dict[type, tuple[str, ...]] = {}

    @staticmethod
    def name_of(klass: type) -> str | None:
        """
        The INTERLIS name of a class, its own and not the one of a base.

        Args:
            klass: The class.

        Returns:
            The INTERLIS name, None if the class has none (e.g. `ABC` or `object`).
        """
        metadata = klass.__dict__.get("metadata")
        if not isinstance(metadata, property) or metadata.fget is None:
            return None
        # the property does not look at the instance, so the class answers without one
        return metadata.fget(None).get("interlis", {}).get("oid")

    def names_of(self, klass: type) -> tuple[str, ...]:
        """
        The INTERLIS names of a class and of all the classes it extends, its own first. Asked
        once per class, the elements of a class share the answer.

        Args:
            klass: The class.

        Returns:
            The INTERLIS names along the python bases.
        """
        if klass not in self._names:
            names = (self.name_of(base) for base in klass.__mro__)
            self._names[klass] = tuple(name for name in names if name)
        return self._names[klass]

    def is_a(self, element: Any, name: str, exact: bool = False) -> bool:
        """
        Whether an element is of an INTERLIS class.

        Args:
            element: The element.
            name: The INTERLIS name of the class, e.g.
                'SZ_Waldreservate_V3.Fachdaten.Waldreservat'.
            exact: Only the class itself counts, the classes extending it don't.

        Returns:
            True if the element is of the class.
        """
        names = self.names_of(type(element))
        if exact:
            return names[:1] == (name,)
        return name in names

    def baskets(self, topic: str) -> Iterator[Any]:
        """
        Walks the baskets of a topic, in the order of the transfer.

        Args:
            topic: The INTERLIS name of the topic, e.g. 'SZ_Waldreservate_V3.Fachdaten'.

        Yields:
            The baskets of the topic.
        """
        for basket in self.transfer.datasection.baskets:
            if self.name_of(type(basket)) == topic:
                yield basket

    def elements(self, name: str, exact: bool = False) -> Iterator[Any]:
        """
        Walks the elements of an INTERLIS class through all baskets, in the order of the
        transfer. As in INTERLIS an element of an extending class is one of the extended class
        too.

        Args:
            name: The INTERLIS name of the class, e.g.
                'SZ_Waldreservate_V3.Fachdaten.Waldreservat'.
            exact: Only the elements of the class itself, not the ones of the classes
                extending it.

        Yields:
            The elements of the class.
        """
        for basket in self.transfer.datasection.baskets:
            for element in basket.elements:
                if self.is_a(element, name, exact):
                    yield element
