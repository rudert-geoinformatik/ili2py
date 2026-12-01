"""
The geometry access (`access`) of the geometry dataclasses built at runtime
(`readers.xtf.runtime`). The rendered classes get the same methods written into their source
(`macros/access.jinja2` of `writers.py.templates`), they must not depend on ili2py. The runtime
classes are built by ili2py anyway, so they simply inherit them.

Each class here knows only the field names of the dataclass it is mixed into, the XML names
do not matter. The docstrings are the ones of the templates, the classes answer the same.
"""

from collections.abc import Iterator, Sequence
from typing import Any, ClassVar

from ili2py.readers.xtf.access import (
    CoordAccess,
    MultiPolylineAccess,
    MultiSurfaceAccess,
    PolylineAccess,
    SurfaceAccess,
)


class AxesAccess:
    """
    The values of a vertex (C1, C2[, C3]), the class holding the axes of a coord type.

    Attributes:
        axes: The field names of the axes, in the order of the coord type.
        coord_type: The tid of the coord type, for the spec of the compact geometry.
    """

    axes: ClassVar[tuple[str, ...]] = ()
    coord_type: ClassVar[str] = ""

    @property
    def coordinates(self) -> tuple:
        """The values of the axes."""
        return tuple(getattr(self, axis) for axis in self.axes)

    @property
    def arc_point(self) -> tuple | None:
        """A straight ends here, there is no intermediate point."""
        return None


class ArcAccess(AxesAccess):
    """The end point of an arc, it knows the intermediate point and the radius as well."""

    a1: Any
    a2: Any
    r: Any

    @property
    def arc_point(self) -> tuple:
        """The intermediate point and the radius if given (A1, A2[, R])."""
        if self.r is None:
            return (self.a1, self.a2)
        return (self.a1, self.a2, self.r)


class CoordDataclassAccess(CoordAccess):
    """A COORD attribute, it holds the axes in its field `coord`."""

    coord: Any

    @property
    def coordinates(self) -> tuple:
        """The values of the axes, see CoordAccess of ili2py."""
        return self.coord.coordinates if self.coord is not None else ()


class SegmentAccess(PolylineAccess):
    """The vertices of a POLYLINE, straight end points and arc end points mixed."""

    vertices: list

    def __len__(self) -> int:
        return len(self.vertices)

    def __iter__(self) -> Iterator[tuple]:
        return (vertex.coordinates for vertex in self.vertices)

    def vertex(self, index: int) -> tuple:
        """The values of the axes of a vertex, see PolylineAccess of ili2py."""
        return self.vertices[index].coordinates

    def arc(self, index: int) -> tuple | None:
        """The intermediate point and the radius if the vertex ends an arc, None otherwise."""
        return self.vertices[index].arc_point


class PolylineDataclassAccess(PolylineAccess):
    """A POLYLINE attribute, it holds the segment in its field `polyline`."""

    polyline: Any

    def __len__(self) -> int:
        return len(self.polyline) if self.polyline is not None else 0

    def __iter__(self) -> Iterator[tuple]:
        return iter(self.polyline) if self.polyline is not None else iter(())

    def vertex(self, index: int) -> tuple:
        """The values of the axes of a vertex, see PolylineAccess of ili2py."""
        if self.polyline is None:
            raise IndexError(f"vertex {index} out of 0")
        return self.polyline.vertex(index)

    def arc(self, index: int) -> tuple | None:
        """The intermediate point and the radius if the vertex ends an arc, None otherwise."""
        if self.polyline is None:
            raise IndexError(f"vertex {index} out of 0")
        return self.polyline.arc(index)


class RingDataclassAccess(PolylineAccess):
    """
    A BOUNDARY of INTERLIS 2.3, the polylines in its field `parts` follow each other
    along the ring. It answers as one polyline, a vertex where two polylines meet counts once.
    """

    parts: list

    @property
    def ring_vertices(self) -> list:
        """The vertices of all polylines, the joints once."""
        if len(self.parts) == 1:
            # the usual boundary, its vertices as they are, nothing to join on every call
            return self.parts[0].vertices
        vertices: list = []
        for polyline in self.parts:
            part = polyline.vertices
            if vertices and part and vertices[-1].coordinates == part[0].coordinates:
                part = part[1:]
            vertices.extend(part)
        return vertices

    def __len__(self) -> int:
        return len(self.ring_vertices)

    def __iter__(self) -> Iterator[tuple]:
        return (vertex.coordinates for vertex in self.ring_vertices)

    def vertex(self, index: int) -> tuple:
        """The values of the axes of a vertex, see PolylineAccess of ili2py."""
        return self.ring_vertices[index].coordinates

    def arc(self, index: int) -> tuple | None:
        """The intermediate point and the radius if the vertex ends an arc, None otherwise."""
        return self.ring_vertices[index].arc_point


class SurfaceDataclassAccess(SurfaceAccess):
    """A SURFACE or AREA attribute, it holds the boundaries in its field `surface`."""

    surface: Any

    @property
    def boundaries(self) -> Sequence[PolylineAccess]:
        """The boundaries, the first one is the exterior, see SurfaceAccess of ili2py."""
        return self.surface.boundaries if self.surface is not None else []


class MultiPolylineDataclassAccess(MultiPolylineAccess):
    """A MULTIPOLYLINE attribute (INTERLIS 2.4), the parts are in `multipolyline`."""

    multipolyline: Any

    @property
    def polylines(self) -> Sequence[PolylineAccess]:
        """The polylines, see MultiPolylineAccess of ili2py."""
        return self.multipolyline.parts if self.multipolyline is not None else []


class MultiSurfaceDataclassAccess(MultiSurfaceAccess):
    """A MULTISURFACE or MULTIAREA attribute (INTERLIS 2.4), parts are in `multisurface`."""

    multisurface: Any

    @property
    def surfaces(self) -> Sequence[SurfaceAccess]:
        """The surfaces, see MultiSurfaceAccess of ili2py."""
        return self.multisurface.parts if self.multisurface is not None else []
