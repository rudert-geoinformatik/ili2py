These models were borrowed from https://github.com/opengisch/QgisModelBakerLibrary/tree/master/tests/testdata/ilimodels (commit `abb21b2`).

All credits go to the developing team of this project!

Only `Staedtische_Ortsplanung_V1_1.ili` is compiled (`make test-imd`), the models it imports are in `imports/`, which ili2c gets as model directory.

The source of `hasarcs.imd` and `noarcs.imd` (model `KT_Infrastruktur_V1`) is unknown, they are written by ili2c 5.6.6 and kept as IMDs the sender check of `ImdReader` rejects.
