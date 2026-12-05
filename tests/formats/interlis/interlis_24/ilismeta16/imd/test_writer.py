import pytest

from ili2py.formats.interlis.interlis_24.ilismeta16.imd.reader import ImdReader
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.transfer import (
    Imd,
    ImdBasket,
    ImdHeader,
    Sender,
)
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.writer import ImdContentError
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ElementRef,
    MetamodelVersion,
    Topic,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.classes import Class
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.constraints import (
    ExistenceConstraint,
    ExistenceDefAssociation,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.expressions import (
    PathOrInspFactor,
)


class TestRoundTrip:
    # MANDATORY values ili2c does not write on some of its paths, the writer writes them
    # (writer module docstring); in the comparison of the XML they are left out
    omitted_by_ili2c = ("Generic", "Abstract", "Final", "Transient", "Mandatory")

    def test_ili2c_imd(self, associations_imd, written, outline):
        imd = ImdReader().read(associations_imd)
        target = written(imd)
        again = ImdReader().read(target)
        # the same core objects in the same baskets, in ili2c's compile of IlisMeta16
        assert again.version == imd.version == MetamodelVersion.V2024_01_10_CEIS
        assert again.baskets == imd.baskets
        # and the same XML, elements, tids, references and order_pos as ili2c wrote them
        assert outline(target, self.omitted_by_ili2c) == outline(
            associations_imd, self.omitted_by_ili2c
        )

    def test_imd_of_another_sender_in_the_published_metamodel(
        self, associations_imd, edited_copy, written, outline
    ):
        other = edited_copy(associations_imd, "<ili:sender>ili2c-", "<ili:sender>other-")
        target = written(ImdReader().read(other))
        # it is read and written in the published IlisMeta16
        assert ImdReader().read(target).version == MetamodelVersion.V2022_10_10
        assert outline(target, self.omitted_by_ili2c) == outline(other, self.omitted_by_ili2c)

    def test_the_tid_of_a_translation_is_the_one_of_ili2c(self, translation_imd, written):
        # a Translation is NO OID, its tid is valid within the transfer only and derived from
        # the basket: TRANSLATION.<model>
        text = written(ImdReader().read(translation_imd)).read_text(encoding="utf-8")
        assert 'ili:tid="TRANSLATION.DistancesParRapportALaForet_V1_2"' in text

    @pytest.mark.slow
    def test_all_models(self, any_imd, written, outline):
        imd = ImdReader().read(any_imd)
        target = written(imd)
        assert ImdReader().read(target).baskets == imd.baskets
        assert outline(target, self.omitted_by_ili2c) == outline(
            any_imd, self.omitted_by_ili2c
        )


class TestPublishedMetamodel:
    @pytest.fixture
    def existence_constraint_imd(self) -> Imd:
        # EXISTENCE CONSTRAINT as the published IlisMeta16 has it: the classes the attribute
        # has to exist in are link objects of the association ExistenceDef; ili2c writes
        # them as structure RequiredIn of the constraint, so the IMD is built here; the link
        # object follows the class B, its role ExistenceConstraint is embedded there
        objects = [
            Class(
                oid="M.T.A", Name="A", Kind=Class.KindEnum.Class, EmbeddedRoleTransfer=False
            ),
            ExistenceConstraint(oid="M.T.A.Exists", Name="Exists", Attr=PathOrInspFactor()),
            Class(
                oid="M.T.B", Name="B", Kind=Class.KindEnum.Class, EmbeddedRoleTransfer=False
            ),
            ExistenceDefAssociation(
                ExistenceConstraint=ElementRef("M.T.A.Exists"), ExistsIn=ElementRef("M.T.B")
            ),
        ]
        return Imd(
            MetamodelVersion.V2022_10_10,
            ImdHeader(["IlisMeta16"], Sender.parse("other-1.0")),
            [ImdBasket("MODEL.M", Topic.MODEL_DATA, objects)],
        )

    def test_written_and_read_back(self, existence_constraint_imd, written):
        again = ImdReader().read(written(existence_constraint_imd))
        # another sender, nothing of ili2c's additions: read as the published IlisMeta16
        assert again.version == MetamodelVersion.V2022_10_10
        assert again.baskets == existence_constraint_imd.baskets

    def test_ili2c_additions_are_rejected(self, constraints_imd, written):
        # ili2c's EXISTENCE CONSTRAINT with RequiredIn has no place in the published IlisMeta16
        imd = ImdReader().read(constraints_imd)
        imd.version = MetamodelVersion.V2022_10_10
        with pytest.raises(
            ImdContentError, match="ExistenceConstraint.RequiredIn is no field of 2022-10-10"
        ):
            written(imd)
