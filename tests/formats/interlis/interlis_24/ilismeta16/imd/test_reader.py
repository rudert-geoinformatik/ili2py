import pytest

from ili2py.formats.interlis.interlis_24.ilismeta16.imd.reader import ImdReader
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.transfer import UnsupportedImdError
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ElementRef,
    MetamodelVersion,
    Topic,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import Model
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.references_and_associations import (  # noqa: E501
    AssocRole,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_translation.translations import (  # noqa: E501
    Translation,
)


class TestReadStrictly:
    def test_read_into_core_objects(self, associations_imd):
        imd = ImdReader().read(associations_imd)
        # ili2c writes one basket per model, the predefined INTERLIS first
        assert [basket.bid for basket in imd.baskets] == ["MODEL.INTERLIS", "MODEL.Assoc24_V1"]
        assert {basket.topic for basket in imd.baskets} == {Topic.MODEL_DATA}
        # an object of a class has its tid as OID
        models = [element for element in imd.objects() if isinstance(element, Model)]
        assert [model.oid for model in models] == ["INTERLIS", "Assoc24_V1"]
        assert models[1].iliVersion == "2.4"

    def test_embedded_roles_become_link_objects(self, associations_imd):
        # the roles of an association are embedded in the association in the IMD (AssocRole),
        # in the core they are link objects with a reference to each side
        imd = ImdReader().read(associations_imd)
        roles = [element for element in imd.objects() if isinstance(element, AssocRole)]
        assert roles
        assert all(isinstance(link.Association, ElementRef) for link in roles)
        assert all(isinstance(link.Role, ElementRef) for link in roles)

    def test_a_translation_is_read_into_its_own_basket(self, translation_imd):
        imd = ImdReader().read(translation_imd)
        # the translated model comes as ModelTranslation basket after the ModelData ones
        basket = imd.baskets[-1]
        assert (basket.bid, basket.topic) == (
            "MODEL.DistancesParRapportALaForet_V1_2",
            Topic.MODEL_TRANSLATION,
        )
        # the translation is NO OID, the tid ili2c writes is not kept
        [translation] = basket.objects
        assert isinstance(translation, Translation)
        assert translation.Language == "fr"
        assert translation.Translations[0].Of == ElementRef("Waldabstandslinien_V1_2")
        assert translation.Translations[0].TranslatedName == "DistancesParRapportALaForet_V1_2"


class TestVersionDetection:
    def test_ili2c_writes_its_own_compile_of_ilismeta16(self, associations_imd):
        assert ImdReader().read(associations_imd).version == MetamodelVersion.V2024_01_10_CEIS

    def test_another_sender_is_read_as_the_published_metamodel(
        self, associations_imd, edited_copy
    ):
        # nothing of ili2c's additions in it, so it fits the published IlisMeta16
        other = edited_copy(associations_imd, "<ili:sender>ili2c-", "<ili:sender>other-")
        assert ImdReader().read(other).version == MetamodelVersion.V2022_10_10

    def test_another_sender_with_ili2c_additions_is_read_as_ili2c_compile(
        self, constraints_imd, edited_copy
    ):
        # EXISTENCE CONSTRAINT with REQUIRED IN as structure is ili2c's addition
        other = edited_copy(constraints_imd, "<ili:sender>ili2c-", "<ili:sender>other-")
        assert ImdReader().read(other).version == MetamodelVersion.V2024_01_10_CEIS


class TestRejection:
    @pytest.mark.parametrize(
        "imd",
        [
            # ili2c 5.6.6
            "models/modelbaker/hasarcs.imd",
            "models/modelbaker/noarcs.imd",
            # ili2c 5.6.9-SNAPSHOT, before the release
            "models/DMAVTYM_Tous_V1_0/DMAVTYM_Tous_V1_0.translation.imd",
        ],
    )
    def test_imds_of_ili2c_before_5_6_9_are_rejected(self, imd, resource_path_root):
        # their content is wrong in places (D7), they have to be compiled again
        with pytest.raises(UnsupportedImdError, match="compile the model again"):
            ImdReader().read(resource_path_root / imd)
        # who knows what they do can read them anyway
        assert ImdReader(check_sender=False).read(resource_path_root / imd).baskets

    def test_a_transfer_of_another_model_is_rejected(self, associations_xtf):
        with pytest.raises(UnsupportedImdError, match="no transfer of IlisMeta16"):
            ImdReader().read(associations_xtf)

    def test_unknown_content_is_rejected_when_strict(self, associations_imd, edited_copy):
        # an element the metamodel does not know in the model
        unknown = edited_copy(
            associations_imd,
            "<IlisMeta16:Name>Assoc24_V1</IlisMeta16:Name>",
            "<IlisMeta16:Name>Assoc24_V1</IlisMeta16:Name><IlisMeta16:Unknown>x</IlisMeta16:Unknown>",
        )
        with pytest.raises(UnsupportedImdError, match="content of no known version"):
            ImdReader().read(unknown)
        # read leniently the unknown element is skipped
        models = [
            element
            for element in ImdReader(strict=False).read(unknown).objects()
            if isinstance(element, Model)
        ]
        assert models[-1].Name == "Assoc24_V1"


@pytest.mark.slow
class TestReadAllModels:
    def test_read_strictly(self, any_imd):
        imd = ImdReader().read(any_imd)
        # ili2c wrote them all, with its own compile of IlisMeta16
        assert imd.version == MetamodelVersion.V2024_01_10_CEIS
        assert imd.baskets
