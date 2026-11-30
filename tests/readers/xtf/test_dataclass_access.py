import pytest

from ili2py.readers.xtf.access import CoordAccess, PolylineAccess, SurfaceAccess


@pytest.fixture(scope="module")
def geometry_classes(waldreservate_library) -> dict[str, type]:
    # the geometry classes of the Waldreservate model, by their names in the rendered library
    classes = waldreservate_library.classes
    return {
        "PunktType": classes["wald.SZ_Waldreservate_V3.PunktType"],
        "PunktARCType": classes["wald.SZ_Waldreservate_V3.PunktARCType"],
        "Punkt": classes["wald.SZ_Waldreservate_V3.Punkt"],
        "Polygon": classes["wald.SZ_Waldreservate_V3.Polygon"],
        "PolygonBoundary": classes["wald.SZ_Waldreservate_V3.Polygon.PolygonBoundary"],
        "PolygonPolyline": classes[
            "wald.SZ_Waldreservate_V3.Polygon.PolygonBoundary.PolygonPolyline"
        ],
        "Segment": classes[
            "wald.SZ_Waldreservate_V3.Polygon.PolygonBoundary.PolygonPolyline.Segment"
        ],
    }


@pytest.fixture
def triangle_with_arc(geometry_classes):
    # a closed line: two straights and an arc through (2.5, 1.5) back to the start, the radius
    # is given
    vertex = geometry_classes["PunktType"]
    arc_vertex = geometry_classes["PunktARCType"]
    return geometry_classes["PolygonPolyline"](
        polyline=geometry_classes["Segment"](
            vertices=[
                vertex(c1=0.0, c2=0.0),
                vertex(c1=1.0, c2=1.0),
                vertex(c1=2.0, c2=0.0),
                arc_vertex(c1=0.0, c2=0.0, a1=1.0, a2=-1.0, r=1.5),
            ]
        )
    )


class TestAxesAccess:
    def test_coordinates_follow_the_axes_of_the_coord_type(self, geometry_classes):
        vertex_class = geometry_classes["PunktType"]
        assert vertex_class.axes == ("c1", "c2")
        assert vertex_class.coord_type == "SZ_Waldreservate_V3.Punkt"
        assert vertex_class(c1=2690000.0, c2=1210000.0).coordinates == (2690000.0, 1210000.0)

    def test_a_straight_has_no_arc_point(self, geometry_classes):
        assert geometry_classes["PunktType"](c1=1.0, c2=2.0).arc_point is None

    @pytest.mark.parametrize(
        "radius, arc_point",
        [
            # the radius is optional in the XTF
            (None, (1.0, -1.0)),
            (1.5, (1.0, -1.0, 1.5)),
        ],
    )
    def test_an_arc_knows_its_intermediate_point(self, geometry_classes, radius, arc_point):
        arc_vertex = geometry_classes["PunktARCType"](
            c1=0.0, c2=0.0, a1=1.0, a2=-1.0, r=radius
        )
        assert arc_vertex.coordinates == (0.0, 0.0)
        assert arc_vertex.arc_point == arc_point


class TestCoordDataclassAccess:
    def test_coordinates(self, geometry_classes):
        punkt = geometry_classes["Punkt"](
            coord=geometry_classes["PunktType"](c1=2690000.0, c2=1210000.0)
        )
        assert isinstance(punkt, CoordAccess)
        assert punkt.coordinates == (2690000.0, 1210000.0)

    def test_an_empty_coord_has_no_coordinates(self, geometry_classes):
        assert geometry_classes["Punkt"]().coordinates == ()


class TestPolylineDataclassAccess:
    def test_vertices(self, triangle_with_arc):
        assert isinstance(triangle_with_arc, PolylineAccess)
        assert len(triangle_with_arc) == 4
        assert list(triangle_with_arc) == [(0.0, 0.0), (1.0, 1.0), (2.0, 0.0), (0.0, 0.0)]
        # negative counts from the end as in a list
        assert triangle_with_arc.vertex(-2) == (2.0, 0.0)

    def test_arc_is_known_at_its_end_point(self, triangle_with_arc):
        assert triangle_with_arc.arc(1) is None
        assert triangle_with_arc.arc(3) == (1.0, -1.0, 1.5)

    def test_an_empty_polyline_has_no_vertices(self, geometry_classes):
        empty = geometry_classes["PolygonPolyline"]()
        assert len(empty) == 0
        assert list(empty) == []
        # asking for a vertex of nothing fails as a list does
        with pytest.raises(IndexError):
            empty.vertex(0)
        with pytest.raises(IndexError):
            empty.arc(0)


class TestSurfaceDataclassAccess:
    def test_boundaries(self, geometry_classes, triangle_with_arc):
        polygon = geometry_classes["Polygon"](
            surface=geometry_classes["PolygonBoundary"](boundaries=[triangle_with_arc])
        )
        assert isinstance(polygon, SurfaceAccess)
        # the first boundary is the exterior, it answers as polyline on its own
        exterior = polygon.boundaries[0]
        assert exterior.vertex(1) == (1.0, 1.0)

    def test_an_empty_surface_has_no_boundaries(self, geometry_classes):
        assert geometry_classes["Polygon"]().boundaries == []
