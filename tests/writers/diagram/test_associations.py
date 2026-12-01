import os
from pathlib import Path

import pytest

from ili2py.mappers.helpers import Index
from ili2py.readers.interlis_24.ilismeta16.xsdata import Imd16Reader
from ili2py.writers.diagram.interlis import uml_diagram
from ili2py.writers.diagram.interlis.uml import Association, Class, Diagram


@pytest.fixture(scope="module")
def dmav_alles(resource_path_root) -> tuple[Diagram, Index]:
    # the model brings both kinds of associations with more than 2 entries in the bucket:
    # the n-ary ones of CoordSys and the binary ones with an OR role of AdministrativeUnits
    metamodel = Imd16Reader().read(
        os.path.join(resource_path_root, "models/DMAVTYM_Alles_V1_0/DMAVTYM_Alles_V1_0.imd")
    )
    index = Index(metamodel.datasection)
    return Diagram.from_imd(index), index


@pytest.fixture(scope="module")
def groups(dmav_alles) -> list:
    # the associations and classes live on the models and on their topics
    diagram, _ = dmav_alles
    return [
        group
        for model_group in diagram.model_groups
        for group in [model_group, *model_group.topic_groups]
    ]


@pytest.fixture(scope="module")
def associations(groups) -> dict[str, Association]:
    return {
        association.oid: association for group in groups for association in group.associations
    }


@pytest.fixture(scope="module")
def classes(groups) -> dict[str, Class]:
    return {
        class_definition.oid: class_definition
        for group in groups
        for class_definition in group.classes
    }


@pytest.fixture(scope="module")
def rendered_diagrams(dmav_alles, tmp_path_factory) -> dict[str, str]:
    # the diagram of the three models which hold the n-ary and the OR role associations, once
    # in every flavour
    diagram, index = dmav_alles
    output_path = str(tmp_path_factory.mktemp("diagrams"))
    model_names = ["CoordSys", "AdministrativeUnits_V2", "AdministrativeUnitsCH_V2"]
    return {
        flavour: Path(
            uml_diagram(diagram, index, model_names, flavour, "diagram", output_path)
        ).read_text(encoding="utf-8")
        for flavour in ["mermaid", "plantuml", "plantuml_role_members", "dot"]
    }


class TestAssociationEnds:
    @pytest.mark.parametrize(
        "association_oid, role_names",
        [
            # three roles, a real n-ary association (refman 2.3, 2.7.1)
            ("CoordSys.CoordsysTopic.ToGeoCartesian3D", ["From2", "FromHeight", "To3"]),
            ("CoordSys.CoordsysTopic.ToGeoEllipsoidal", ["From", "To", "ToHeight"]),
            # Supervisor -- Agency OR AdministrativeElement, binary although the bucket has 3
            ("AdministrativeUnits_V2.Agencies.Authority", ["Supervisor", "Agency"]),
            # UpperLevelUnit -- CHCanton OR CHDistrict
            (
                "AdministrativeUnitsCH_V2.CHMunicipalities.Hierarchy",
                ["UpperLevelUnit", "LowerLevelUnit"],
            ),
        ],
    )
    def test_an_association_has_one_end_per_role(
        self, associations, association_oid, role_names
    ):
        association = associations[association_oid]
        assert [end.name for end in association.ends] == role_names
        # only the n-ary ones are not binary
        assert association.is_binary is (len(role_names) == 2)

    def test_an_or_role_is_one_end_with_its_alternatives(self, associations):
        supervisor, agency = associations["AdministrativeUnits_V2.Agencies.Authority"].ends
        # the alternatives of the OR role are on the same end
        assert supervisor.classes == [
            "AdministrativeUnits_V2.Agencies.Agency",
            "AdministrativeUnits_V2.AdministrativeUnits.AdministrativeElement",
        ]
        assert agency.classes == ["AdministrativeUnits_V2.Agencies.Agency"]
        # and they share the multiplicity and the strongness of the role
        assert supervisor.multiplicity == "1"
        assert supervisor.strongness == "o"


class TestAssociationLines:
    def test_an_or_role_fans_out_to_one_connector_per_alternative(self, associations):
        hierarchy = associations["AdministrativeUnitsCH_V2.CHMunicipalities.Hierarchy"]
        assert [
            (left.name, left_class, right.name, right_class)
            for left, left_class, right, right_class in hierarchy.connectors()
        ] == [
            (
                "UpperLevelUnit",
                "AdministrativeUnitsCH_V2.CHCantons.CHCanton",
                "LowerLevelUnit",
                "AdministrativeUnitsCH_V2.CHMunicipalities.CHMunicipality",
            ),
            (
                "UpperLevelUnit",
                "AdministrativeUnitsCH_V2.CHDistricts.CHDistrict",
                "LowerLevelUnit",
                "AdministrativeUnitsCH_V2.CHMunicipalities.CHMunicipality",
            ),
        ]

    def test_an_nary_association_links_every_end(self, associations):
        to_geo_cartesian = associations["CoordSys.CoordsysTopic.ToGeoCartesian3D"]
        assert [(end.name, class_tid) for end, class_tid in to_geo_cartesian.links()] == [
            ("From2", "CoordSys.CoordsysTopic.GeoEllipsoidal"),
            ("FromHeight", "CoordSys.CoordsysTopic.GeoHeight"),
            ("To3", "CoordSys.CoordsysTopic.GeoCartesian3D"),
        ]

    @pytest.mark.parametrize(
        "model_names, connector_count",
        [
            # no restriction, Country is the upper level unit of a canton
            (None, 1),
            # both classes are in the selected models
            (["AdministrativeUnits_V2", "AdministrativeUnitsCH_V2"], 1),
            # Country is out, a connector to nowhere is no connector at all
            (["AdministrativeUnitsCH_V2"], 0),
        ],
    )
    def test_a_binary_association_needs_both_ends_in_the_models(
        self, associations, model_names, connector_count
    ):
        hierarchy = associations["AdministrativeUnitsCH_V2.CHCantons.Hierarchy"]
        assert len(hierarchy.connectors(model_names)) == connector_count

    @pytest.mark.parametrize(
        "model_names, link_count",
        [
            # all three classes are in CoordSys
            (["CoordSys"], 3),
            # none is left, so the diamond is not drawn
            (["AdministrativeUnits_V2"], 0),
        ],
    )
    def test_an_nary_association_is_drawn_with_the_ends_in_the_models(
        self, associations, model_names, link_count
    ):
        to_geo_cartesian = associations["CoordSys.CoordsysTopic.ToGeoCartesian3D"]
        assert len(to_geo_cartesian.links(model_names)) == link_count


class TestClassRoles:
    @pytest.mark.parametrize(
        "class_oid, role_oids",
        [
            # the municipality reaches its canton or district over UpperLevelUnit
            (
                "AdministrativeUnitsCH_V2.CHMunicipalities.CHMunicipality",
                ["AdministrativeUnitsCH_V2.CHMunicipalities.Hierarchy.UpperLevelUnit"],
            ),
            # the canton is one of the OR alternatives of UpperLevelUnit, so it does not see
            # this role of its own, only the LowerLevelUnit ones and its country
            (
                "AdministrativeUnitsCH_V2.CHCantons.CHCanton",
                [
                    "AdministrativeUnitsCH_V2.CHCantons.Hierarchy.UpperLevelUnit",
                    "AdministrativeUnitsCH_V2.CHDistricts.Hierarchy.LowerLevelUnit",
                    "AdministrativeUnitsCH_V2.CHMunicipalities.Hierarchy.LowerLevelUnit",
                ],
            ),
            # on both ends of BidirectGeoCartesian2D, the class sees both roles, and it is
            # the projected end of MapProjection
            (
                "CoordSys.CoordsysTopic.GeoCartesian2D",
                [
                    "CoordSys.CoordsysTopic.BidirectGeoCartesian2D.From",
                    "CoordSys.CoordsysTopic.BidirectGeoCartesian2D.To",
                    "CoordSys.CoordsysTopic.MapProjection.From5",
                ],
            ),
        ],
    )
    def test_a_class_sees_the_roles_on_the_other_side(self, classes, class_oid, role_oids):
        assert sorted(role.oid for role in classes[class_oid].roles) == role_oids


class TestRenderedDiagram:
    @pytest.mark.parametrize(
        "flavour, expected_lines",
        [
            (
                "mermaid",
                [
                    "<<association>> CoordSys_CoordsysTopic_ToGeoCartesian3D",
                    'CoordSys_CoordsysTopic_ToGeoCartesian3D -- "0..*" '
                    "CoordSys_CoordsysTopic_GeoEllipsoidal : From2",
                    'CoordSys_CoordsysTopic_ToGeoCartesian3D -- "0..*" '
                    "CoordSys_CoordsysTopic_GeoHeight : FromHeight",
                    'CoordSys_CoordsysTopic_ToGeoCartesian3D -- "0..*" '
                    "CoordSys_CoordsysTopic_GeoCartesian3D : To3",
                ],
            ),
            (
                "plantuml",
                [
                    "diamond CoordSys.CoordsysTopic.ToGeoCartesian3D",
                    'CoordSys.CoordsysTopic.ToGeoCartesian3D -- "0..*" '
                    "CoordSys.CoordsysTopic.GeoEllipsoidal : From2",
                    'CoordSys.CoordsysTopic.ToGeoCartesian3D -- "0..*" '
                    "CoordSys.CoordsysTopic.GeoHeight : FromHeight",
                    'CoordSys.CoordsysTopic.ToGeoCartesian3D -- "0..*" '
                    "CoordSys.CoordsysTopic.GeoCartesian3D : To3",
                ],
            ),
            (
                "plantuml_role_members",
                [
                    "diamond CoordSys.CoordsysTopic.ToGeoCartesian3D",
                    'CoordSys.CoordsysTopic.ToGeoCartesian3D -- "0..*" '
                    "CoordSys.CoordsysTopic.GeoEllipsoidal : From2",
                    'CoordSys.CoordsysTopic.ToGeoCartesian3D -- "0..*" '
                    "CoordSys.CoordsysTopic.GeoHeight : FromHeight",
                    'CoordSys.CoordsysTopic.ToGeoCartesian3D -- "0..*" '
                    "CoordSys.CoordsysTopic.GeoCartesian3D : To3",
                ],
            ),
            (
                "dot",
                [
                    'CoordSys_CoordsysTopic_ToGeoCartesian3D [shape=diamond; label=""; '
                    'xlabel="ToGeoCartesian3D"; width=0.3; height=0.3]',
                    "CoordSys_CoordsysTopic_ToGeoCartesian3D -> "
                    'CoordSys_CoordsysTopic_GeoEllipsoidal [label="From2"; headlabel="0..*"]',
                    "CoordSys_CoordsysTopic_ToGeoCartesian3D -> "
                    'CoordSys_CoordsysTopic_GeoHeight [label="FromHeight"; headlabel="0..*"]',
                    "CoordSys_CoordsysTopic_ToGeoCartesian3D -> "
                    'CoordSys_CoordsysTopic_GeoCartesian3D [label="To3"; headlabel="0..*"]',
                ],
            ),
        ],
    )
    def test_an_nary_association_is_a_node_with_a_link_per_end(
        self, rendered_diagrams, flavour, expected_lines
    ):
        lines = [line.strip() for line in rendered_diagrams[flavour].splitlines()]
        for expected_line in expected_lines:
            assert expected_line in lines

    @pytest.mark.parametrize(
        "flavour, expected_lines",
        [
            (
                "mermaid",
                [
                    'AdministrativeUnitsCH_V2_CHCantons_CHCanton "1" o-- "0..*" '
                    "AdministrativeUnitsCH_V2_CHMunicipalities_CHMunicipality : Hierarchy",
                    'AdministrativeUnitsCH_V2_CHDistricts_CHDistrict "1" o-- "0..*" '
                    "AdministrativeUnitsCH_V2_CHMunicipalities_CHMunicipality : Hierarchy",
                ],
            ),
            (
                "plantuml",
                [
                    'AdministrativeUnitsCH_V2.CHCantons.CHCanton "1" o-- "0..*" '
                    "AdministrativeUnitsCH_V2.CHMunicipalities.CHMunicipality : "
                    "UpperLevelUnit\\nLowerLevelUnit",
                    'AdministrativeUnitsCH_V2.CHDistricts.CHDistrict "1" o-- "0..*" '
                    "AdministrativeUnitsCH_V2.CHMunicipalities.CHMunicipality : "
                    "UpperLevelUnit\\nLowerLevelUnit",
                ],
            ),
            (
                "plantuml_role_members",
                [
                    "AdministrativeUnitsCH_V2.CHCantons.CHCanton::LowerLevelUnit o-- "
                    "AdministrativeUnitsCH_V2.CHMunicipalities.CHMunicipality::UpperLevelUnit",
                    "AdministrativeUnitsCH_V2.CHDistricts.CHDistrict::LowerLevelUnit o-- "
                    "AdministrativeUnitsCH_V2.CHMunicipalities.CHMunicipality::UpperLevelUnit",
                ],
            ),
            (
                "dot",
                [
                    "AdministrativeUnitsCH_V2_CHCantons_CHCanton:"
                    "AdministrativeUnitsCH_V2_CHMunicipalities_Hierarchy_LowerLevelUnit:e -> "
                    "AdministrativeUnitsCH_V2_CHMunicipalities_CHMunicipality:"
                    "AdministrativeUnitsCH_V2_CHMunicipalities_Hierarchy_UpperLevelUnit:e "
                    "[constraint=false]",
                    "AdministrativeUnitsCH_V2_CHDistricts_CHDistrict:"
                    "AdministrativeUnitsCH_V2_CHMunicipalities_Hierarchy_LowerLevelUnit:e -> "
                    "AdministrativeUnitsCH_V2_CHMunicipalities_CHMunicipality:"
                    "AdministrativeUnitsCH_V2_CHMunicipalities_Hierarchy_UpperLevelUnit:e "
                    "[constraint=false]",
                ],
            ),
        ],
    )
    def test_an_or_role_is_a_connector_per_alternative(
        self, rendered_diagrams, flavour, expected_lines
    ):
        lines = [line.strip() for line in rendered_diagrams[flavour].splitlines()]
        for expected_line in expected_lines:
            assert expected_line in lines

    @pytest.mark.parametrize(
        "flavour", ["mermaid", "plantuml", "plantuml_role_members", "dot"]
    )
    def test_no_association_falls_back_to_the_old_output(self, rendered_diagrams, flavour):
        # a third end used to end up as a tuple in the label of mermaid and as a note in
        # plantuml
        assert "('" not in rendered_diagrams[flavour]
        assert "has more than 2 sides" not in rendered_diagrams[flavour]
