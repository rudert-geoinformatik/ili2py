from collections.abc import Iterator
from pathlib import Path

import pytest

from ili2py.readers.xtf.geometry import CoordSpec
from ili2py.readers.xtf.runtime import RuntimeLibrary


@pytest.fixture(scope="module")
def waldreservate_imd(resource_path_root) -> Path:
    # a small INTERLIS 2.4 model: catalogues with EXTENDS, a BLACKBOX BINARY, coords and
    # surfaces with arcs
    return Path(resource_path_root) / "models/SZ_Waldreservate_V3/SZ_Waldreservate_V3.imd"


@pytest.fixture(scope="module")
def waldreservate_library(waldreservate_imd) -> Iterator[RuntimeLibrary]:
    # building takes a moment, the tests of a module share the classes and must not change them
    with RuntimeLibrary.from_imd(waldreservate_imd, "wald") as library:
        yield library


@pytest.fixture(scope="module")
def lebensraum_fisch_library(resource_path_root) -> Iterator[RuntimeLibrary]:
    # a small INTERLIS 2.3 model, the counterpart of the Waldreservate one
    imd = Path(resource_path_root) / "models/SZ_Lebensraum_Fisch_V2/SZ_Lebensraum_Fisch_V2.imd"
    with RuntimeLibrary.from_imd(imd, "fisch") as library:
        yield library


@pytest.fixture
def waldreservate_xtf(tmp_path) -> Path:
    # two baskets cut down from the XTF of the model, no geometry so it reads in no time,
    # the Symbol is 'ili2py' base64 encoded
    xtf = tmp_path / "waldreservate.xtf"
    xtf.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<ili:transfer xmlns:ili="http://www.interlis.ch/xtf/2.4/INTERLIS" xmlns:SZ_Waldreservate_V3="http://www.interlis.ch/xtf/2.4/SZ_Waldreservate_V3">
  <ili:headersection>
    <ili:models><ili:model>SZ_Waldreservate_V3</ili:model></ili:models>
    <ili:sender>ili2py</ili:sender>
  </ili:headersection>
  <ili:datasection>
    <SZ_Waldreservate_V3:Stammdaten ili:bid="stammdaten">
      <SZ_Waldreservate_V3:Prioritaet ili:tid="prioritaet.1">
        <SZ_Waldreservate_V3:Code>ja_hauptsaechlich</SZ_Waldreservate_V3:Code>
        <SZ_Waldreservate_V3:Name>ja, hauptsächlich</SZ_Waldreservate_V3:Name>
        <SZ_Waldreservate_V3:SortierNr>1</SZ_Waldreservate_V3:SortierNr>
      </SZ_Waldreservate_V3:Prioritaet>
      <SZ_Waldreservate_V3:MCPFE_Klasse ili:tid="mcpfe.1">
        <SZ_Waldreservate_V3:Code>MCPFE1.1</SZ_Waldreservate_V3:Code>
        <SZ_Waldreservate_V3:Name>keine aktiven Eingriffe</SZ_Waldreservate_V3:Name>
        <SZ_Waldreservate_V3:SortierNr>1</SZ_Waldreservate_V3:SortierNr>
        <SZ_Waldreservate_V3:Symbol>aWxpMnB5</SZ_Waldreservate_V3:Symbol>
      </SZ_Waldreservate_V3:MCPFE_Klasse>
    </SZ_Waldreservate_V3:Stammdaten>
    <SZ_Waldreservate_V3:TransferMetadaten ili:bid="transfermetadaten">
      <SZ_Waldreservate_V3:Datenbestand ili:tid="datenbestand.1">
        <SZ_Waldreservate_V3:Stand>2019-05-15</SZ_Waldreservate_V3:Stand>
        <SZ_Waldreservate_V3:rDatenbestandSingleton ili:ref="datenbestand.1"/>
      </SZ_Waldreservate_V3:Datenbestand>
    </SZ_Waldreservate_V3:TransferMetadaten>
  </ili:datasection>
</ili:transfer>
""",
        encoding="utf-8",
    )
    return xtf


@pytest.fixture
def waldreservate_transfer(waldreservate_library, waldreservate_xtf):
    return waldreservate_library.read(waldreservate_xtf)


@pytest.fixture
def integer_east_spec() -> CoordSpec:
    # a coord type with an integer first axis, e.g. COORD 0 .. 10 [m], 0.000 .. 10.000 [m]
    return CoordSpec(
        tid="Model.Coord",
        axes=("C1", "C2"),
        types=(int, float),
        precisions=(None, 3),
    )
